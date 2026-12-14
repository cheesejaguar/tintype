//! Serve the program over an in-memory Firestore for `contract/`. Takes four
//! ports: public, paused, export and control.
#[path = "../tests/common/mod.rs"]
mod common;

use std::net::SocketAddr;
use std::sync::atomic::Ordering;

use axum::extract::{Request, State};
use axum::Router;
use common::{Fake, KEY, ORIGIN};
use serde_json::{json, Value};
use tintype_misses::policy::Key;
use tintype_misses::Role;

/// `/state` reads or replaces the documents, `/clock` sets the time, `/calls`
/// lists what reached the store, and `/firestore` says where the store is.
async fn control(State(fake): State<Fake>, request: Request) -> String {
    let (parts, body) = request.into_parts();
    let body = axum::body::to_bytes(body, usize::MAX).await.unwrap();
    let body: Option<Value> = serde_json::from_slice(&body).ok();
    match (parts.uri.path(), body) {
        ("/state", None) => fake.stored().plain().to_string(),
        ("/state", Some(documents)) => {
            let typed = |(path, fields): (&String, &Value)| {
                (path.clone(), fields.as_object().unwrap().clone())
            };
            fake.stored().documents = documents.as_object().unwrap().iter().map(typed).collect();
            String::new()
        }
        ("/clock", Some(now)) => {
            fake.clock.store(now.as_u64().unwrap(), Ordering::SeqCst);
            String::new()
        }
        ("/calls", _) => json!(std::mem::take(&mut fake.stored().calls)).to_string(),
        ("/firestore", _) => fake.url.clone(),
        other => panic!("unknown control {other:?}"),
    }
}

fn main() {
    let ports: Vec<u16> = std::env::args()
        .skip(1)
        .map(|port| port.parse().expect("a port"))
        .collect();
    let key = || Key::from_hex(KEY).unwrap();
    let fake = Fake::start();
    let public = |enabled| {
        fake.app(Role::Public {
            origin: ORIGIN.into(),
            key: key(),
            enabled,
        })
    };
    let apps = [
        public(true),
        public(false),
        fake.app(Role::Export { key: key() }),
        Router::new().fallback(control).with_state(fake.clone()),
    ];
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap();
    runtime.block_on(async {
        for (app, port) in apps.into_iter().zip(ports) {
            let listener = tokio::net::TcpListener::bind(("127.0.0.1", port))
                .await
                .unwrap();
            let app = app.into_make_service_with_connect_info::<SocketAddr>();
            tokio::spawn(async { axum::serve(listener, app).await });
        }
        std::future::pending::<()>().await
    });
}
