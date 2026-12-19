//! `tintype live-replay` on the one-second fixture clips, on the CPU engine:
//! what it writes, that no look uses a later frame, and how gaps, resets and
//! the change of source show up.
mod common;

use std::collections::HashMap;
use std::io::Read;
use std::process::Command;

fn read_looks(dir: &std::path::Path) -> (Vec<String>, Vec<Vec<String>>) {
    let mut text = String::new();
    flate2::read::GzDecoder::new(std::fs::File::open(dir.join("looks.tsv.gz")).unwrap()).read_to_string(&mut text).unwrap();
    let mut lines = text.lines();
    let head: Vec<String> = lines.next().unwrap().split('\t').map(String::from).collect();
    (head, lines.map(|l| l.split('\t').map(String::from).collect()).collect())
}

#[test]
fn a_replay_writes_every_look_and_never_uses_a_later_frame() {
    let dir = common::scratch("live-replay");
    let fixtures = common::repo().join("tests/fixtures");
    let (a, b) = (fixtures.join("video.mp4"), fixtures.join("hevc.mp4"));
    std::fs::write(dir.join("manifest.tsv"), format!("{}\t0\treal\tfixture\tg1\t-\tfixtures\n{}\t1\tgen\tfixture\tg2\t-\tfixtures\n", a.display(), b.display())).unwrap();
    std::fs::write(dir.join("partners.tsv"), format!("{}\t{}\n", a.display(), b.display())).unwrap();
    let out = dir.join("out");
    let o = Command::new(env!("CARGO_BIN_EXE_tintype"))
        .args(["live-replay", "--device", "cpu", "--views", "0", "--windows", "2", "--threads", "2", "--session", "0", "--session", "0;switch@0.5"])
        .arg("--weights")
        .arg(common::repo().join("models/tintype-video.safetensors"))
        .arg("--manifest")
        .arg(dir.join("manifest.tsv"))
        .arg("--partners")
        .arg(dir.join("partners.tsv"))
        .arg("--out")
        .arg(&out)
        .output()
        .unwrap();
    assert!(o.status.success(), "stderr: {}", String::from_utf8_lossy(&o.stderr));
    let (head, rows) = read_looks(&out);
    let col: HashMap<&str, usize> = head.iter().enumerate().map(|(i, h)| (h.as_str(), i)).collect();
    let get = |r: &Vec<String>, c: &str| r[col[c]].clone();
    // Two clips: a plain check each, and with the switch a cut check, a check on the partner and a carry check each.
    assert_eq!(rows.len(), 16 * (2 + 2 * 3));
    for r in &rows {
        let gap = get(r, "gap");
        if gap.is_empty() {
            let (pos, frame_t): (f64, f64) = (get(r, "pos").parse().unwrap(), get(r, "frame_t").parse().unwrap());
            assert!(frame_t <= pos + 1e-9, "a frame from after the look: {r:?}");
            assert!(pos - frame_t < 0.1, "the latest frame, not an older one: {r:?}");
            assert!(!get(r, "logit").is_empty() && !get(r, "prefix").is_empty() && !get(r, "trail2").is_empty());
        } else {
            assert!(["ended", "reset"].contains(&gap.as_str()), "{r:?}");
            assert!(get(r, "logit").is_empty() && get(r, "prefix").is_empty());
        }
    }
    // One-second clips: looks at 0.25 and 0.75 s are made, later ones find the clip ended.
    let plain: Vec<&Vec<String>> = rows.iter().filter(|r| get(r, "session") == "0" && get(r, "clip") == "0").collect();
    assert_eq!(plain.iter().map(|r| get(r, "gap")).filter(|g| g.is_empty()).count(), 2);
    assert_eq!(plain.iter().map(|r| get(r, "gap")).filter(|g| g == "ended").count(), 14);
    // The switch at 0.5 s: the first check keeps one look and is reset; the new check is on the partner.
    let cut: Vec<&Vec<String>> = rows.iter().filter(|r| get(r, "session") == "1" && get(r, "clip") == "0" && get(r, "kind") == "start").collect();
    assert_eq!(cut.iter().filter(|r| get(r, "gap").is_empty()).count(), 1);
    assert!(rows.iter().filter(|r| get(r, "session") == "1" && get(r, "clip") == "0" && get(r, "kind") == "switch").all(|r| get(r, "source") == "1"));
    // The carry check: the first clip's look at 0.25 s, then the partner from its start.
    let carry: Vec<&Vec<String>> = rows.iter().filter(|r| get(r, "session") == "1" && get(r, "clip") == "0" && get(r, "kind") == "carry").collect();
    assert_eq!((get(carry[0], "source"), get(carry[1], "source"), get(carry[1], "pos")), ("0".into(), "1".into(), "0.250".into()));
    // Looks of the same frame share one inference: the partner's look at 0.25 s has the same logit in all its checks.
    let partner_at = |r: &&Vec<String>| get(r, "source") == "1" && get(r, "pos") == "0.250";
    let logits: Vec<String> = rows.iter().filter(partner_at).map(|r| get(r, "logit")).collect();
    assert!(logits.len() >= 3 && logits.windows(2).all(|w| w[0] == w[1]), "{logits:?}");
    // The clips file and the run's description.
    let clips = std::fs::read_to_string(out.join("clips.tsv")).unwrap();
    assert_eq!(clips.lines().count(), 3);
    let meta: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(out.join("meta.json")).unwrap()).unwrap();
    assert_eq!(meta["sessions"], serde_json::json!(["0", "0;switch@0.5"]));
    assert_eq!(meta["views"], serde_json::json!([0]));
    let _ = std::fs::remove_dir_all(&dir);
}
