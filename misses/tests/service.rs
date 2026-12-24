//! The service over HTTP. Generated reports only.
mod common;

use std::process::Command;
use std::sync::atomic::Ordering;

use axum::body::{to_bytes, Body};
use axum::http::{HeaderMap, Request};
use axum::Router;
use common::{flag, flip, id, Fake, KEY, ORIGIN, START};
use serde_json::{json, Value};
use tintype_misses::policy::{Key, DAY};
use tintype_misses::Role;
use tower::ServiceExt;

const BASE: &str = "/v1/misses";
const COMPARISONS: &str = "/v1/misses/comparisons";
const STATS: &str = "/internal/misses/stats";

struct Reply {
    status: u16,
    headers: HeaderMap,
    body: Vec<u8>,
}

impl Reply {
    fn json(&self) -> Value {
        serde_json::from_slice(&self.body).unwrap()
    }
}

fn call(app: &Router, method: &str, path: &str, headers: &[(&str, &str)], body: &[u8]) -> Reply {
    let mut request = Request::builder()
        .method(method)
        .uri(path)
        .header("X-Forwarded-For", "192.0.2.7");
    for (name, value) in headers {
        if *name == "X-Forwarded-For" {
            request.headers_mut().unwrap().remove(*name);
        }
        request = request.header(*name, *value);
    }
    let request = request.body(Body::from(body.to_vec())).unwrap();
    let runtime = tokio::runtime::Builder::new_current_thread()
        .build()
        .unwrap();
    runtime.block_on(async {
        let response = app.clone().oneshot(request).await.unwrap();
        let (parts, body) = response.into_parts();
        let body = to_bytes(body, usize::MAX).await.unwrap().to_vec();
        Reply {
            status: parts.status.as_u16(),
            headers: parts.headers,
            body,
        }
    })
}

fn post(app: &Router, path: &str, body: &Value) -> Reply {
    call(
        app,
        "POST",
        path,
        &[("Content-Type", "application/json")],
        body.to_string().as_bytes(),
    )
}

fn public(fake: &Fake, enabled: bool) -> Router {
    fake.app(Role::Public {
        origin: ORIGIN.into(),
        key: Key::from_hex(KEY).unwrap(),
        enabled,
    })
}

fn export(fake: &Fake) -> Router {
    fake.app(Role::Export {
        key: Key::from_hex(KEY).unwrap(),
    })
}

fn stats(fake: &Fake) -> Value {
    call(&export(fake), "GET", STATS, &[], b"").json()["stats"].clone()
}

#[test]
fn config_matches_the_live_service() {
    let fake = Fake::start();
    let reply = call(&public(&fake, true), "GET", "/v1/misses/config", &[], b"");
    // The deployed service's public answer on 2026-12-13, byte for byte.
    let live = concat!(
        r#"{"comparison_enabled":true,"consent_version":"2026-12-12","feedback_enabled":true,"images_enabled":false,"#,
        r#""max_bytes":10000000,"max_pixels":50000000,"prelabel_enabled":true}"#,
        "\n"
    );
    assert_eq!(
        (reply.status, reply.body.as_slice()),
        (200, live.as_bytes())
    );
    assert!(fake.stored().calls.is_empty());
}

#[test]
fn photos_are_turned_away() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let form = [("Content-Type", "multipart/form-data; boundary=x")];
    assert_eq!(call(&app, "POST", BASE, &form, b"--x\r\n").status, 503);
    assert_eq!(
        call(&app, "POST", COMPARISONS, &form, b"--x\r\n").status,
        415
    );
    let photo = json!({ "token": "a".repeat(64), "us_adult": true, "creator": true, "permission": true, "consent_version": "2026-12-12" });
    assert_eq!(post(&app, BASE, &flag(photo)).status, 400);
    assert_eq!(
        post(&public(&fake, false), BASE, &flag(json!({}))).status,
        503
    );
    assert!(fake.stored().calls.is_empty());
}

#[test]
fn the_program_refuses_to_start_with_photos_on() {
    let start = |images: &str| {
        let mut command = Command::new(env!("CARGO_BIN_EXE_tintype-misses"));
        command.env_clear().envs([
            ("ROLE", "public"),
            ("SITE_ORIGIN", ORIGIN),
            ("NETWORK_SECRET", KEY),
        ]);
        // Without a project it stops either way, before it opens a port.
        let out = command
            .env("FEEDBACK_ENABLED", "true")
            .env("IMAGES_ENABLED", images)
            .output()
            .unwrap();
        assert!(!out.status.success());
        String::from_utf8(out.stderr).unwrap()
    };
    for on in ["true", "TRUE", "1", "yes"] {
        assert!(start(on).contains("cannot collect images"), "{on}");
    }
    assert!(start("false").contains("GOOGLE_CLOUD_PROJECT"));
}

#[test]
fn settings_are_checked() {
    let role = |settings: &[(&str, &str)]| {
        let settings: Vec<(String, String)> = settings
            .iter()
            .map(|(k, v)| (k.to_string(), v.to_string()))
            .collect();
        Role::configure(move |name| {
            settings
                .iter()
                .find(|(k, _)| k == name)
                .map(|(_, v)| v.clone())
        })
    };
    let public = [
        ("ROLE", "public"),
        ("SITE_ORIGIN", ORIGIN),
        ("NETWORK_SECRET", KEY),
    ];
    assert!(matches!(
        role(&public),
        Ok(Role::Public { enabled: false, .. })
    ));
    assert!(matches!(
        role(&[
            public[0],
            public[1],
            public[2],
            ("FEEDBACK_ENABLED", "true")
        ]),
        Ok(Role::Public { enabled: true, .. })
    ));
    assert!(matches!(
        role(&[("ROLE", "export"), ("EXPORT_SECRET", &format!("{KEY}\n"))]),
        Ok(Role::Export { .. })
    ));
    for bad in [
        &public[..2],
        &[("ROLE", "review")],
        &[("ROLE", "export"), ("EXPORT_SECRET", "73")],
        &[],
    ] {
        assert!(role(bad).is_err());
    }
}

#[test]
fn only_the_website_may_call_from_a_browser() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let preflight = call(&app, "OPTIONS", BASE, &[("Origin", ORIGIN)], b"");
    assert_eq!(preflight.status, 204);
    assert_eq!(preflight.headers["access-control-allow-origin"], ORIGIN);
    assert_eq!(
        preflight.headers["access-control-expose-headers"],
        "Retry-After"
    );
    for other in ["https://example.org", "null", ""] {
        let reply = call(
            &app,
            "POST",
            BASE,
            &[("Origin", other), ("Content-Type", "application/json")],
            flag(json!({})).to_string().as_bytes(),
        );
        assert_eq!(reply.status, 403);
        assert!(!reply.headers.contains_key("access-control-allow-origin"));
    }
    assert_eq!(
        call(
            &app,
            "GET",
            "/v1/misses/config",
            &[("Origin", ORIGIN), ("Origin", "https://example.org")],
            b""
        )
        .status,
        403
    );
    assert!(fake.stored().calls.is_empty());
}

#[test]
fn the_roles_share_no_routes() {
    let fake = Fake::start();
    let (app, reader) = (public(&fake, true), export(&fake));
    for path in [
        "/",
        STATS,
        "/internal/misses/export",
        "/photo/a",
        "/v1/misses/",
        "/v1/misses/delete",
        "/v1/misses/a/b/delete",
    ] {
        assert_eq!(call(&app, "GET", path, &[], b"").status, 404, "{path}");
    }
    for path in ["/", BASE, "/v1/misses/config", "/internal/misses/export"] {
        assert_eq!(call(&reader, "GET", path, &[], b"").status, 404, "{path}");
    }
    assert_eq!(call(&app, "GET", BASE, &[], b"").status, 405);
    assert_eq!(call(&reader, "POST", STATS, &[], b"").status, 405);
    assert_eq!(
        call(&app, "GET", "/v1/misses/config?a=1", &[], b"").status,
        400
    );
    for reply in [
        call(&app, "GET", "/", &[], b""),
        call(&reader, "GET", STATS, &[], b""),
    ] {
        assert_eq!(reply.headers["cache-control"], "no-store, private");
        assert_eq!(reply.headers["x-frame-options"], "DENY");
    }
}

#[test]
fn a_report_is_counted_once_and_not_kept() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let report = flag(json!({}));
    for _ in 0..2 {
        let reply = post(&app, BASE, &report);
        assert_eq!(
            (reply.status, reply.json()),
            (202, json!({ "id": report["id"], "received": true }))
        );
    }
    assert_eq!(
        post(
            &app,
            BASE,
            &flag(json!({ "platform": "ios", "verdict": "inconclusive", "score": 0.4 }))
        )
        .status,
        202
    );
    let stats = stats(&fake);
    assert_eq!(
        (
            &stats["days"][0]["reports"],
            &stats["days"][0]["inconclusive"]
        ),
        (&json!(2), &json!(1))
    );
    assert_eq!(stats["models"]["0.6.0"]["false_negatives"], 1);
    assert_eq!(stats["generators"], json!({ "flux": 2 }));
    let stored = fake.stored().plain().to_string();
    for private in [
        report["id"].as_str().unwrap(),
        "score",
        "192.0.2",
        "verdict",
        "label",
    ] {
        assert!(!stored.contains(private), "{private}");
    }
}

#[test]
fn declared_reports_and_comparisons_have_their_own_counts() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let mut edited =
        flag(json!({ "platform": "ios", "label": "edited", "declared_before_scan": true }));
    edited.as_object_mut().unwrap().remove("generator");
    for report in [
        flag(json!({ "platform": "ios", "declared_before_scan": true })),
        edited,
    ] {
        assert_eq!(post(&app, BASE, &report).status, 202);
    }
    let first = flip(json!({}));
    for _ in 0..2 {
        assert_eq!(
            post(&app, COMPARISONS, &first).json(),
            json!({ "id": first["id"], "received": true })
        );
    }
    // An ID belongs to one kind of report.
    assert_eq!(
        post(&app, BASE, &flag(json!({ "id": first["id"] }))).status,
        409
    );
    for transform in ["resize", "jpeg", "screen"] {
        assert_eq!(
            post(
                &app,
                COMPARISONS,
                &flip(json!({ "transform": transform, "direction": "real_to_ai" }))
            )
            .status,
            202
        );
    }
    let stats = stats(&fake);
    let day = &stats["days"][0];
    for (name, count) in [
        ("reports", 2),
        ("declared_reports", 2),
        ("edited", 1),
        ("flips", 4),
        ("flip_real_to_ai", 3),
        ("flip_ai_to_real", 1),
        ("flip_repost", 1),
        ("flip_resize", 1),
        ("flip_jpeg", 1),
        ("flip_screen", 1),
    ] {
        assert_eq!(day[name], count, "{name}");
    }
    let model = &stats["models"]["0.6.0"];
    assert_eq!(
        (&model["flips"], &model["declared_reports"]),
        (&json!(4), &json!(2))
    );
}

#[test]
fn installed_and_new_detector_versions_are_counted_apart() {
    let fake = Fake::start();
    let app = public(&fake, true);
    for model in ["0.6.0", "0.6.1"] {
        for (path, report) in [
            (BASE, flag(json!({ "platform": "ios", "model": model }))),
            (COMPARISONS, flip(json!({ "model": model }))),
        ] {
            assert_eq!(post(&app, path, &report).status, 202, "{model}");
        }
    }
    for model in ["0.5.0", "0.6.2", "0.6.10", "v0.6.1", "0.6.1 "] {
        let report = flag(json!({ "platform": "ios", "model": model }));
        assert_eq!(post(&app, BASE, &report).status, 400, "{model}");
    }
    let stats = stats(&fake);
    for model in ["0.6.0", "0.6.1"] {
        let counts = &stats["models"][model];
        assert_eq!(
            (&counts["reports"], &counts["flips"]),
            (&json!(1), &json!(1)),
            "{model}"
        );
    }
    assert_eq!(stats["models"].as_object().unwrap().len(), 2);
}

#[test]
fn bad_reports_change_nothing() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let ios = |changes: Value| {
        let mut report = flag(json!({ "platform": "ios" }));
        report
            .as_object_mut()
            .unwrap()
            .extend(changes.as_object().unwrap().clone());
        report
    };
    let mut bad: Vec<(&str, Value)> = [
        json!({ "url": "http://example.org" }),
        json!({ "score": 5 }),
        json!({ "score": true }),
        json!({ "score": "0.24" }),
        json!({ "score": null }),
        json!({ "score": 0.6 }),
        json!({ "model": "x" }),
        json!({ "platform": "android" }),
        json!({ "views": true }),
        json!({ "views": 0 }),
        json!({ "views": 65 }),
        json!({ "views": 5.0 }),
        json!({ "jpeg_quality": 101 }),
        json!({ "second_opinion": 1 }),
        json!({ "generator": "custom" }),
        json!({ "generator": null }),
        json!({ "id": ".." }),
        json!({ "id": "A".repeat(32) }),
        json!({ "label": "real" }),
        json!({ "label": "edited" }),
        json!({ "declared_before_scan": true }),
    ]
    .into_iter()
    .map(|changes| (BASE, flag(changes)))
    .collect();
    bad.extend(
        [
            json!(false),
            json!(1),
            json!("true"),
            Value::Null,
            json!({}),
        ]
        .map(|v| (BASE, ios(json!({ "declared_before_scan": v })))),
    );
    bad.push((BASE, ios(json!({ "score": 0.6 }))));
    bad.extend(
        [
            json!({ "platform": "web" }),
            json!({ "model": "1.0.0" }),
            json!({ "id": "url" }),
            json!({ "score": 0.1 }),
            json!({ "label": "real" }),
            json!({ "transform": "crop" }),
            json!({ "direction": "unknown" }),
            json!({ "direction": ["ai_to_real"] }),
            json!({ "token": "a".repeat(64) }),
        ]
        .map(|changes| (COMPARISONS, flip(changes))),
    );
    for (path, report) in bad {
        let reply = post(&app, path, &report);
        assert_eq!(
            (reply.status, reply.json()),
            (400, json!({ "error": "request_declined" })),
            "{report}"
        );
    }
    let typed = [("Content-Type", "application/json")];
    let twice = flag(json!({}))
        .to_string()
        .replacen('{', r#"{"model":"0.6.0","#, 1);
    for body in [twice.as_str(), "", "[]", "{", "{} {}", r#"{"score":NaN}"#] {
        assert_eq!(
            call(&app, "POST", BASE, &typed, body.as_bytes()).status,
            400,
            "{body}"
        );
    }
    assert_eq!(call(&app, "POST", BASE, &typed, &[b' '; 2049]).status, 413);
    assert_eq!(call(&app, "POST", BASE, &[], b"{}").status, 415);
    assert!(fake.stored().calls.is_empty());
}

#[test]
fn scores_beside_a_cutoff_stay_on_their_side() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let send = |platform: &str, score: &str, verdict: &str| {
        let label = if verdict == "ai" { "real" } else { "edited" };
        let body = format!(
            r#"{{"id":"{}","platform":"{platform}","model":"0.6.0","score":{score},"verdict":"{verdict}","label":"{label}"}}"#,
            id()
        );
        let from = format!("10.0.{}.1", fake.stored().calls.len() % 250);
        call(
            &app,
            "POST",
            BASE,
            &[
                ("Content-Type", "application/json"),
                ("X-Forwarded-For", &from),
            ],
            body.as_bytes(),
        )
        .status
    };
    for (platform, score, right) in [
        ("web", "0.5", "real"),
        ("web", "0.50000000000000011", "ai"),
        ("web", "0.49999999999999994", "real"),
        ("ios", "0.4", "inconclusive"),
        ("ios", "0.39999999999999997", "real"),
        ("ios", "0.6", "inconclusive"),
        ("ios", "0.60000000000000009", "ai"),
        ("web", "0", "real"),
        ("web", "1", "ai"),
        ("web", "1e-400", "real"),
    ] {
        for verdict in ["ai", "real", "inconclusive"] {
            assert_eq!(
                send(platform, score, verdict),
                if verdict == right { 202 } else { 400 },
                "{platform} {score} {verdict}"
            );
        }
    }
}

#[test]
fn quotas_hold_until_midnight() {
    let fake = Fake::start();
    let app = public(&fake, true);
    let from = |address: &str| {
        let body = flag(json!({})).to_string();
        call(
            &app,
            "POST",
            BASE,
            &[
                ("Content-Type", "application/json"),
                ("X-Forwarded-For", address),
            ],
            body.as_bytes(),
        )
    };
    let first = flip(json!({}));
    assert_eq!(post(&app, COMPARISONS, &first).status, 202);
    // The first 29 claim another address; only the last entry counts.
    for i in 0..29 {
        assert_eq!(from(&format!("10.0.{i}.1, 192.0.2.{i}")).status, 202);
    }
    let full = from("192.0.2.200");
    assert_eq!(
        (full.status, full.json()),
        (429, json!({ "error": "request_declined" }))
    );
    assert_eq!(full.headers["retry-after"], (DAY - START % DAY).to_string());
    // A repeat of something already counted still succeeds.
    assert_eq!(post(&app, COMPARISONS, &first).status, 202);
    assert_eq!(from("::ffff:192.0.2.9").status, 429);
    assert_eq!(from("192.0.3.1").status, 202);
    assert_eq!(from("2001:db8::1").status, 202);
    for bad in ["", "unknown", "192.0.2.1,"] {
        assert_eq!(from(bad).status, 503);
    }

    fake.clock.store(START + DAY, Ordering::SeqCst);
    assert_eq!(from("192.0.2.200").status, 202);
    let today = "usage/2027-01-16";
    fake.stored().documents.get_mut(today).unwrap()["flags"] = json!({ "integerValue": "1999" });
    assert_eq!(from("198.51.100.1").status, 202);
    assert_eq!(from("203.0.113.1").status, 429);
    let stored = fake.stored().plain();
    assert_eq!(
        stored[today],
        json!({ "expires": "2027-01-18T08:00:00Z", "flags": 2000 })
    );
    assert_eq!(
        (
            &stored["days/2027-01-15"]["reports"],
            &stored["days/2027-01-16"]["reports"]
        ),
        (&json!(31), &json!(2))
    );
}

#[test]
fn a_withdrawal_reveals_nothing_and_never_claims_a_deletion() {
    let fake = Fake::start();
    let app = public(&fake, false);
    let (id, token) = (id(), "ab".repeat(32));
    let path = format!("{BASE}/{id}/delete");
    assert_eq!(post(&app, &path, &json!({ "token": token })).status, 204);
    for body in [
        json!({}),
        json!({ "token": "a" }),
        json!({ "token": token.to_uppercase() }),
        json!({ "token": token, "id": id }),
    ] {
        assert_eq!(post(&app, &path, &body).status, 400);
    }
    assert_eq!(
        post(&app, "/v1/misses/config/delete", &json!({ "token": token })).status,
        400
    );
    // SHA-256 of the 32 bytes 0xab.
    let digest = "9a2db2e23f1504cd056606553ac049c5e718e8f9ce9233876df1a7a1821af885";
    let item =
        json!({ "status": { "stringValue": "pending" }, "digest": { "stringValue": digest } });
    fake.stored()
        .documents
        .insert(format!("items/{id}"), item.as_object().unwrap().clone());
    assert_eq!(
        post(&app, &path, &json!({ "token": "cd".repeat(32) })).status,
        204
    );
    assert_eq!(post(&app, &path, &json!({ "token": token })).status, 503);
    assert!(fake
        .stored()
        .calls
        .iter()
        .all(|(method, _)| method == "batchGet"));
}

#[test]
fn the_export_is_signed() {
    let fake = Fake::start();
    assert_eq!(
        post(&public(&fake, true), BASE, &flag(json!({}))).status,
        202
    );
    let reply = call(&export(&fake), "GET", STATS, &[], b"");
    assert_eq!(reply.headers["content-type"], "application/json");
    assert_eq!(
        reply.headers["x-misses-signature"],
        Key::from_hex(KEY).unwrap().sign(&reply.body)
    );
    let text = String::from_utf8(reply.body).unwrap();
    assert!(text.starts_with(r#"{"issued_at":1800000000,"stats":{"days":[{"approved":0,"date":"2027-01-15","declared_reports":0,"#));
    assert!(text.ends_with(r#""pending":0}}"#));
}
