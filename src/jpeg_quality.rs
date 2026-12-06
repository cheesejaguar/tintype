//! The estimated JPEG quality of a photo file, for the JPEG-quality rule
//! ([`crate::detector::JpegRule`]).
//!
//! The estimate is the research record's `jpeg_quality.py`
//! (`docs/generators/or26/diag/` in the research repository), reproduced
//! here so that a photo lands in the same bin: the sum of the 64 values of
//! the file's quantization table 0 (luminance), matched to the IJG quality
//! `q` in 1..=100 whose scaled standard luminance table has the closest sum,
//! ties going to the higher `q`. A file that is not a JPEG, or has no table
//! 0, has no quality.
//!
//! "Is a JPEG" and "table 0" are what Pillow 13's header parser makes of
//! the file, since the record's script reads them through Pillow: the
//! markers up to the first start of scan are read as it reads them, and a
//! file it would refuse to open as a JPEG (a bad marker, a truncated
//! segment, a frame that is not 8-bit or not one, three or four components,
//! no frame at all, more than its 178,956,970-pixel limit) has no quality.
//! So does a multi-picture file (MPO), which Pillow opens as `MPO` rather
//! than `JPEG`. Tables of 16-bit precision count as Pillow reads them.
use std::io::{BufReader, Read};
use std::path::Path;

/// The standard JPEG luminance quantization table (ITU T.81, Annex K).
const STD_LUMA: [u32; 64] = [
    16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24,
    35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99,
];

/// Python's float floor division `a // b` for positive finite `a` and `b`
/// (CPython's `float_floor_div`), which the record's script uses.
fn py_floor_div(a: f64, b: f64) -> f64 {
    let m = a % b;
    let div = (a - m) / b;
    if div != 0.0 {
        let f = div.floor();
        if div - f > 0.5 {
            f + 1.0
        } else {
            f
        }
    } else {
        0.0
    }
}

/// The sum of the standard luminance table scaled to IJG quality `q`, as
/// the record's script computes it: scale `5000 / q` (a float) below 50 and
/// `200 - 2q` from 50, each value `(v * scale + 50) // 100` kept within 1
/// and 255.
fn scaled_sum(q: u32) -> u64 {
    let mut total = 0u64;
    for &v in &STD_LUMA {
        let x = if q < 50 {
            py_floor_div(v as f64 * (5000.0 / q as f64) + 50.0, 100.0).clamp(1.0, 255.0) as u64
        } else {
            ((v * (200 - 2 * q) + 50) / 100).clamp(1, 255) as u64
        };
        total += x;
    }
    total
}

/// The IJG quality whose scaled standard table sum is closest to `sum`,
/// the higher quality on a tie.
pub fn quality_of_sum(sum: u64) -> u8 {
    static SUMS: std::sync::LazyLock<[u64; 100]> =
        std::sync::LazyLock::new(|| std::array::from_fn(|i| scaled_sum(i as u32 + 1)));
    // Sums decrease as quality increases. Only the neighbors can be closest.
    let i = SUMS.partition_point(|&s| s > sum);
    if i == 100 || (i > 0 && SUMS[i - 1].abs_diff(sum) < SUMS[i].abs_diff(sum)) {
        i as u8
    } else {
        i as u8 + 1
    }
}

/// The estimated quality of the JPEG file at `path`, reading its header only.
pub fn quality(path: impl AsRef<Path>) -> Option<u8> {
    let file = std::fs::File::open(path).ok()?;
    quality_from(&mut BufReader::with_capacity(16 << 10, file))
}

/// The estimated quality of a JPEG file held in memory.
pub fn quality_of_bytes(bytes: &[u8]) -> Option<u8> {
    quality_from(&mut std::io::Cursor::new(bytes))
}

fn quality_from(r: &mut impl Read) -> Option<u8> {
    header(r).and_then(|h| h.luma_sum).map(quality_of_sum)
}

struct Header {
    /// Sum of quantization table 0's values, as last defined before the scan.
    luma_sum: Option<u64>,
}

/// Read `n` bytes, or fail as Pillow does on a short read.
fn take(r: &mut impl Read, n: usize) -> Option<Vec<u8>> {
    let mut buf = vec![0u8; n];
    r.read_exact(&mut buf).ok()?;
    Some(buf)
}

/// One byte, or `None` at the end of the file.
fn byte(r: &mut impl Read) -> Option<u8> {
    let mut b = [0u8; 1];
    match r.read(&mut b) {
        Ok(1) => Some(b[0]),
        _ => None,
    }
}

fn be16(s: &[u8], at: usize) -> Option<usize> {
    Some(u16::from_be_bytes(s.get(at..at + 2)?.try_into().ok()?) as usize)
}

fn be32(s: &[u8], at: usize) -> Option<usize> {
    Some(u32::from_be_bytes(s.get(at..at + 4)?.try_into().ok()?) as usize)
}

/// A marker segment's payload: a big-endian length that counts itself,
/// then that many bytes less two (none when the length is under three).
fn segment(r: &mut impl Read) -> Option<Vec<u8>> {
    let len = be16(&take(r, 2)?, 0)?;
    take(r, len.saturating_sub(2))
}

/// Pillow's `JpegImageFile._open` and `jpeg_factory` on the file's header,
/// as far as they decide whether it opens as a JPEG and what table 0 holds.
/// `None` where Pillow would not give a JPEG.
fn header(r: &mut impl Read) -> Option<Header> {
    if take(r, 3)? != [0xFF, 0xD8, 0xFF] {
        return None;
    }
    let mut tables: [Option<u64>; 16] = [None; 16];
    let mut size: Option<(usize, usize)> = None;
    let mut icc: Vec<Vec<u8>> = Vec::new();
    let mut mp: Option<Vec<u8>> = None;
    let mut ultra_hdr = false;
    // The byte Pillow holds before reading the next one: 0xFF, or a stray
    // byte it skips.
    let mut held = Some(0xFFu8);
    while let Some(first) = held {
        if first != 0xFF {
            held = byte(r);
            continue;
        }
        let Some(second) = byte(r) else { break };
        let marker = 0xFF00 | second as u16;
        match marker {
            0xFFC0..=0xFFFE => {
                match marker {
                    // Frames (and DHP, which Pillow reads as a frame).
                    0xFFC0..=0xFFC3 | 0xFFC5..=0xFFC7 | 0xFFC9..=0xFFCB | 0xFFCD..=0xFFCF | 0xFFDE => {
                        let s = segment(r)?;
                        let (w, h) = (be16(&s, 3)?, be16(&s, 1)?);
                        if *s.first()? != 8 || !matches!(*s.get(5)?, 1 | 3 | 4) {
                            return None;
                        }
                        if !icc.is_empty() {
                            icc.sort();
                            icc[0].get(13)?;
                            icc.clear();
                        }
                        // Pillow reads the components three bytes at a time.
                        if s.len() > 6 && (s.len() - 6) % 3 != 0 {
                            return None;
                        }
                        size = Some((w, h));
                    }
                    0xFFDB => {
                        let s = segment(r)?;
                        let mut at = 0;
                        while at < s.len() {
                            let v = s[at];
                            let wide = v / 16 != 0;
                            let len = 1 + if wide { 128 } else { 64 };
                            let t = s.get(at + 1..at + len)?;
                            let sum = if wide { t.chunks_exact(2).map(|c| u16::from_be_bytes([c[0], c[1]]) as u64).sum() } else { t.iter().map(|&b| b as u64).sum() };
                            tables[(v & 15) as usize] = Some(sum);
                            at += len;
                        }
                    }
                    0xFFE0..=0xFFEF => {
                        let s = segment(r)?;
                        app(marker, &s, &mut icc, &mut mp, &mut ultra_hdr)?;
                    }
                    // DHT, DAC, SOS, DNL, DRI, EXP and COM are read and skipped.
                    0xFFC4 | 0xFFCC | 0xFFDA | 0xFFDC | 0xFFDD | 0xFFDF | 0xFFFE => {
                        segment(r)?;
                    }
                    // JPG, RSTn, SOI, EOI and JPGn have no segment.
                    _ => {}
                }
                if marker == 0xFFDA {
                    break;
                }
                held = byte(r);
            }
            0xFFFF => held = Some(0xFF),
            0xFF00 => held = byte(r),
            _ => return None,
        }
    }
    let (w, h) = size?;
    if w == 0 || h == 0 || (w.max(1) as u64) * (h.max(1) as u64) > 2 * 89_478_485 {
        return None;
    }
    if !ultra_hdr && mp.as_deref().and_then(mp_images).is_some_and(|n| n > 1) {
        // Pillow opens it as MPO, which the record's script does not count as a JPEG.
        return None;
    }
    Some(Header { luma_sum: tables[0] })
}

/// What Pillow's APP handler does that can stop it opening the file, and
/// what the MPO decision needs.
fn app(marker: u16, s: &[u8], icc: &mut Vec<Vec<u8>>, mp: &mut Option<Vec<u8>>, ultra_hdr: &mut bool) -> Option<()> {
    match marker {
        0xFFE0 if s.starts_with(b"JFIF") => {
            be16(s, 5)?;
        }
        0xFFE1 => {
            if s.windows(16).any(|w| w == b" hdrgm:Version=\"") {
                *ultra_hdr = true;
            }
        }
        0xFFE2 if s.starts_with(b"ICC_PROFILE\0") => icc.push(s.to_vec()),
        0xFFE2 if s.starts_with(b"MPF\0") => *mp = Some(s[4..].to_vec()),
        0xFFED if s.starts_with(b"Photoshop 3.0\0") => {
            // Pillow parses the resource blocks; only an index past the end
            // stops it (the short reads it catches end the loop).
            let mut at = 14;
            while s.get(at..at + 4) == Some(b"8BIM") {
                at += 4;
                let Some(code) = be16(s, at) else { break };
                at += 2;
                let name = *s.get(at)? as usize;
                at += 1 + name;
                at += at & 1;
                let Some(n) = be32(s, at) else { break };
                at += 4;
                // ResolutionInfo is unpacked, and a short one ends the loop.
                if code == 0x03ED && s.get(at..).map_or(0, |d| d.len().min(n)) < 14 {
                    break;
                }
                at += n;
                at += at & 1;
            }
        }
        0xFFEE if s.starts_with(b"Adobe") => {
            be16(s, 5)?;
        }
        _ => {}
    }
    Some(())
}

/// The number of images in an MP Index (CIPA DC-007), when Pillow would read
/// it without finding it malformed; `None` where it would fall back to a
/// plain JPEG.
fn mp_images(data: &[u8]) -> Option<u64> {
    let big = data.starts_with(b"MM\x00\x2a");
    if !big && !data.starts_with(b"II\x2a\x00") {
        return None;
    }
    let u16_at = |at: usize| -> Option<u64> {
        let b: [u8; 2] = data.get(at..at + 2)?.try_into().ok()?;
        Some(if big { u16::from_be_bytes(b) } else { u16::from_le_bytes(b) } as u64)
    };
    let u32_at = |at: usize| -> Option<u64> {
        let b: [u8; 4] = data.get(at..at + 4)?.try_into().ok()?;
        Some(if big { u32::from_be_bytes(b) } else { u32::from_le_bytes(b) } as u64)
    };
    let ifd = u32_at(4)? as usize;
    let entries = u16_at(ifd)? as usize;
    let (mut count, mut list) = (None, None);
    for k in 0..entries {
        let e = ifd + 2 + 12 * k;
        let (tag, typ, n) = (u16_at(e)?, u16_at(e + 2)?, u32_at(e + 4)? as usize);
        match (tag, typ) {
            (0xB001, 4) if n == 1 => count = u32_at(e + 8),
            (0xB001, 3) if n == 1 => count = u16_at(e + 8),
            (0xB002, 7) => {
                list = if n <= 4 { data.get(e + 8..e + 8 + n) } else { data.get(u32_at(e + 8)? as usize..).and_then(|d| d.get(..n)) };
            }
            _ => {}
        }
    }
    // Pillow reads the offset of the next directory, and fails without it.
    u32_at(ifd + 2 + 12 * entries)?;
    let count = count?;
    let list = list?;
    for k in 0..count as usize {
        let b: [u8; 4] = list.get(16 * k..16 * k + 4)?.try_into().ok()?;
        list.get(16 * k..16 * k + 16)?;
        let attr = if big { u32::from_be_bytes(b) } else { u32::from_le_bytes(b) };
        if (attr >> 24) & 7 != 0 {
            return None;
        }
    }
    Some(count)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The sums the record's script computes for qualities 1 to 100.
    const PYTHON_SUMS: [u64; 100] = [
        16320, 16315, 15946, 15277, 14655, 14073, 13623, 13230, 12861, 12560, 12245, 11867, 11467, 11084, 10718, 10371, 10027, 9702, 9371, 9056, 8680, 8345, 8005, 7683, 7376,
        7092, 6829, 6586, 6360, 6148, 5949, 5771, 5584, 5422, 5265, 5122, 4980, 4852, 4729, 4616, 4502, 4396, 4290, 4194, 4097, 4008, 3929, 3845, 3755, 3688, 3621, 3541,
        3467, 3396, 3323, 3247, 3170, 3096, 3021, 2952, 2874, 2804, 2727, 2657, 2583, 2509, 2437, 2362, 2290, 2211, 2136, 2068, 1996, 1915, 1858, 1773, 1692, 1620, 1552,
        1477, 1398, 1326, 1251, 1179, 1109, 1031, 961, 884, 814, 736, 667, 592, 518, 441, 369, 292, 221, 151, 86, 64,
    ];

    #[test]
    fn the_scaled_sums_are_the_scripts() {
        let ours: Vec<u64> = (1..=100).map(scaled_sum).collect();
        assert_eq!(ours, PYTHON_SUMS);
    }

    /// A minimal JPEG header: SOI, one DQT with table 0 (and table 1), a
    /// frame and a start of scan, enough for the parser.
    fn header_bytes(table0: &[u16], wide: bool) -> Vec<u8> {
        let mut b = vec![0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10];
        b.extend_from_slice(b"JFIF\0\x01\x01\x00\x00\x01\x00\x01\x00\x00");
        let mut dqt = Vec::new();
        dqt.push(if wide { 0x10 } else { 0x00 });
        for &v in table0 {
            if wide {
                dqt.extend_from_slice(&v.to_be_bytes());
            } else {
                dqt.push(v as u8);
            }
        }
        dqt.push(0x01);
        dqt.extend_from_slice(&[1u8; 64]);
        b.extend_from_slice(&[0xFF, 0xDB]);
        b.extend_from_slice(&((dqt.len() + 2) as u16).to_be_bytes());
        b.extend_from_slice(&dqt);
        // SOF0: 8-bit, 16 x 16, three components.
        b.extend_from_slice(&[0xFF, 0xC0, 0x00, 0x11, 0x08, 0x00, 0x10, 0x00, 0x10, 0x03, 1, 0x22, 0, 2, 0x11, 1, 3, 0x11, 1]);
        // SOS.
        b.extend_from_slice(&[0xFF, 0xDA, 0x00, 0x0C, 0x03, 1, 0x00, 2, 0x11, 3, 0x11, 0x00, 0x3F, 0x00]);
        b.extend_from_slice(&[0x00, 0xFF, 0xD9]);
        b
    }

    /// Table 0 as an IJG encoder writes it at quality `q`.
    fn ijg(q: u32) -> Vec<u16> {
        let s = if q < 50 { 5000 / q } else { 200 - 2 * q };
        STD_LUMA.iter().map(|&v| ((v * s + 50) / 100).clamp(1, 255) as u16).collect()
    }

    fn encoded(q: u8) -> Vec<u8> {
        let img = image::RgbImage::from_fn(32, 24, |x, y| image::Rgb([(x * 7) as u8, (y * 9) as u8, ((x + y) * 3) as u8]));
        let mut out = Vec::new();
        image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, q).encode_image(&img).unwrap();
        out
    }

    #[test]
    fn a_quality_of_96_or_more_is_read_as_such() {
        for q in [96, 98, 100] {
            assert_eq!(quality_of_bytes(&header_bytes(&ijg(q as u32), false)), Some(q));
        }
        assert_eq!(quality_of_bytes(&encoded(97)), Some(97));
    }

    #[test]
    fn a_quality_of_95_or_less_is_read_as_such() {
        for q in [95, 90, 75, 50, 49, 30, 10, 2] {
            assert_eq!(quality_of_bytes(&header_bytes(&ijg(q as u32), false)), Some(q), "q {q}");
        }
        assert_eq!(quality_of_bytes(&encoded(85)), Some(85));
    }

    #[test]
    fn a_png_or_other_file_has_no_quality() {
        let img = image::RgbImage::from_pixel(8, 8, image::Rgb([1, 2, 3]));
        let mut png = Vec::new();
        img.write_to(&mut std::io::Cursor::new(&mut png), image::ImageFormat::Png).unwrap();
        assert_eq!(quality_of_bytes(&png), None);
        assert_eq!(quality_of_bytes(b""), None);
        assert_eq!(quality_of_bytes(b"\xFF\xD8\xFF"), None, "no frame");
    }

    #[test]
    fn cached_search_matches_the_nearest_sum_for_every_eight_bit_table_sum() {
        let sums: Vec<_> = (1..=100).map(scaled_sum).collect();
        assert!(sums.windows(2).all(|w| w[0] > w[1]));
        for sum in (0..=64 * 255).chain([64 * 255 + 1, 64 * 65535]) {
            let reference = (0..100).rev().min_by_key(|&i| sums[i].abs_diff(sum)).unwrap();
            assert_eq!(quality_of_sum(sum), reference as u8 + 1);
        }
    }

    #[test]
    fn a_sum_halfway_between_two_qualities_goes_to_the_higher() {
        // Quality 99 sums to 86 and 100 to 64: 75 is as far from both.
        assert_eq!(quality_of_sum(75), 100);
        assert_eq!(quality_of_sum(76), 99);
        // 3688 (q 50) and 3621 (q 51) are 67 apart, so no sum ties there; 3755 (q 49) and 3688 are too.
        assert_eq!(quality_of_sum(3654), 51);
        assert_eq!(quality_of_sum(3655), 50);
        let mut t = vec![1u16; 64];
        t[0] = 12;
        assert_eq!(quality_of_bytes(&header_bytes(&t, false)), Some(100), "a table summing to 75");
    }

    #[test]
    fn a_sixteen_bit_table_counts_its_full_values() {
        // The same values as 8-bit, stored in 16 bits: the same quality.
        assert_eq!(quality_of_bytes(&header_bytes(&ijg(80), true)), Some(80));
        // Values above 255, which only 16-bit tables hold, count in full.
        let big = vec![300u16; 64];
        assert_eq!(quality_of_bytes(&header_bytes(&big, true)), Some(1));
    }

    #[test]
    fn files_pillow_would_not_open_as_a_jpeg_have_no_quality() {
        let ok = header_bytes(&ijg(90), false);
        assert_eq!(quality_of_bytes(&ok), Some(90));
        // A 12-bit frame.
        let mut twelve = ok.clone();
        let sof = twelve.windows(2).position(|w| w == [0xFF, 0xC0]).unwrap();
        twelve[sof + 4] = 12;
        assert_eq!(quality_of_bytes(&twelve), None);
        // A truncated header.
        assert_eq!(quality_of_bytes(&ok[..sof + 3]), None);
        // No table 0: table 1 only.
        let mut only1 = ok.clone();
        let dqt = only1.windows(2).position(|w| w == [0xFF, 0xDB]).unwrap();
        only1[dqt + 4] = 0x02;
        assert_eq!(quality_of_bytes(&only1), None);
    }
}
