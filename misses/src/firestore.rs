//! The part of Firestore's REST API this service needs: strongly consistent
//! reads, one query and one kind of transaction.

use std::sync::{Mutex, PoisonError};
use std::time::{Duration, Instant};

use serde_json::{json, Value};

use crate::policy::{Refused, Result};
use crate::store::Document;

const DATABASE: &str = "tintype-misses";
/// One call, and how long to keep starting new attempts. Both clients give up
/// after 30 seconds and Cloud Run after 60.
const CALL: Duration = Duration::from_secs(8);
const PERSIST: Duration = Duration::from_secs(15);
const REPLY_LIMIT: u64 = 32 << 20;

/// Why an attempt failed.
enum Trouble {
    /// The service's own answer, not a fault.
    Refused(Refused),
    /// The call that failed and its HTTP status, 0 without a usable reply.
    Failed(&'static str, u16),
}

type Attempt<T> = std::result::Result<T, Trouble>;

pub struct Firestore {
    agent: ureq::Agent,
    documents: String,
    tokens: String,
    token: Mutex<Option<(String, Instant)>>,
}

impl Firestore {
    pub fn new(project: &str) -> Self {
        Self::at(
            "https://firestore.googleapis.com",
            "http://metadata.google.internal",
            project,
        )
    }

    /// Use other hosts, for tests.
    pub fn at(api: &str, metadata: &str, project: &str) -> Self {
        let config = ureq::Agent::config_builder()
            .http_status_as_error(false)
            .max_redirects(0)
            .proxy(None)
            .timeout_global(Some(CALL));
        Self {
            agent: config.build().into(),
            documents: format!("{api}/v1/projects/{project}/databases/{DATABASE}/documents"),
            tokens: format!(
                "{metadata}/computeMetadata/v1/instance/service-accounts/default/token"
            ),
            token: Mutex::new(None),
        }
    }

    /// Read documents outside a transaction.
    pub fn read<const N: usize>(&self, paths: [String; N]) -> Result<[Option<Document>; N]> {
        persist(|| self.fetch(&paths, None))
    }

    /// Every document of a collection, with its name.
    pub fn list(&self, collection: &str) -> Result<Vec<(String, Document)>> {
        let query = json!({ "structuredQuery": { "from": [{ "collectionId": collection }] } });
        persist(|| {
            let mut documents = vec![];
            for part in self.stream("runQuery", &query)? {
                // A part without a document only reports progress.
                if let Some(document) = part.get("document") {
                    let name = path(&document["name"])
                        .and_then(|path| path.strip_prefix(collection)?.strip_prefix('/'));
                    let name = name.ok_or(Trouble::Failed("runQuery", 0))?;
                    documents.push((name.to_owned(), fields(document)));
                }
            }
            Ok(documents)
        })
    }

    /// Read documents, let `change` edit them, and write them all back, as one
    /// step. `change` returns false to leave everything as it was. It runs
    /// again if another writer got in first, or if an answer was lost.
    ///
    /// A lost answer may hide a commit that worked. Starting over is safe
    /// because the caller's first document records what it has already done.
    pub fn transact<const N: usize>(
        &self,
        paths: &[String; N],
        change: &dyn Fn(&mut [Option<Document>; N]) -> Result<bool>,
    ) -> Result<()> {
        // Naming the attempt that lost keeps its place in the queue.
        let mut lost: Option<Value> = None;
        persist(|| {
            let mode = lost
                .take()
                .map_or_else(|| json!({}), |id| json!({ "retryTransaction": id }));
            let begun = self.call(
                "beginTransaction",
                &json!({ "options": { "readWrite": mode } }),
            )?;
            let id = begun
                .get("transaction")
                .ok_or(Trouble::Failed("beginTransaction", 0))?;
            let edited = self.fetch(paths, Some(id)).and_then(|mut documents| {
                match change(&mut documents) {
                    Ok(true) => Ok(Some(documents)),
                    Ok(false) => Ok(None),
                    Err(refused) => Err(Trouble::Refused(refused)),
                }
            });
            let Ok(Some(documents)) = edited else {
                // Let go of the documents. An abandoned transaction also expires.
                let _ = self.call("rollback", &json!({ "transaction": id }));
                return edited.map(|_| ());
            };
            let writes: Vec<Value> = paths
                .iter()
                .zip(documents)
                .filter_map(|(path, fields)| {
                    Some(json!({ "update": { "name": self.name(path), "fields": fields? } }))
                })
                .collect();
            let committed = self.call("commit", &json!({ "transaction": id, "writes": writes }));
            match &committed {
                Ok(_) => {}
                Err(Trouble::Failed(_, 409)) => lost = Some(id.clone()),
                // It may not have happened, and would then hold the documents
                // until it expires. Rolling back one that did does nothing.
                Err(_) => drop(self.call("rollback", &json!({ "transaction": id }))),
            }
            committed.map(|_| ())
        })
    }

    /// A document's full name, from its path below the database.
    fn name(&self, path: &str) -> String {
        let root = self
            .documents
            .split_once("/v1/")
            .map_or("", |(_, root)| root);
        format!("{root}/{path}")
    }

    fn fetch<const N: usize>(
        &self,
        paths: &[String; N],
        transaction: Option<&Value>,
    ) -> Attempt<[Option<Document>; N]> {
        let names: Vec<String> = paths.iter().map(|path| self.name(path)).collect();
        let mut body = json!({ "documents": names });
        if let Some(id) = transaction {
            body["transaction"] = id.clone();
        }
        let mut found = [const { None }; N];
        for part in self.stream("batchGet", &body)? {
            let (name, document) = match (part.get("found"), part.get("missing")) {
                (Some(document), _) => (&document["name"], Some(fields(document))),
                (_, Some(name)) => (name, None),
                // A part with neither only reports progress.
                _ => continue,
            };
            if let Some(i) = paths.iter().position(|known| path(name) == Some(known)) {
                found[i] = Some(document);
            }
        }
        // A document the reply leaves out is unknown, not absent. Taking it
        // for absent would restart its counts.
        if found.iter().any(Option::is_none) {
            return Err(Trouble::Failed("batchGet", 0));
        }
        Ok(found.map(Option::flatten))
    }

    /// Call a streaming method, whose reply is an array.
    fn stream(&self, method: &'static str, body: &Value) -> Attempt<Vec<Value>> {
        match self.call(method, body)? {
            Value::Array(parts) if parts.iter().all(|part| part.get("error").is_none()) => {
                Ok(parts)
            }
            _ => Err(Trouble::Failed(method, 0)),
        }
    }

    fn call(&self, method: &'static str, body: &Value) -> Attempt<Value> {
        let request = self
            .agent
            .post(format!("{}:{method}", self.documents))
            .header("Authorization", format!("Bearer {}", self.token()?))
            .content_type("application/json");
        let reply = answer(method, request.send(body.to_string()));
        if let Err(Trouble::Failed(_, 401)) = reply {
            *self.held() = None;
        }
        reply
    }

    fn held(&self) -> std::sync::MutexGuard<'_, Option<(String, Instant)>> {
        self.token.lock().unwrap_or_else(PoisonError::into_inner)
    }

    /// An access token for the service account this container runs as.
    fn token(&self) -> Attempt<String> {
        let mut held = self.held();
        if let Some((token, until)) = &*held {
            if Instant::now() < *until {
                return Ok(token.clone());
            }
        }
        let reply = answer(
            "token",
            self.agent
                .get(&self.tokens)
                .header("Metadata-Flavor", "Google")
                .call(),
        )?;
        let (Some(token), Some(life)) =
            (reply["access_token"].as_str(), reply["expires_in"].as_u64())
        else {
            return Err(Trouble::Failed("token", 0));
        };
        // The metadata server hands out a fresh token four minutes before the
        // old one ends. Google's own clients renew at 3:45.
        *held = Some((
            token.to_owned(),
            Instant::now() + Duration::from_secs(life.saturating_sub(225)),
        ));
        Ok(token.to_owned())
    }
}

/// Read a reply. Its text goes no further: an error can quote document names.
fn answer(
    method: &'static str,
    reply: std::result::Result<ureq::http::Response<ureq::Body>, ureq::Error>,
) -> Attempt<Value> {
    let mut reply = reply.map_err(|_| Trouble::Failed(method, 0))?;
    if reply.status() != 200 {
        return Err(Trouble::Failed(method, reply.status().as_u16()));
    }
    let body = reply
        .body_mut()
        .with_config()
        .limit(REPLY_LIMIT)
        .read_to_vec();
    body.ok()
        .and_then(|body| serde_json::from_slice(&body).ok())
        .ok_or(Trouble::Failed(method, 0))
}

/// The path below the database, from a document's full name.
fn path(name: &Value) -> Option<&str> {
    name.as_str()?
        .split_once("/documents/")
        .map(|(_, path)| path)
}

fn fields(document: &Value) -> Document {
    document
        .get("fields")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default()
}

/// Repeat an attempt while its failure looks temporary.
fn persist<T>(mut attempt: impl FnMut() -> Attempt<T>) -> Result<T> {
    let started = Instant::now();
    let mut pause = Duration::from_millis(20);
    loop {
        let (method, status) = match attempt() {
            Ok(value) => return Ok(value),
            Err(Trouble::Refused(refused)) => return Err(refused),
            Err(Trouble::Failed(method, status)) => (method, status),
        };
        let temporary = matches!(status, 0 | 401 | 408 | 409 | 429 | 500 | 502 | 503 | 504);
        if !temporary || started.elapsed() > PERSIST {
            eprintln!("Misses service unavailable: {method} {status}");
            return Err(Refused(503));
        }
        // Vary the pause, or two writers that collided would collide again.
        std::thread::sleep(pause.mul_f64(0.5 + random()));
        pause = (pause * 2).min(Duration::from_secs(2));
    }
}

/// A number from 0 to 1. The standard library seeds each hasher at random.
fn random() -> f64 {
    use std::hash::{BuildHasher, Hasher, RandomState};
    RandomState::new().build_hasher().finish() as f64 / u64::MAX as f64
}
