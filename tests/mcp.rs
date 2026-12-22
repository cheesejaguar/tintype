//! `tintype mcp`, driven over stdin and stdout the way an MCP client does it.
mod common;

use std::io::{BufRead, BufReader, Write};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};

use serde_json::{json, Value};

struct Server {
    child: Child,
    stdin: Option<ChildStdin>,
    stdout: BufReader<ChildStdout>,
}

impl Server {
    fn start() -> Self {
        let mut child = Command::new(env!("CARGO_BIN_EXE_tintype"))
            .args(["mcp", "--device", "cpu", "--weights"])
            .arg(common::photo_weights())
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        Self { stdin: child.stdin.take(), stdout: BufReader::new(child.stdout.take().unwrap()), child }
    }

    fn send(&mut self, line: &str) {
        writeln!(self.stdin.as_mut().unwrap(), "{line}").unwrap();
    }

    fn receive(&mut self) -> Value {
        let mut line = String::new();
        self.stdout.read_line(&mut line).unwrap();
        serde_json::from_str(&line).unwrap_or_else(|e| panic!("not one JSON message per line ({e}): {line}"))
    }

    fn ask(&mut self, message: Value) -> Value {
        self.send(&message.to_string());
        self.receive()
    }

    /// Close stdin, the client's signal to stop, and return what was left to read.
    fn finish(mut self) -> String {
        drop(self.stdin.take());
        let mut rest = String::new();
        while self.stdout.read_line(&mut rest).unwrap() > 0 {}
        assert!(self.child.wait().unwrap().success());
        rest
    }
}

fn modern(id: u32, method: &str, mut params: Value) -> Value {
    params["_meta"] = json!({
        "io.modelcontextprotocol/protocolVersion": "2026-07-28",
        "io.modelcontextprotocol/clientCapabilities": {}
    });
    json!({"jsonrpc": "2.0", "id": id, "method": method, "params": params})
}

fn call(path: &std::path::Path) -> Value {
    json!({"name": "check_image_or_video", "arguments": {"path": path}})
}

#[test]
fn a_current_client_discovers_the_tool_and_checks_a_photo() {
    let dir = common::scratch("mcp-modern");
    let png = dir.join("fixture.png");
    common::write_fixture(&png);
    let mut server = Server::start();

    let found = server.ask(modern(1, "server/discover", json!({})));
    assert_eq!(found["result"]["supportedVersions"], json!(["2026-07-28"]), "{found}");
    let list = server.ask(modern(2, "tools/list", json!({})));
    assert_eq!(list["result"]["tools"][0]["annotations"]["readOnlyHint"], true, "{list}");
    for answer in [&found, &list] {
        assert_eq!(answer["result"]["resultType"], "complete", "{answer}");
        assert!(answer["result"]["ttlMs"].is_u64() && answer["result"]["cacheScope"].is_string(), "{answer}");
    }

    let checked = server.ask(modern(3, "tools/call", call(&png)));
    assert_eq!(checked["id"], 3);
    assert_eq!(checked["result"]["isError"], false, "{checked}");
    let row = &checked["result"]["structuredContent"];
    let score = row["score"].as_f64().unwrap_or_else(|| panic!("no score in {checked}"));
    assert_eq!(row["verdict"], if score > 0.5 { "ai-generated" } else { "likely-real" }, "{checked}");
    let text: Value = serde_json::from_str(checked["result"]["content"][0]["text"].as_str().unwrap()).unwrap();
    assert_eq!(&text, row);

    let mut old = modern(4, "tools/list", json!({}));
    old["params"]["_meta"]["io.modelcontextprotocol/protocolVersion"] = json!("2099-01-01");
    let refused = server.ask(old);
    assert_eq!(refused["error"]["code"], -32022, "{refused}");
    assert_eq!(refused["error"]["data"]["supported"], json!(["2026-07-28"]));

    assert_eq!(server.finish(), "");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn an_older_client_uses_the_handshake() {
    let mut server = Server::start();
    // A client that speaks both probes first, and any other error sends it to `initialize`.
    let probe = server.ask(json!({"jsonrpc": "2.0", "id": 0, "method": "server/discover"}));
    assert_eq!(probe["error"]["code"], -32601, "{probe}");
    for (asked, agreed) in [("2025-06-18", "2025-06-18"), ("2025-03-26", "2025-11-25")] {
        let hello = server.ask(json!({"jsonrpc": "2.0", "id": "a", "method": "initialize", "params": {
            "protocolVersion": asked, "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}}));
        assert_eq!(hello["result"]["protocolVersion"], agreed, "{hello}");
        assert_eq!(hello["result"]["serverInfo"]["name"], "tintype");
    }
    // A notification gets no answer, so the next message read is the ping's.
    server.send(r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#);
    let pong = server.ask(json!({"jsonrpc": "2.0", "id": 7, "method": "ping"}));
    assert_eq!(pong, json!({"jsonrpc": "2.0", "id": 7, "result": {}}));
    let list = server.ask(json!({"jsonrpc": "2.0", "id": 8, "method": "tools/list"}));
    assert_eq!(list["result"]["tools"][0]["name"], "check_image_or_video");
    assert!(list["result"].get("resultType").is_none(), "{list}");
    assert_eq!(server.finish(), "");
}

#[test]
fn mistakes_are_explained_and_the_server_keeps_going() {
    let dir = common::scratch("mcp-errors");
    let text = dir.join("not a photo.png");
    std::fs::write(&text, "hello").unwrap();
    let mut server = Server::start();
    server.send("{nonsense");
    assert_eq!(server.receive()["error"]["code"], -32700);
    assert_eq!(server.ask(modern(1, "resources/list", json!({})))["error"]["code"], -32601);
    assert_eq!(server.ask(modern(2, "tools/call", json!({"name": "rm", "arguments": {}})))["error"]["code"], -32602);
    for (id, params) in [
        (3, json!({"name": "check_image_or_video"})),
        (4, call(std::path::Path::new("photo.jpg"))),
        (5, call(&dir)),
        (6, call(&dir.join("missing.jpg"))),
        (7, call(&text)),
    ] {
        let answer = server.ask(modern(id, "tools/call", params));
        assert_eq!((answer["id"].as_u64(), &answer["result"]["isError"]), (Some(id as u64), &json!(true)), "{answer}");
        assert!(!answer["result"]["content"][0]["text"].as_str().unwrap().is_empty(), "{answer}");
    }
    assert_eq!(server.finish(), "");
    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn a_cancelled_check_gets_no_answer() {
    let dir = common::scratch("mcp-cancel");
    let png = dir.join("fixture.png");
    common::write_fixture(&png);
    let mut server = Server::start();
    for id in [1, 2, 3] {
        server.send(&modern(id, "tools/call", call(&png)).to_string());
    }
    for id in [1, 2] {
        server.send(&json!({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": id}}).to_string());
    }
    // An answer already sent before the cancellation arrived is allowed. A second one is not.
    let mut answered = vec![];
    while answered.last() != Some(&3) {
        answered.push(server.receive()["id"].as_u64().unwrap());
    }
    assert!(!answered.contains(&2), "{answered:?}");
    assert_eq!(server.finish(), "");
    let _ = std::fs::remove_dir_all(&dir);
}
