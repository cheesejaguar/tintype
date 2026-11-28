//! The estimated JPEG quality of files, as `tintype::jpeg_quality` reads it:
//! the same output as the research record's `jpeg_quality.py tsv`, for
//! checking one against the other.
//!
//! Usage: jpeg_quality MANIFEST OUT
//!   MANIFEST: one file per line, its path in the first tab-separated field.
//!   OUT: `path<TAB>quality`, or `-` where there is none, per manifest line.
use std::io::{BufRead, Write};

fn main() -> anyhow::Result<()> {
    let a: Vec<String> = std::env::args().collect();
    anyhow::ensure!(a.len() == 3, "usage: jpeg_quality MANIFEST OUT");
    let paths: Vec<String> = std::io::BufReader::new(std::fs::File::open(&a[1])?)
        .lines()
        .collect::<Result<Vec<_>, _>>()?
        .into_iter()
        .filter(|l| !l.trim().is_empty())
        .map(|l| l.split('\t').next().unwrap_or("").to_string())
        .collect();
    use rayon::prelude::*;
    let q: Vec<Option<u8>> = paths.par_iter().map(tintype::jpeg_quality::quality).collect();
    let mut out = std::io::BufWriter::new(std::fs::File::create(&a[2])?);
    for (p, q) in paths.iter().zip(q) {
        match q {
            Some(q) => writeln!(out, "{p}\t{q}")?,
            None => writeln!(out, "{p}\t-")?,
        }
    }
    Ok(())
}
