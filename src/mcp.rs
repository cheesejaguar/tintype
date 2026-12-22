//! `tintype mcp`: a Model Context Protocol server over stdin and stdout.
//!
//! It offers one read-only tool. Each call runs this same binary's
//! `detect --json` on one local file, so a result here always matches the
//! command line's. Nothing is uploaded and no port is opened.
//!
//! Two generations of clients are served. Since the 2026-07-28 revision every
//! request carries its protocol version, and `server/discover` replaces the
//! opening handshake. Older clients start with `initialize`.
use std::collections::HashSet;
use std::io::{BufRead, Read, Seek, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::{mpsc, Arc, Mutex};

use anyhow::{Context, Result};
use serde_json::{json, Value};

const MODERN: &str = "2026-07-28";
/// Newest first. 2025-03-26 is left out because it requires batch requests.
const LEGACY: [&str; 3] = ["2025-11-25", "2025-06-18", "2024-11-05"];
const VERSION_KEY: &str = "io.modelcontextprotocol/protocolVersion";
const TOOL: &str = "check_image_or_video";

const INSTRUCTIONS: &str = "Tintype checks photos and videos for signs of AI generation on this computer. \
A score is evidence from a model, not proof and not a probability. In a registered blind test of 23,843 photos, \
Tintype v0.6.0 detected 93.05% of the AI-generated ones and wrongly flagged 1.22% of the real ones. It does worse \
on screenshots, resized or resaved copies, and it often misses face swaps and small edits. A low score does not \
show that a file is real.";

#[derive(clap::Args)]
pub struct McpArgs {
    /// Photo weights (default: the installed ones, as for `detect`).
    #[arg(long)]
    weights: Option<PathBuf>,
    /// `auto`, `gpu` or `cpu`, as for `detect`.
    #[arg(long, default_value = "auto")]
    device: String,
}

struct Call {
    id: Value,
    modern: bool,
    path: PathBuf,
}

/// The call being scored, and calls cancelled before or while they ran.
#[derive(Default)]
struct Active {
    running: Option<(String, Child)>,
    waiting: HashSet<String>,
    cancelled: HashSet<String>,
}

pub fn run(args: McpArgs) -> Result<()> {
    let active = Arc::new(Mutex::new(Active::default()));
    let (queue, calls) = mpsc::channel::<Call>();
    // One file at a time: every check loads the models.
    let worker = active.clone();
    std::thread::spawn(move || {
        for call in calls {
            let key = call.id.to_string();
            let result = check(&args, &call.path, &key, &worker);
            let mut active = worker.lock().unwrap();
            active.waiting.remove(&key);
            // A cancelled request must get no response.
            if !active.cancelled.remove(&key) {
                send(&reply(&call.id, call.modern, tool_result(result)));
            }
        }
    });

    let mut stdin = std::io::stdin().lock();
    let mut line = Vec::new();
    loop {
        line.clear();
        if stdin.read_until(b'\n', &mut line)? == 0 {
            break;
        }
        if line.iter().all(u8::is_ascii_whitespace) {
            continue;
        }
        let Ok(message) = serde_json::from_slice::<Value>(&line) else {
            send(&error(&Value::Null, -32700, "Parse error", None));
            continue;
        };
        match respond(&message) {
            Action::Send(value) => send(&value),
            Action::Check(call) => {
                active.lock().unwrap().waiting.insert(call.id.to_string());
                queue.send(call).context("the scoring thread stopped")?;
            }
            Action::Cancel(key) => {
                let mut active = active.lock().unwrap();
                if active.waiting.contains(&key) {
                    if let Some((_, child)) = active.running.as_mut().filter(|(id, _)| *id == key) {
                        let _ = child.kill();
                    }
                    active.cancelled.insert(key);
                }
            }
            Action::Ignore => {}
        }
    }
    // A closed stdin is the client's signal to stop.
    if let Some((_, mut child)) = active.lock().unwrap().running.take() {
        let _ = child.kill();
        let _ = child.wait();
    }
    Ok(())
}

enum Action {
    Send(Value),
    Check(Call),
    Cancel(String),
    Ignore,
}

fn respond(message: &Value) -> Action {
    let Some(method) = message["method"].as_str() else {
        // A stray response has no method and needs no answer.
        let stray = message.get("result").is_some() || message.get("error").is_some();
        return if stray { Action::Ignore } else { Action::Send(error(&Value::Null, -32600, "Invalid request", None)) };
    };
    let params = &message["params"];
    let Some(id) = message.get("id").filter(|id| id.is_string() || id.is_number()) else {
        return match method {
            "notifications/cancelled" => Action::Cancel(params["requestId"].to_string()),
            _ => Action::Ignore,
        };
    };
    let version = params["_meta"][VERSION_KEY].as_str();
    if let Some(requested) = version.filter(|v| *v != MODERN) {
        let data = json!({"supported": [MODERN], "requested": requested});
        return Action::Send(error(id, -32022, "Unsupported protocol version", Some(data)));
    }
    let modern = version.is_some();
    let cached = |mut result: Value| {
        if modern {
            result["ttlMs"] = json!(3_600_000);
            result["cacheScope"] = json!("public");
        }
        Action::Send(reply(id, modern, result))
    };
    match method {
        "server/discover" if modern => cached(json!({
            "supportedVersions": [MODERN],
            "capabilities": {"tools": {}},
            "instructions": INSTRUCTIONS,
        })),
        "initialize" if !modern => {
            let requested = params["protocolVersion"].as_str().unwrap_or_default();
            let agreed = LEGACY.iter().find(|v| **v == requested).unwrap_or(&LEGACY[0]);
            Action::Send(reply(id, false, json!({
                "protocolVersion": agreed,
                "capabilities": {"tools": {}},
                "serverInfo": server_info(),
                "instructions": INSTRUCTIONS,
            })))
        }
        "ping" if !modern => Action::Send(reply(id, false, json!({}))),
        "tools/list" => cached(json!({"tools": [tool()]})),
        "tools/call" => {
            if params["name"] != TOOL {
                return Action::Send(error(id, -32602, "Unknown tool", None));
            }
            match params["arguments"]["path"].as_str() {
                Some(path) => Action::Check(Call { id: id.clone(), modern, path: path.into() }),
                None => Action::Send(reply(id, modern, tool_result(Err("Pass the file's absolute path in `path`.".into())))),
            }
        }
        _ => Action::Send(error(id, -32601, "Method not found", None)),
    }
}

fn tool() -> Value {
    json!({
        "name": TOOL,
        "title": "Check a photo or video for signs of AI generation",
        "description": "Checks one local photo or video for signs that it was AI-generated, and returns a verdict \
            and a score from 0 to 1. Scores above 0.5 are flagged. Runs on this computer and uploads nothing. \
            For video, it samples frames from the first 30 seconds. The score is evidence, not proof or a probability. \
            Use the original file when there is one: screenshots and resized copies score less reliably. \
            It does not reliably detect face swaps or small edits.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Absolute path of the photo or video on this computer."
                }
            },
            "required": ["path"],
            "additionalProperties": false
        },
        "annotations": {"readOnlyHint": true, "openWorldHint": false}
    })
}

/// Score one file with `detect`. An `Err` is a message for the model to read.
fn check(args: &McpArgs, path: &Path, key: &str, active: &Mutex<Active>) -> Result<Value, String> {
    // A relative path would depend on where the client started this process.
    if !path.is_absolute() {
        return Err("Pass an absolute path. This path is relative.".into());
    }
    if !path.is_file() {
        return Err(format!("There is no file at {}.", path.display()));
    }
    let failed = |e: std::io::Error| format!("Tintype could not start: {e}");
    let mut log = tempfile::tempfile().map_err(failed)?;
    let mut command = Command::new(std::env::current_exe().map_err(failed)?);
    command.args(["detect", "--json", "--device", &args.device]);
    if let Some(weights) = &args.weights {
        command.arg("--weights").arg(weights);
    }
    command.arg("--").arg(path);
    // The child must not read the client's messages from this process's stdin.
    command.stdin(Stdio::null()).stdout(Stdio::piped()).stderr(log.try_clone().map_err(failed)?);
    let mut out = {
        let mut active = active.lock().unwrap();
        if active.cancelled.contains(key) {
            return Err("Cancelled.".into());
        }
        let mut child = command.spawn().map_err(failed)?;
        let out = child.stdout.take().expect("stdout is piped");
        active.running = Some((key.to_string(), child));
        out
    };
    let mut text = String::new();
    let read = out.read_to_string(&mut text);
    if let Some((_, mut child)) = active.lock().unwrap().running.take() {
        let _ = child.wait();
    }
    read.map_err(failed)?;
    match text.lines().next().and_then(|line| serde_json::from_str::<Value>(line).ok()) {
        Some(row) => match row["error"].as_str() {
            Some(message) => Err(format!("Tintype could not check this file: {message}")),
            None => Ok(row),
        },
        None => {
            let mut message = String::new();
            let _ = log.rewind().and_then(|_| log.read_to_string(&mut message));
            Err(format!("Tintype could not check this file. {}", message.trim()))
        }
    }
}

fn tool_result(checked: Result<Value, String>) -> Value {
    match checked {
        Ok(row) => json!({
            "content": [{"type": "text", "text": row.to_string()}],
            "structuredContent": row,
            "isError": false
        }),
        Err(message) => json!({"content": [{"type": "text", "text": message}], "isError": true}),
    }
}

fn server_info() -> Value {
    json!({"name": "tintype", "title": "Tintype", "version": env!("CARGO_PKG_VERSION"), "websiteUrl": "https://tintype.ai/"})
}

fn reply(id: &Value, modern: bool, mut result: Value) -> Value {
    if modern {
        result["resultType"] = json!("complete");
        result["_meta"] = json!({"io.modelcontextprotocol/serverInfo": server_info()});
    }
    json!({"jsonrpc": "2.0", "id": id, "result": result})
}

fn error(id: &Value, code: i32, message: &str, data: Option<Value>) -> Value {
    let mut error = json!({"code": code, "message": message});
    if let Some(data) = data {
        error["data"] = data;
    }
    json!({"jsonrpc": "2.0", "id": id, "error": error})
}

/// One message per line. A client that has gone away is noticed on stdin.
fn send(message: &Value) {
    let mut out = std::io::stdout().lock();
    let _ = out.write_all(format!("{message}\n").as_bytes()).and_then(|_| out.flush());
}
