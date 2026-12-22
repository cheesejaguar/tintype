//! Minimal entrypoint for the photo image. No installer, training or dataset subcommands.
use anyhow::{ensure, Result};
use clap::{Parser, Subcommand};
use std::io::{BufRead, BufReader, Write};
use std::net::TcpStream;
use std::time::Duration;

#[derive(Parser)]
#[command(name = "tintype-photo", version)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand)]
enum Command {
    /// Run the photo service with both models loaded before accepting traffic.
    Serve(tintype::server::ServeArgs),
    /// Check the local worker without credentials or an external utility.
    Healthcheck,
}

fn main() -> Result<()> {
    match Cli::parse().command {
        Command::Serve(args) => tintype::server::run_photo_service(args),
        Command::Healthcheck => {
            let timeout = Duration::from_secs(2);
            let mut stream = TcpStream::connect_timeout(&"127.0.0.1:8080".parse()?, timeout)?;
            stream.set_read_timeout(Some(timeout))?;
            stream.set_write_timeout(Some(timeout))?;
            stream.write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")?;
            let mut status = String::new();
            BufReader::new(stream).read_line(&mut status)?;
            ensure!(status.starts_with("HTTP/1.1 200 "), "worker unavailable");
            Ok(())
        }
    }
}
