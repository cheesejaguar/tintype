//! A Firestore that lives in memory and speaks the same REST calls. It aborts
//! a commit when anything the transaction read has changed, and fails on cue.
#![allow(dead_code)]

use std::collections::{BTreeMap, HashMap, VecDeque};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{mpsc, Arc, Mutex, MutexGuard};

use axum::extract::{Request, State};
use axum::http::{Method, StatusCode};
use axum::Router;
use serde_json::{json, Map, Value};
use tintype_misses::firestore::Firestore;
use tintype_misses::store::Document;
use tintype_misses::{app, Role, Service};

pub const ORIGIN: &str = "https://cheesejaguar.github.io";
/// The key the Python tests use: 32 times the letter s.
pub const KEY: &str = "7373737373737373737373737373737373737373737373737373737373737373";
/// 2027-01-15 08:00:00 UTC.
pub const START: u64 = 1_800_000_000;
const ROOT: &str = "projects/test/databases/tintype-misses/documents";

#[derive(Clone, Copy, PartialEq)]
pub enum Fault {
    /// Do nothing and answer with this status. 401 also revokes the token.
    Status(u16),
    /// Do the work, then lose the answer.
    Lost,
    /// Leave the first part out of a streamed reply.
    Cut,
    /// Send an error in place of a streamed reply's parts, with status 200.
    Broken,
}

#[derive(Default)]
pub struct Stored {
    pub documents: BTreeMap<String, Document>,
    versions: HashMap<String, u64>,
    open: HashMap<String, HashMap<String, u64>>,
    serial: u64,
    /// Faults still to come, each for the next call of that method.
    pub faults: VecDeque<(&'static str, Fault)>,
    /// Every call so far.
    pub calls: Vec<(String, Value)>,
    pub aborted: usize,
    /// Goes up when a token is revoked.
    tokens: usize,
}

impl Stored {
    fn reply(&mut self, method: &str, body: &Value) -> Result<Value, u16> {
        let path = |name: &Value| {
            name.as_str()
                .and_then(|n| n.strip_prefix(ROOT)?.strip_prefix('/'))
                .map(str::to_owned)
        };
        let transaction = body["transaction"].as_str();
        match method {
            "beginTransaction" => {
                assert!(body["options"]["readOnly"].is_null());
                self.serial += 1;
                let id = format!("{:08}", self.serial);
                self.open.insert(id.clone(), HashMap::new());
                Ok(json!({ "transaction": id }))
            }
            "batchGet" => {
                // Out of order, as Firestore may. The day's totals come first.
                let mut parts = vec![];
                for name in body["documents"].as_array().ok_or(400u16)?.iter().rev() {
                    let path = path(name).ok_or(400u16)?;
                    if let Some(id) = transaction {
                        let version = self.versions.get(&path).copied().unwrap_or(0);
                        self.open
                            .get_mut(id)
                            .ok_or(400u16)?
                            .insert(path.clone(), version);
                    }
                    parts.push(match self.documents.get(&path) {
                        Some(fields) => json!({ "found": self.document(&path, fields) }),
                        None => json!({ "missing": name }),
                    });
                }
                Ok(parts.into())
            }
            "commit" => {
                let seen = self.open.remove(transaction.ok_or(400u16)?).ok_or(400u16)?;
                if seen.iter().any(|(path, version)| {
                    self.versions.get(path).copied().unwrap_or(0) != *version
                }) {
                    self.aborted += 1;
                    return Err(409);
                }
                for write in body["writes"].as_array().into_iter().flatten() {
                    let path = path(&write["update"]["name"]).ok_or(400u16)?;
                    let fields = write["update"]["fields"].as_object().ok_or(400u16)?.clone();
                    self.serial += 1;
                    self.versions.insert(path.clone(), self.serial);
                    self.documents.insert(path, fields);
                }
                Ok(json!({ "commitTime": "2027-01-15T08:00:00Z" }))
            }
            "rollback" => self
                .open
                .remove(transaction.ok_or(400u16)?)
                .map(|_| json!({}))
                .ok_or(400),
            "runQuery" => {
                let collection = body["structuredQuery"]["from"][0]["collectionId"]
                    .as_str()
                    .ok_or(400u16)?;
                let prefix = format!("{collection}/");
                let rows = self
                    .documents
                    .iter()
                    .filter(|(path, _)| path.starts_with(&prefix));
                let mut parts: Vec<Value> = rows
                    .map(|(path, fields)| json!({ "document": self.document(path, fields) }))
                    .collect();
                parts.push(json!({ "readTime": "2027-01-15T08:00:00Z" }));
                Ok(parts.into())
            }
            _ => Err(404),
        }
    }

    fn document(&self, path: &str, fields: &Document) -> Value {
        let mut document =
            json!({ "name": format!("{ROOT}/{path}"), "updateTime": "2027-01-15T08:00:00Z" });
        if !fields.is_empty() {
            document["fields"] = json!(fields);
        }
        document
    }

    pub fn open_transactions(&self) -> usize {
        self.open.len()
    }

    /// All documents as ordinary JSON.
    pub fn plain(&self) -> Value {
        fn plain(value: &Value) -> Value {
            let (kind, value) = value
                .as_object()
                .and_then(|v| v.iter().next())
                .expect("a typed value");
            match kind.as_str() {
                "integerValue" => json!(value.as_str().unwrap().parse::<i64>().unwrap()),
                "mapValue" => value["fields"]
                    .as_object()
                    .into_iter()
                    .flatten()
                    .map(|(k, v)| (k.clone(), plain(v)))
                    .collect(),
                _ => value.clone(),
            }
        }
        let fields = |document: &Document| {
            document
                .iter()
                .map(|(k, v)| (k.clone(), plain(v)))
                .collect::<Value>()
        };
        self.documents
            .iter()
            .map(|(path, document)| (path.clone(), fields(document)))
            .collect()
    }
}

/// The fake's address and contents, and a clock the tests turn.
#[derive(Clone)]
pub struct Fake {
    pub url: String,
    pub clock: Arc<AtomicU64>,
    stored: Arc<Mutex<Stored>>,
}

impl Fake {
    pub fn start() -> Self {
        let (send, receive) = mpsc::channel();
        let stored = Arc::new(Mutex::new(Stored::default()));
        let state = stored.clone();
        std::thread::spawn(move || {
            let runtime = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .unwrap();
            runtime.block_on(async {
                let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
                send.send(format!("http://{}", listener.local_addr().unwrap()))
                    .unwrap();
                axum::serve(listener, Router::new().fallback(google).with_state(state))
                    .await
                    .unwrap();
            });
        });
        Self {
            url: receive.recv().unwrap(),
            clock: Arc::new(AtomicU64::new(START)),
            stored,
        }
    }

    pub fn stored(&self) -> MutexGuard<'_, Stored> {
        self.stored.lock().unwrap()
    }

    pub fn store(&self) -> Firestore {
        Firestore::at(&self.url, &self.url, "test")
    }

    pub fn app(&self, role: Role) -> Router {
        let clock = self.clock.clone();
        app(Service {
            role,
            store: self.store(),
            clock: Box::new(move || clock.load(Ordering::SeqCst)),
        })
    }
}

async fn google(
    State(stored): State<Arc<Mutex<Stored>>>,
    request: Request,
) -> (StatusCode, String) {
    let (parts, body) = request.into_parts();
    let body = axum::body::to_bytes(body, usize::MAX).await.unwrap();
    let mut stored = stored.lock().unwrap();
    let token = format!("t{}ken", stored.tokens);
    if parts.uri.path() == "/computeMetadata/v1/instance/service-accounts/default/token" {
        assert_eq!(parts.headers["metadata-flavor"], "Google");
        let reply = json!({ "access_token": token, "expires_in": 3599, "token_type": "Bearer" });
        return (StatusCode::OK, reply.to_string());
    }
    if parts.headers["authorization"] != format!("Bearer {token}") {
        return (StatusCode::UNAUTHORIZED, String::new());
    }
    assert_eq!(parts.method, Method::POST);
    let method = parts.uri.path().strip_prefix(&format!("/v1/{ROOT}:"));
    let method = method.expect("a Firestore method").to_owned();
    let body: Value = serde_json::from_slice(&body).unwrap();

    stored.calls.push((method.clone(), body.clone()));
    let next = stored.faults.iter().position(|(m, _)| *m == method);
    let fault = next
        .and_then(|i| stored.faults.remove(i))
        .map(|(_, fault)| fault);
    let mut reply = match fault {
        Some(Fault::Status(status)) => {
            stored.tokens += usize::from(status == 401);
            Err(status)
        }
        _ => stored.reply(&method, &body),
    };
    match (fault, &mut reply) {
        (Some(Fault::Lost), _) => reply = Err(503),
        (Some(Fault::Cut), Ok(Value::Array(parts))) => drop(parts.remove(0)),
        (Some(Fault::Broken), Ok(Value::Array(parts))) => {
            *parts = vec![json!({ "error": { "code": 503 } })]
        }
        _ => {}
    }
    match reply {
        Ok(reply) => (StatusCode::OK, reply.to_string()),
        // Google's errors can quote document names, so the text must not leak.
        Err(status) => (
            StatusCode::from_u16(status).unwrap(),
            json!([{ "error": { "code": status, "message": "secret-detail" } }]).to_string(),
        ),
    }
}

pub fn id() -> String {
    use std::hash::{BuildHasher, Hasher, RandomState};
    let half = || RandomState::new().build_hasher().finish();
    format!("{:016x}{:016x}", half(), half())
}

fn with(mut base: Value, changes: Value) -> Value {
    let fields = base.as_object_mut().unwrap();
    fields.extend(changes.as_object().cloned().unwrap_or_else(Map::new));
    base
}

/// A correction from the website, with changes.
pub fn flag(changes: Value) -> Value {
    with(
        json!({ "id": id(), "platform": "web", "score": 0.24, "verdict": "real", "label": "ai", "model": "0.6.0", "generator": "flux" }),
        changes,
    )
}

/// A comparison from the iPhone, with changes.
pub fn flip(changes: Value) -> Value {
    with(
        json!({ "id": id(), "platform": "ios", "model": "0.6.0", "transform": "repost", "direction": "ai_to_real" }),
        changes,
    )
}
