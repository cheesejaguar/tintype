//! The counters, and the one transaction that changes them.

use serde_json::{json, Map, Value};
use subtle::ConstantTimeEq;

use crate::firestore::Firestore;
use crate::policy::{
    day, ensure, timestamp, unavailable, Key, Result, Tally, DAILY_LIMIT, DAY, NETWORK_LIMIT,
};

/// A document's fields in Firestore's own JSON. Fields this program does not
/// know pass through a rewrite unchanged.
pub type Document = Map<String, Value>;

const DAILY: &[&str] = &[
    "reports",
    "images",
    "approved",
    "rejected",
    "false_positives",
    "false_negatives",
    "edited",
    "inconclusive",
    "declared_reports",
    "flips",
    "flip_repost",
    "flip_resize",
    "flip_jpeg",
    "flip_screen",
    "flip_ai_to_real",
    "flip_real_to_ai",
];
const PER_MODEL: &[&str] = &[
    "reports",
    "false_positives",
    "false_negatives",
    "declared_reports",
    "flips",
];

/// A counter's value, zero if absent. Anything but an integer is an error: it
/// must never read as zero and restart a count.
fn number(document: &Document, name: &str) -> Result<i64> {
    match document.get(name) {
        None => Ok(0),
        Some(value) => {
            let count = value["integerValue"].as_str().and_then(|n| n.parse().ok());
            count.ok_or_else(|| unavailable("a counter is not an integer"))
        }
    }
}

pub fn increment(document: &mut Document, name: &str) -> Result<()> {
    let next = number(document, name)? + 1;
    document.insert(name.into(), json!({ "integerValue": next.to_string() }));
    Ok(())
}

/// The map field `name`, created if absent.
pub fn nested<'a>(document: &'a mut Document, name: &str) -> Result<&'a mut Document> {
    let field = document
        .entry(name)
        .or_insert_with(|| json!({ "mapValue": {} }));
    let map = field.get_mut("mapValue").and_then(Value::as_object_mut);
    // Firestore leaves `fields` out of an empty map.
    let fields = map.and_then(|map| {
        map.entry("fields")
            .or_insert_with(|| json!({}))
            .as_object_mut()
    });
    fields.ok_or_else(|| unavailable("a group of counters is not a map"))
}

/// The entries of the map field `name`, none if absent.
fn entries(document: &Document, name: &str) -> Result<Document> {
    match document.get(name).map(|field| &field["mapValue"]) {
        None => Ok(Map::new()),
        Some(Value::Object(map)) => Ok(map
            .get("fields")
            .and_then(Value::as_object)
            .cloned()
            .unwrap_or_default()),
        Some(_) => Err(unavailable("a group of counters is not a map")),
    }
}

/// Count a report once, however often it is sent and whatever else arrives at
/// the same time. Too many reports is 429; a used ID is 409.
pub fn count(store: &Firestore, key: &Key, now: u64, network: &str, tally: &Tally) -> Result<()> {
    let today = day(now);
    let paths = [
        format!("tickets/{}", key.sign(tally.id.as_bytes())),
        format!("networks/{network}"),
        format!("usage/{today}"),
        format!("days/{today}"),
    ];
    let expires = json!({ "timestampValue": timestamp(now + 2 * DAY) });
    store.transact(&paths, &|[ticket, network, usage, totals]| {
        if let Some(seen) = ticket {
            let is = |name: &str| {
                seen.get(name)
                    .is_some_and(|field| field["booleanValue"] == true)
            };
            let photo = is("image")
                || seen
                    .get("digest")
                    .is_some_and(|digest| digest.get("nullValue").is_none());
            let done = seen
                .get("status")
                .is_some_and(|status| status["stringValue"] == "done");
            ensure(!photo && done && is("comparison") == tally.comparison, 409)?;
            return Ok(false);
        }
        for (attempts, most) in [(network, NETWORK_LIMIT), (usage, DAILY_LIMIT)] {
            let attempts = attempts
                .get_or_insert_with(|| Map::from_iter([("expires".into(), expires.clone())]));
            ensure(number(attempts, "flags")? < most, 429)?;
            increment(attempts, "flags")?;
        }
        tally.add_to(totals.get_or_insert_default())?;
        let fields = json!({
            "image": { "booleanValue": false },
            "comparison": { "booleanValue": tally.comparison },
            "digest": { "nullValue": null },
            "expires": expires,
            "status": { "stringValue": "done" },
        });
        *ticket = fields.as_object().cloned();
        Ok(true)
    })
}

/// Answer a request to delete a photo. This program stores none, so there is
/// normally nothing to do. If an earlier release left one behind, say the
/// service is unavailable: the sender keeps the key and can try again. An
/// unknown ID and a wrong key look the same as success.
pub fn withdraw(store: &Firestore, id: &str, digest: &str) -> Result<()> {
    let [item] = store.read([format!("items/{id}")])?;
    let owner = item
        .as_ref()
        .and_then(|item| item.get("digest")?["stringValue"].as_str())
        .unwrap_or_default();
    if owner.as_bytes().ct_eq(digest.as_bytes()).into() {
        return Err(unavailable(
            "a photo waits for the release that stored it to delete it",
        ));
    }
    Ok(())
}

/// Every day's totals, and the same summed by model and generator.
pub fn stats(store: &Firestore) -> Result<Value> {
    let [queue] = store.read(["limits/queue".into()])?;
    let mut documents = store.list("days")?;
    documents.sort_by(|a, b| a.0.cmp(&b.0));
    let (mut days, mut models, mut generators) = (vec![], Map::new(), Map::new());
    let add = |sums: &mut Map<String, Value>, name: &str, counts: &Document| -> Result<()> {
        let sum = sums.get(name).and_then(Value::as_i64).unwrap_or(0) + number(counts, name)?;
        sums.insert(name.into(), sum.into());
        Ok(())
    };
    for (date, totals) in documents {
        let counts = entries(&totals, "generators")?;
        for name in counts.keys() {
            add(&mut generators, name, &counts)?;
        }
        let versions = entries(&totals, "models")?;
        for version in versions.keys() {
            let counts = entries(&versions, version)?;
            let mut sums = models
                .remove(version)
                .and_then(|sums| sums.as_object().cloned())
                .unwrap_or_default();
            for name in PER_MODEL {
                add(&mut sums, name, &counts)?;
            }
            models.insert(version.clone(), sums.into());
        }
        let mut daily = Map::from_iter([("date".into(), date.into())]);
        for name in DAILY {
            daily.insert((*name).into(), number(&totals, name)?.into());
        }
        days.push(daily);
    }
    let pending = number(&queue.unwrap_or_default(), "pending")?;
    Ok(json!({ "days": days, "generators": generators, "models": models, "pending": pending }))
}
