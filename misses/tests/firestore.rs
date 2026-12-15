//! Exact counts through conflicts, lost answers and outages.
mod common;

use std::sync::Arc;

use common::{flag, Fake, Fault, KEY, START};
use serde_json::{json, Value};
use tintype_misses::policy::{correction, network_key, Key, Refused, Result, Tally};
use tintype_misses::store::{count, stats};

fn report(changes: Value) -> Tally {
    correction(flag(changes).to_string().as_bytes()).unwrap()
}

fn send(fake: &Fake, network: u8, tally: &Tally) -> Result<()> {
    let key = Key::from_hex(KEY).unwrap();
    let network = network_key(&key, START, &format!("10.0.{network}.1")).unwrap();
    count(&fake.store(), &key, START, &network, tally)
}

/// Reports counted for the day, the model and the generator, and the quota
/// spent. They must always agree.
fn counted(fake: &Fake) -> i64 {
    let stats = stats(&fake.store()).unwrap();
    let Some(day) = stats["days"].get(0) else {
        return 0;
    };
    let total = day["reports"].as_i64().unwrap();
    assert_eq!(stats["models"]["0.6.0"]["reports"], total);
    assert_eq!(stats["generators"]["flux"], total);
    assert_eq!(fake.stored().plain()["usage/2027-01-15"]["flags"], total);
    total
}

#[test]
fn simultaneous_reports_are_all_counted() {
    let fake = Fake::start();
    let store = Arc::new(fake.store());
    // 60 reports, each sent three times, from 12 senders at once.
    let reports: Vec<Tally> = (0..60).map(|_| report(json!({}))).collect();
    let key = Key::from_hex(KEY).unwrap();
    std::thread::scope(|scope| {
        for sender in 0..12 {
            let (store, reports, key) = (store.clone(), &reports, &key);
            scope.spawn(move || {
                for (i, tally) in reports
                    .iter()
                    .enumerate()
                    .filter(|(i, _)| i % 4 == sender % 4)
                {
                    let network = network_key(key, START, &format!("10.0.{i}.1")).unwrap();
                    count(&store, key, START, &network, tally).unwrap();
                }
            });
        }
    });
    assert_eq!(counted(&fake), 60);
    let stored = fake.stored();
    assert!(stored.aborted > 0, "the senders never collided");
    assert_eq!(stored.open_transactions(), 0);
}

#[test]
fn a_lost_answer_never_counts_twice() {
    for method in ["beginTransaction", "batchGet", "commit"] {
        for fault in [
            Fault::Lost,
            Fault::Status(409),
            Fault::Status(429),
            Fault::Status(500),
            Fault::Status(503),
            Fault::Status(401),
        ] {
            let fake = Fake::start();
            fake.stored()
                .faults
                .extend([(method, fault), (method, fault)]);
            let tally = report(json!({}));
            assert_eq!(send(&fake, 1, &tally), Ok(()), "{method}");
            assert_eq!(send(&fake, 1, &tally), Ok(()));
            assert_eq!(counted(&fake), 1, "{method}");
            if method == "commit" && fault != Fault::Status(409) {
                assert_eq!(fake.stored().open_transactions(), 0);
            }
        }
    }
}

#[test]
fn an_incomplete_reply_never_restarts_a_count() {
    let fake = Fake::start();
    send(&fake, 1, &report(json!({}))).unwrap();
    for fault in [Fault::Cut, Fault::Broken] {
        fake.stored().faults.push_back(("batchGet", fault));
        send(&fake, 1, &report(json!({}))).unwrap();
    }
    assert_eq!(counted(&fake), 3);
    fake.stored().faults.push_back(("runQuery", Fault::Broken));
    assert_eq!(counted(&fake), 3);
}

#[test]
fn a_permanent_fault_is_refused_at_once() {
    let fake = Fake::start();
    for status in [400, 403, 404] {
        fake.stored()
            .faults
            .push_back(("commit", Fault::Status(status)));
        assert_eq!(send(&fake, 1, &report(json!({}))), Err(Refused(503)));
    }
    assert!(fake.stored().documents.is_empty());
}

#[test]
fn a_conflict_retries_in_its_place() {
    let fake = Fake::start();
    fake.stored()
        .faults
        .push_back(("commit", Fault::Status(409)));
    send(&fake, 1, &report(json!({}))).unwrap();
    let stored = fake.stored();
    let begun: Vec<_> = stored
        .calls
        .iter()
        .filter(|(m, _)| m == "beginTransaction")
        .map(|(_, body)| body.clone())
        .collect();
    let first = stored.calls.iter().find(|(m, _)| m == "commit").unwrap().1["transaction"].clone();
    assert_eq!(
        begun,
        [
            json!({ "options": { "readWrite": {} } }),
            json!({ "options": { "readWrite": { "retryTransaction": first } } })
        ]
    );
}

#[test]
fn other_fields_survive() {
    let fake = Fake::start();
    let before = json!({
        "reports": { "integerValue": "4" },
        "images": { "integerValue": "2" },
        "note": { "doubleValue": 0.5 },
        "models": { "mapValue": { "fields": { "0.5.0": { "mapValue": {} } } } },
    });
    fake.stored().documents.insert(
        "days/2027-01-15".into(),
        before.as_object().unwrap().clone(),
    );
    send(&fake, 1, &report(json!({}))).unwrap();
    let mut expected = before;
    expected["reports"] = json!({ "integerValue": "5" });
    expected["false_negatives"] = json!({ "integerValue": "1" });
    expected["generators"] =
        json!({ "mapValue": { "fields": { "flux": { "integerValue": "1" } } } });
    expected["models"]["mapValue"]["fields"]["0.6.0"] = json!({ "mapValue": { "fields": { "reports": { "integerValue": "1" }, "false_negatives": { "integerValue": "1" } } } });
    assert_eq!(json!(fake.stored().documents["days/2027-01-15"]), expected);
}

#[test]
fn a_damaged_counter_is_not_read_as_zero() {
    let fake = Fake::start();
    for damaged in [json!({ "stringValue": "4" }), json!({ "doubleValue": 4.0 })] {
        let fields = json!({ "reports": damaged }).as_object().unwrap().clone();
        fake.stored()
            .documents
            .insert("days/2027-01-15".into(), fields.clone());
        assert_eq!(send(&fake, 1, &report(json!({}))), Err(Refused(503)));
        assert_eq!(stats(&fake.store()), Err(Refused(503)));
        assert_eq!(fake.stored().documents["days/2027-01-15"], fields);
        assert_eq!(fake.stored().open_transactions(), 0);
    }
}

#[test]
fn a_used_id_is_refused() {
    let fake = Fake::start();
    let tally = report(json!({}));
    let path = format!(
        "tickets/{}",
        Key::from_hex(KEY).unwrap().sign(tally.id.as_bytes())
    );
    let ticket = |image: bool, status: &str, digest: Value| json!({ "image": { "booleanValue": image }, "status": { "stringValue": status }, "digest": digest });
    let (none, some) = (json!({ "nullValue": null }), json!({ "stringValue": "ab" }));
    for (ticket, answer) in [
        // Written before comparisons existed.
        (ticket(false, "done", none.clone()), Ok(())),
        (ticket(true, "done", some.clone()), Err(Refused(409))),
        (ticket(false, "done", some), Err(Refused(409))),
        (ticket(false, "processing", none), Err(Refused(409))),
    ] {
        fake.stored()
            .documents
            .insert(path.clone(), ticket.as_object().unwrap().clone());
        assert_eq!(send(&fake, 1, &tally), answer);
    }
    assert_eq!(fake.stored().documents.len(), 1);
}
