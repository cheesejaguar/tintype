use std::net::{Ipv4Addr, SocketAddr};
use std::process::ExitCode;
use std::time::{SystemTime, UNIX_EPOCH};

use tintype_misses::firestore::Firestore;
use tintype_misses::{app, Role, Service};
use tokio::signal::unix::{signal, SignalKind};

fn main() -> ExitCode {
    // A panic's own message could quote a request. Log only where it happened.
    std::panic::set_hook(Box::new(|panic| {
        let place = panic
            .location()
            .map(|at| format!("{}:{}", at.file(), at.line()))
            .unwrap_or_default();
        eprintln!("Misses service unavailable: panic at {place}");
    }));
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(reason) => {
            eprintln!("tintype-misses stopped: {reason}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), String> {
    let get = |name: &str| std::env::var(name).ok();
    let role = Role::configure(get)?;
    let project = get("GOOGLE_CLOUD_PROJECT").ok_or("GOOGLE_CLOUD_PROJECT is not set")?;
    let port = get("PORT")
        .map_or(Ok(8080), |port| port.parse())
        .map_err(|_| "PORT is not a port number")?;
    let clock = || {
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.as_secs())
    };
    let service = app(Service {
        role,
        store: Firestore::new(&project),
        clock: Box::new(clock),
    });
    let serve = async {
        let mut stop = signal(SignalKind::terminate())?;
        let listener = tokio::net::TcpListener::bind((Ipv4Addr::UNSPECIFIED, port)).await?;
        // Cloud Run sends SIGTERM before it stops a container. Finish the
        // reports already here.
        axum::serve(
            listener,
            service.into_make_service_with_connect_info::<SocketAddr>(),
        )
        .with_graceful_shutdown(async move {
            stop.recv().await;
        })
        .await
    };
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build();
    runtime
        .and_then(|runtime| runtime.block_on(serve))
        .map_err(|error| error.to_string())
}
