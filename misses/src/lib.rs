//! Tintype's reporting service. The public role counts anonymous corrections.
//! The export role gives the owner's dashboard signed totals. Neither accepts,
//! stores or returns a photo.

pub mod firestore;
pub mod policy;
pub mod store;

use std::net::SocketAddr;
use std::sync::Arc;

use axum::body::{to_bytes, Body};
use axum::extract::{ConnectInfo, Request, State};
use axum::http::header::{self, HeaderMap, HeaderName, HeaderValue};
use axum::http::request::Parts;
use axum::http::{Method, StatusCode};
use axum::response::{IntoResponse, Response};
use axum::Router;
use serde_json::{json, Value};

use firestore::Firestore;
use policy::{ensure, unavailable, Key, Refused, Result};

pub enum Role {
    Public {
        /// The one website that may call from a browser.
        origin: String,
        /// Names networks and report IDs in the store.
        key: Key,
        enabled: bool,
    },
    /// Runs as its own service, closed to anonymous callers by Cloud Run.
    Export { key: Key },
}

impl Role {
    /// Read the role from the environment, or say why it cannot start.
    pub fn configure(get: impl Fn(&str) -> Option<String>) -> std::result::Result<Self, String> {
        // There is no code here to screen a photo. Never run as if there were.
        let images = get("IMAGES_ENABLED").unwrap_or_default();
        if !matches!(images.trim().to_ascii_lowercase().as_str(), "" | "false") {
            return Err(
                "this release cannot collect images, so IMAGES_ENABLED must be false".into(),
            );
        }
        let need = |name: &str| {
            get(name)
                .filter(|value| !value.is_empty())
                .ok_or(format!("{name} is not set"))
        };
        let key = |name: &str| {
            Key::from_hex(&need(name)?).ok_or(format!("{name} must be 64 hexadecimal digits"))
        };
        match need("ROLE")?.as_str() {
            "public" => Ok(Self::Public {
                origin: need("SITE_ORIGIN")?,
                key: key("NETWORK_SECRET")?,
                enabled: get("FEEDBACK_ENABLED").as_deref() == Some("true"),
            }),
            "export" => Ok(Self::Export {
                key: key("EXPORT_SECRET")?,
            }),
            _ => Err("ROLE must be public or export".into()),
        }
    }
}

pub struct Service {
    pub role: Role,
    pub store: Firestore,
    /// Unix seconds.
    pub clock: Box<dyn Fn() -> u64 + Send + Sync>,
}

pub fn app(service: Service) -> Router {
    // One handler, because the checks that come before routing also cover
    // unknown paths.
    Router::new()
        .fallback(respond)
        .with_state(Arc::new(service))
}

const PRIVACY: [(HeaderName, &str); 5] = [
    (header::CACHE_CONTROL, "no-store, private"),
    (header::REFERRER_POLICY, "no-referrer"),
    (header::X_CONTENT_TYPE_OPTIONS, "nosniff"),
    (header::X_FRAME_OPTIONS, "DENY"),
    (
        header::CONTENT_SECURITY_POLICY,
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'",
    ),
];
const CORS: [(HeaderName, &str); 4] = [
    (header::ACCESS_CONTROL_ALLOW_METHODS, "GET, POST, OPTIONS"),
    (header::ACCESS_CONTROL_ALLOW_HEADERS, "Content-Type"),
    (header::ACCESS_CONTROL_EXPOSE_HEADERS, "Retry-After"),
    (header::VARY, "Origin"),
];

async fn respond(State(service): State<Arc<Service>>, request: Request) -> Response {
    // The value is sent back only when it is the website's own.
    let website = match &service.role {
        Role::Public { origin, .. } => {
            from_website(request.headers(), origin).then(|| HeaderValue::from_str(origin))
        }
        Role::Export { .. } => None,
    };
    let mut response = service
        .answer(request)
        .await
        .unwrap_or_else(|refused| service.refusal(refused));
    let headers = response.headers_mut();
    headers.extend(PRIVACY.map(|(name, value)| (name, HeaderValue::from_static(value))));
    if let Some(Ok(origin)) = website {
        headers.insert(header::ACCESS_CONTROL_ALLOW_ORIGIN, origin);
        headers.extend(CORS.map(|(name, value)| (name, HeaderValue::from_static(value))));
    }
    response
}

/// Whether the request carries the website's origin, once.
fn from_website(headers: &HeaderMap, origin: &str) -> bool {
    let mut origins = headers.get_all(header::ORIGIN).iter();
    origins.next().is_some_and(|value| value == origin) && origins.next().is_none()
}

impl Service {
    async fn answer(self: &Arc<Self>, request: Request) -> Result<Response> {
        ensure(request.uri().query().is_none_or(str::is_empty), 400)?;
        let (parts, body) = request.into_parts();
        match &self.role {
            Role::Public {
                origin, enabled, ..
            } => {
                let browser = parts.headers.contains_key(header::ORIGIN);
                ensure(!browser || from_website(&parts.headers, origin), 403)?;
                if parts.method == Method::OPTIONS {
                    return Ok(StatusCode::NO_CONTENT.into_response());
                }
                self.public(*enabled, &parts, body).await
            }
            Role::Export { .. } => self.export(&parts).await,
        }
    }

    async fn public(
        self: &Arc<Self>,
        enabled: bool,
        parts: &Parts,
        body: Body,
    ) -> Result<Response> {
        let post = || ensure(parts.method == Method::POST, 405);
        let route = parts
            .uri
            .path()
            .strip_prefix("/v1/misses")
            .ok_or(Refused(404))?;
        match route {
            "/config" => {
                ensure(matches!(parts.method, Method::GET | Method::HEAD), 405)?;
                Ok(reply(
                    StatusCode::OK,
                    json!({
                        "feedback_enabled": enabled,
                        "prelabel_enabled": enabled,
                        "comparison_enabled": enabled,
                        "images_enabled": false,
                        "consent_version": policy::CONSENT,
                        "max_bytes": policy::MAX_BYTES,
                        "max_pixels": policy::MAX_PIXELS,
                    }),
                ))
            }
            "" => {
                post()?;
                // Photo intake is closed: turn an upload away unread.
                ensure(
                    enabled && media_type(&parts.headers) != "multipart/form-data",
                    503,
                )?;
                self.count(parts, policy::correction(&json_body(parts, body).await?)?)
                    .await
            }
            "/comparisons" => {
                post()?;
                ensure(enabled, 503)?;
                self.count(parts, policy::comparison(&json_body(parts, body).await?)?)
                    .await
            }
            // Works while reports are paused.
            _ => {
                let id = route
                    .strip_prefix('/')
                    .and_then(|rest| rest.strip_suffix("/delete"));
                let id = id
                    .filter(|id| !id.is_empty() && !id.contains('/'))
                    .ok_or(Refused(404))?
                    .to_owned();
                post()?;
                let digest = policy::withdrawal(&json_body(parts, body).await?)?;
                policy::check_id(&id)?;
                self.blocking(move |service| store::withdraw(&service.store, &id, &digest))
                    .await?;
                Ok(StatusCode::NO_CONTENT.into_response())
            }
        }
    }

    async fn count(self: &Arc<Self>, parts: &Parts, tally: policy::Tally) -> Result<Response> {
        let address = client_address(parts);
        self.blocking(move |service| {
            let Role::Public { key, .. } = &service.role else {
                return Err(Refused(404));
            };
            let now = (service.clock)();
            let network = policy::network_key(key, now, &address)?;
            store::count(&service.store, key, now, &network, &tally)?;
            // A repeat gets the same answer as the first time.
            Ok(reply(
                StatusCode::ACCEPTED,
                json!({ "id": tally.id, "received": true }),
            ))
        })
        .await
    }

    async fn export(self: &Arc<Self>, parts: &Parts) -> Result<Response> {
        ensure(parts.uri.path() == "/internal/misses/stats", 404)?;
        ensure(matches!(parts.method, Method::GET | Method::HEAD), 405)?;
        self.blocking(|service| {
            let Role::Export { key } = &service.role else {
                return Err(Refused(404));
            };
            let body =
                json!({ "issued_at": (service.clock)(), "stats": store::stats(&service.store)? })
                    .to_string();
            // The signature covers these exact bytes.
            let signature = key.sign(body.as_bytes());
            let name = HeaderName::from_static("x-misses-signature");
            Ok((
                [
                    (header::CONTENT_TYPE, "application/json".into()),
                    (name, signature),
                ],
                body,
            )
                .into_response())
        })
        .await
    }

    /// Run store calls off the event loop. They finish even if the caller
    /// hangs up.
    async fn blocking<T: Send + 'static>(
        self: &Arc<Self>,
        work: impl FnOnce(&Service) -> Result<T> + Send + 'static,
    ) -> Result<T> {
        let service = self.clone();
        let done = tokio::task::spawn_blocking(move || work(&service)).await;
        done.unwrap_or_else(|_| Err(unavailable("a request stopped early")))
    }

    fn refusal(&self, Refused(status): Refused) -> Response {
        let error = if status >= 500 {
            "unavailable"
        } else {
            "request_declined"
        };
        let code = StatusCode::from_u16(status).unwrap_or(StatusCode::SERVICE_UNAVAILABLE);
        let mut response = reply(code, json!({ "error": error }));
        if status == 429 {
            // Quotas start again at midnight UTC.
            let wait = policy::DAY - (self.clock)() % policy::DAY;
            response
                .headers_mut()
                .insert(header::RETRY_AFTER, wait.into());
        }
        response
    }
}

fn reply(status: StatusCode, body: Value) -> Response {
    (
        status,
        [(header::CONTENT_TYPE, "application/json")],
        format!("{body}\n"),
    )
        .into_response()
}

/// The content type without its parameters, in lower case.
fn media_type(headers: &HeaderMap) -> String {
    let value = headers
        .get(header::CONTENT_TYPE)
        .and_then(|value| value.to_str().ok())
        .unwrap_or_default();
    value
        .split(';')
        .next()
        .unwrap_or_default()
        .trim()
        .to_ascii_lowercase()
}

async fn json_body(parts: &Parts, body: Body) -> Result<Vec<u8>> {
    ensure(media_type(&parts.headers) == "application/json", 415)?;
    to_bytes(body, policy::BODY_LIMIT)
        .await
        .map(Into::into)
        .map_err(|_| Refused(413))
}

/// The address Cloud Run saw. It adds that to the end of whatever the caller
/// claimed, so only the last entry counts. Check this again before putting a
/// load balancer in front.
fn client_address(parts: &Parts) -> String {
    let values = parts.headers.get_all("x-forwarded-for").iter();
    let forwarded = values
        .map(|value| value.to_str().unwrap_or("?"))
        .collect::<Vec<_>>()
        .join(",");
    if forwarded.is_empty() {
        let peer = parts.extensions.get::<ConnectInfo<SocketAddr>>();
        return peer
            .map(|ConnectInfo(address)| address.ip().to_string())
            .unwrap_or_default();
    }
    forwarded
        .rsplit(',')
        .next()
        .unwrap_or_default()
        .trim()
        .to_owned()
}
