//! HEIC and HEIF still photos, the format iPhones save by default.
//!
//! On macOS the system's own decoder (ImageIO) reads them. Tintype bundles no
//! HEVC decoder for photos, so elsewhere they are refused with a message that
//! says what to do ([`NO_DECODER`]).
//!
//! The picture scored is the file's primary image at full resolution, with
//! the file's rotation and mirroring applied, converted to 8-bit sRGB (iPhone
//! photos are Display P3). Transparency is dropped and the colour under it
//! kept, as for PNG. Live Photo clips, depth maps, HDR gain maps and
//! thumbnails in the file are not read.
use crate::image_io::Rgb;
use anyhow::{ensure, Result};
use std::path::Path;

/// Whether this build can decode HEIC and HEIF photos.
pub const SUPPORTED: bool = cfg!(target_os = "macos");

/// Why a HEIC or HEIF photo is refused where there is no decoder for it.
pub const NO_DECODER: &str = "HEIC and HEIF photos can only be read on macOS. Convert them to JPEG or PNG first";

/// Whether a path has a HEIC or HEIF photo's extension.
pub fn has_extension(path: &Path) -> bool {
    path.extension().is_some_and(|e| e.eq_ignore_ascii_case("heic") || e.eq_ignore_ascii_case("heif"))
}

/// Whether the bytes are a HEIF file whose pictures are, or may be,
/// HEVC-coded: the brands of its file type box say so. AVIF, the same
/// container around AV1, is not one of them.
pub fn is_heif(bytes: &[u8]) -> bool {
    let Some((length, rest)) = bytes.split_at_checked(4) else { return false };
    let Some(rest) = rest.strip_prefix(b"ftyp") else { return false };
    // The major brand, its version, then the compatible brands.
    let length = u32::from_be_bytes(length.try_into().expect("four bytes")) as usize;
    let brands = &rest[..rest.len().min(length.saturating_sub(8)).min(256)];
    let mut brands = brands.chunks_exact(4).enumerate().filter(|&(i, _)| i != 1).map(|(_, b)| b);
    let Some(major) = brands.next() else { return false };
    const HEVC: [&[u8]; 8] = [b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"hevm", b"hevs"];
    match major {
        b"mif1" | b"msf1" => {
            let (mut hevc, mut av1) = (false, false);
            for brand in brands {
                hevc |= HEVC.contains(&brand);
                av1 |= matches!(brand, b"avif" | b"avis");
            }
            hevc || !av1
        }
        major => HEVC.contains(&major),
    }
}

/// Refuse a file whose index or picture data runs past its end. ImageIO
/// draws what is there of such a file and leaves the rest blank, without an
/// error, and a half-blank picture should not get a score.
#[cfg_attr(not(target_os = "macos"), allow(dead_code))]
fn ensure_whole(bytes: &[u8]) -> Result<()> {
    let mut at = 0usize;
    while let Some(header) = bytes.get(at..at + 8) {
        let left = (bytes.len() - at) as u64;
        let length = match u32::from_be_bytes(header[..4].try_into().expect("four bytes")) {
            // The last box, up to the end of the file.
            0 => left,
            1 => bytes.get(at + 8..at + 16).map_or(u64::MAX, |b| u64::from_be_bytes(b.try_into().expect("eight bytes"))),
            n => n.into(),
        };
        if length > left {
            // Stray bytes after the last box are harmless.
            ensure!(!matches!(&header[4..], b"ftyp" | b"meta" | b"mdat" | b"idat" | b"moov"), "the file is cut short");
            break;
        }
        if length < 8 {
            break;
        }
        at += length as usize;
    }
    Ok(())
}

/// Decode a file [`is_heif`] recognises. `fits` is given the picture's size
/// before anything is decoded and refuses it when it is too large.
#[cfg(not(target_os = "macos"))]
pub fn decode(_bytes: &[u8], _fits: impl FnOnce(u32, u32) -> Result<()>) -> Result<Rgb> {
    anyhow::bail!(NO_DECODER)
}

/// Decode a file [`is_heif`] recognises. `fits` is given the picture's size
/// before anything is decoded and refuses it when it is too large.
#[cfg(target_os = "macos")]
pub fn decode(bytes: &[u8], fits: impl FnOnce(u32, u32) -> Result<()>) -> Result<Rgb> {
    ensure_whole(bytes)?;
    // On worker threads nothing else would drain what ImageIO autoreleases.
    let (canvas, w, h, orientation) = objc2::rc::autoreleasepool(|_| apple::draw(bytes, fits))?;
    // Every pixel of a decoded picture was drawn opaque; a decode that failed
    // leaves the canvas as it was.
    ensure!(canvas.chunks_exact(4).all(|px| px[3] == 255), "the picture could not be decoded");
    Ok(upright(&canvas, w, h, orientation))
}

/// The picture in `canvas` (`w` by `h`, four bytes a pixel, the fourth
/// ignored) turned the way its EXIF orientation says: 1 is upright, 2 to 4
/// are mirrored or upside down, and 5 to 8 lie on their side.
#[cfg_attr(not(target_os = "macos"), allow(dead_code))]
fn upright(canvas: &[u8], w: u32, h: u32, orientation: i64) -> Rgb {
    let (sw, sh) = (w as isize, h as isize);
    // The stored pixel that becomes the top-left one, and the steps from it
    // to the next pixel along a row and down a column.
    let (first, right, down) = match orientation {
        2 => (sw - 1, -1, sw),
        3 => (sw * sh - 1, -1, -sw),
        4 => (sw * (sh - 1), 1, -sw),
        5 => (0, sw, 1),
        6 => (sw * (sh - 1), -sw, 1),
        7 => (sw * sh - 1, -sw, -1),
        8 => (sw - 1, sw, -1),
        _ => (0, 1, sw),
    };
    let (w, h) = if (5..=8).contains(&orientation) { (h, w) } else { (w, h) };
    let mut data = Vec::with_capacity(w as usize * h as usize * 3);
    for y in 0..h as isize {
        for x in 0..w as isize {
            let at = (first + y * down + x * right) as usize * 4;
            data.extend_from_slice(&canvas[at..at + 3]);
        }
    }
    Rgb { w, h, data }
}

#[cfg(target_os = "macos")]
mod apple {
    use anyhow::{anyhow, ensure, Result};
    use objc2_core_foundation::{CFBoolean, CFData, CFDictionary, CFNumber, CFRetained, CFString, CFType, CGPoint, CGRect, CGSize};
    use objc2_core_graphics::{
        kCGColorSpaceSRGB, CGBitmapContextCreate, CGBitmapInfo, CGBlendMode, CGColorSpace, CGContext, CGImage, CGImageAlphaInfo, CGInterpolationQuality,
    };
    use objc2_image_io::{kCGImagePropertyOrientation, kCGImagePropertyPixelHeight, kCGImagePropertyPixelWidth, kCGImageSourceShouldCache, CGImageSource};

    /// The primary image as 8-bit sRGB, four bytes a pixel, with its width,
    /// height and EXIF orientation, which is not applied yet.
    pub fn draw(bytes: &[u8], fits: impl FnOnce(u32, u32) -> Result<()>) -> Result<(Vec<u8>, u32, u32, i64)> {
        let unreadable = || anyhow!("not a readable HEIC photo");
        let data = CFData::from_bytes(bytes);
        // SAFETY: the bytes are a CFData of their own, and no options are given.
        let source = unsafe { CGImageSource::with_data(&data, None) }.ok_or_else(unreadable)?;
        // ImageIO goes by a file's contents and reads many formats; only
        // HEIF (`public.heic`, `public.heif` and their sequences) is meant here.
        // SAFETY: a plain getter.
        let kind = unsafe { source.r#type() }.ok_or_else(unreadable)?.to_string();
        ensure!(kind.starts_with("public.hei"), "not a HEIC photo, but {kind}");
        // SAFETY: plain getters, for an index the source itself names.
        let index = unsafe { source.primary_image_index() };
        let properties = unsafe { source.properties_at_index(index, None) }.ok_or_else(unreadable)?;
        // SAFETY: an image's properties are keyed by strings.
        let properties = unsafe { properties.cast_unchecked::<CFString, CFType>() };
        let number = |key: &CFString| properties.get(key).and_then(|v| v.downcast_ref::<CFNumber>().and_then(CFNumber::as_i64));
        // SAFETY: constants of the framework.
        let (width, height, orientation) = unsafe { (kCGImagePropertyPixelWidth, kCGImagePropertyPixelHeight, kCGImagePropertyOrientation) };
        let side = |key| number(key).and_then(|v| u32::try_from(v).ok()).filter(|&v| v > 0).ok_or_else(unreadable);
        let (w, h) = (side(width)?, side(height)?);
        fits(w, h)?;
        let orientation = number(orientation).unwrap_or(1);

        // SAFETY: a constant of the framework; the option takes a boolean.
        let options = CFDictionary::from_slices(&[unsafe { kCGImageSourceShouldCache }], &[CFBoolean::new(false)]);
        let image = unsafe { source.image_at_index(index, Some(options.as_opaque())) }.ok_or_else(unreadable)?;
        ensure!((CGImage::width(Some(&image)), CGImage::height(Some(&image))) == (w as usize, h as usize), "the picture is not the size its file says");
        let image = opaque(image).ok_or_else(unreadable)?;

        // SAFETY: a constant of the framework.
        let srgb = CGColorSpace::with_name(Some(unsafe { kCGColorSpaceSRGB })).ok_or_else(|| anyhow!("no sRGB colour space"))?;
        let mut canvas = vec![0u8; w as usize * h as usize * 4];
        // SAFETY: the buffer holds `h` rows of `w` four-byte pixels and
        // outlives the context, which is dropped before it is read.
        let context = unsafe {
            CGBitmapContextCreate(canvas.as_mut_ptr().cast(), w as usize, h as usize, 8, w as usize * 4, Some(&srgb), CGImageAlphaInfo::PremultipliedLast.0)
        }
        .ok_or_else(|| anyhow!("no room to draw a picture of {w} by {h} pixels"))?;
        CGContext::set_blend_mode(Some(&context), CGBlendMode::Copy);
        CGContext::set_interpolation_quality(Some(&context), CGInterpolationQuality::None);
        let whole = CGRect { origin: CGPoint { x: 0.0, y: 0.0 }, size: CGSize { width: w.into(), height: h.into() } };
        CGContext::draw_image(Some(&context), whole, Some(&image));
        CGContext::flush(Some(&context));
        drop(context);
        Ok((canvas, w, h, orientation))
    }

    /// The image with its transparency ignored: the same samples, the alpha
    /// among them marked as padding. ImageIO gives HEIF colour that has not
    /// been multiplied by alpha, so this is the colour the file stores. An
    /// image without alpha is returned as it is.
    fn opaque(image: CFRetained<CGImage>) -> Option<CFRetained<CGImage>> {
        let padding = match CGImage::alpha_info(Some(&image)) {
            CGImageAlphaInfo::Last | CGImageAlphaInfo::PremultipliedLast => CGImageAlphaInfo::NoneSkipLast,
            CGImageAlphaInfo::First | CGImageAlphaInfo::PremultipliedFirst => CGImageAlphaInfo::NoneSkipFirst,
            _ => return Some(image),
        };
        let info = CGImage::bitmap_info(Some(&image)).0 & !CGBitmapInfo::AlphaInfoMask.0 | padding.0;
        // SAFETY: the layout is the image's own but for what its fourth
        // sample means, and the provider is the one that layout describes.
        unsafe {
            CGImage::new(
                CGImage::width(Some(&image)),
                CGImage::height(Some(&image)),
                CGImage::bits_per_component(Some(&image)),
                CGImage::bits_per_pixel(Some(&image)),
                CGImage::bytes_per_row(Some(&image)),
                CGImage::color_space(Some(&image)).as_deref(),
                CGBitmapInfo(info),
                CGImage::data_provider(Some(&image)).as_deref(),
                CGImage::decode(Some(&image)),
                CGImage::should_interpolate(Some(&image)),
                CGImage::rendering_intent(Some(&image)),
            )
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const UPRIGHT: &[u8] = include_bytes!("../tests/fixtures/heic/upright.heic");
    const ROTATED: &[u8] = include_bytes!("../tests/fixtures/heic/rotated.heic");
    const MIRRORED: &[u8] = include_bytes!("../tests/fixtures/heic/mirrored.heic");
    const DISPLAY_P3: &[u8] = include_bytes!("../tests/fixtures/heic/display-p3.heic");
    const TRANSPARENT: &[u8] = include_bytes!("../tests/fixtures/heic/transparent.heic");

    /// A file type box with these brands, the first one the major brand.
    fn ftyp(brands: &[&[u8; 4]]) -> Vec<u8> {
        let mut bytes = (12 + 4 * brands.len() as u32).to_be_bytes().to_vec();
        bytes.extend_from_slice(b"ftyp");
        bytes.extend_from_slice(brands[0]);
        bytes.extend_from_slice(&[0; 4]);
        brands[1..].iter().for_each(|b| bytes.extend_from_slice(*b));
        bytes.extend_from_slice(b"\0\0\0\x08free");
        bytes
    }

    #[test]
    fn heif_files_are_known_by_their_brands() {
        for fixture in [UPRIGHT, ROTATED, MIRRORED, DISPLAY_P3, TRANSPARENT] {
            assert!(is_heif(fixture));
        }
        // iPhones, 10-bit, Samsung and others, image sequences.
        for brands in [&[b"heic", b"mif1", b"MiHB"][..], &[b"heix", b"mif1"], &[b"mif1", b"heic"], &[b"mif1", b"miaf"], &[b"msf1", b"hevc"]] {
            assert!(is_heif(&ftyp(brands)), "{brands:?}");
        }
        for brands in [&[b"avif", b"mif1", b"miaf"][..], &[b"mif1", b"avif"], &[b"isom", b"iso2", b"mp41"], &[b"qt  "], &[b"crx "]] {
            assert!(!is_heif(&ftyp(brands)), "{brands:?}");
        }
        for other in [&b""[..], b"\0\0\0\x18ftyp", b"\0\0\0\x18ftyphei", b"\xFF\xD8\xFF\xE0\0\x10JFIF\0\x01\x01", b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR", include_bytes!("../tests/fixtures/video.mp4")] {
            assert!(!is_heif(other));
        }
        for (name, yes) in [("IMG_0001.HEIC", true), ("a.heif", true), ("a.heic.jpg", false), ("heic", false), ("a.avif", false)] {
            assert_eq!(has_extension(Path::new(name)), yes, "{name}");
        }
    }

    #[test]
    fn a_file_cut_short_is_noticed_and_stray_bytes_after_it_are_not() {
        ensure_whole(UPRIGHT).unwrap();
        for cut in [UPRIGHT.len() - 1, UPRIGHT.len() / 2, 60] {
            assert!(ensure_whole(&UPRIGHT[..cut]).is_err(), "{cut}");
        }
        for stray in [&[0u8; 7][..], &[0; 64], b"\xFF\xFF\xFF\xFFjunkjunk"] {
            ensure_whole(&[UPRIGHT, stray].concat()).unwrap();
        }
    }

    #[test]
    fn orientations_turn_the_picture_as_exif_defines_them() {
        // Stored as a b c / d e f.
        let canvas: Vec<u8> = b"abcdef".iter().flat_map(|&v| [v, v, v, 255]).collect();
        let expected = [(1, "abcdef"), (2, "cbafed"), (3, "fedcba"), (4, "defabc"), (5, "adbecf"), (6, "daebfc"), (7, "fcebda"), (8, "cfbead"), (0, "abcdef"), (9, "abcdef")];
        for (orientation, pixels) in expected {
            let img = upright(&canvas, 3, 2, orientation);
            assert_eq!((img.w, img.h), if (5..=8).contains(&orientation) { (2, 3) } else { (3, 2) }, "{orientation}");
            let want: Vec<u8> = pixels.bytes().flat_map(|v| [v; 3]).collect();
            assert_eq!(img.data, want, "{orientation}");
        }
    }

    #[test]
    #[cfg(not(target_os = "macos"))]
    fn without_a_decoder_the_error_says_what_to_do() {
        let error = format!("{:#}", crate::image_io::decode(UPRIGHT).err().expect("refused"));
        assert!(error.ends_with(NO_DECODER) && error.contains("JPEG or PNG"), "{error}");
    }

    #[cfg(target_os = "macos")]
    mod decoded {
        use super::*;
        use crate::image_io;

        /// The colours the fixtures were painted with: the quarters of the
        /// upright picture, top left, top right, bottom left, bottom right.
        const QUARTERS: [[u8; 3]; 4] = [[200, 60, 60], [60, 170, 70], [60, 80, 190], [210, 190, 70]];

        /// The colours in the middle of a picture's quarters.
        fn quarters(img: &Rgb) -> [[u8; 3]; 4] {
            let (w, h) = (img.w as usize, img.h as usize);
            [(w / 4, h / 4), (3 * w / 4, h / 4), (w / 4, 3 * h / 4), (3 * w / 4, 3 * h / 4)].map(|(x, y)| img.data[(y * w + x) * 3..][..3].try_into().unwrap())
        }

        /// Within what the fixtures' compression may change.
        fn assert_close(got: [[u8; 3]; 4], want: [[u8; 3]; 4]) {
            let close = got.iter().flatten().zip(want.iter().flatten()).all(|(&a, &b)| a.abs_diff(b) <= 4);
            assert!(close, "{got:?} is not {want:?}");
        }

        /// A Display P3 colour in 8-bit sRGB, from the two spaces' published
        /// primaries (the same white and the same tone curve).
        fn p3_to_srgb(p3: [u8; 3]) -> [u8; 3] {
            const M: [[f64; 3]; 3] = [[1.224_940, -0.224_940, 0.0], [-0.042_057, 1.042_057, 0.0], [-0.019_638, -0.078_636, 1.098_274]];
            let linear = p3.map(|v| {
                let v = f64::from(v) / 255.0;
                if v <= 0.040_45 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }
            });
            M.map(|row| {
                let v = row.iter().zip(linear).map(|(m, v)| m * v).sum::<f64>().clamp(0.0, 1.0);
                let v = if v <= 0.003_130_8 { v * 12.92 } else { 1.055 * v.powf(1.0 / 2.4) - 0.055 };
                (v * 255.0).round() as u8
            })
        }

        #[test]
        fn the_picture_is_turned_as_the_file_says() {
            let img = image_io::decode(UPRIGHT).unwrap();
            assert_eq!((img.w, img.h, img.data.len()), (96, 64, 96 * 64 * 3));
            assert_close(quarters(&img), QUARTERS);
            let [a, b, c, d] = QUARTERS;
            // Stored on its side, to be turned a quarter clockwise.
            let img = image_io::decode(ROTATED).unwrap();
            assert_eq!((img.w, img.h), (64, 96));
            assert_close(quarters(&img), [c, a, d, b]);
            // And mirrored as well.
            let img = image_io::decode(MIRRORED).unwrap();
            assert_eq!((img.w, img.h), (64, 96));
            assert_close(quarters(&img), [d, b, c, a]);
        }

        #[test]
        fn wide_colour_becomes_srgb_and_transparency_is_dropped() {
            let want = QUARTERS.map(p3_to_srgb);
            assert!(want[0][0] > QUARTERS[0][0] + 10, "the same numbers are a stronger red in P3: {want:?}");
            assert_close(quarters(&image_io::decode(DISPLAY_P3).unwrap()), want);
            // As for a PNG, the colour under the transparency.
            assert_close(quarters(&image_io::decode(TRANSPARENT).unwrap()), QUARTERS);
        }

        #[test]
        fn the_contents_decide_and_not_the_name() {
            let dir = tempfile::tempdir().unwrap();
            let (jpeg, heic) = (dir.path().join("really-a-jpeg.heic"), dir.path().join("really-heic.jpg"));
            image::RgbImage::from_pixel(40, 30, image::Rgb([90; 3])).save_with_format(&jpeg, image::ImageFormat::Jpeg).unwrap();
            std::fs::write(&heic, UPRIGHT).unwrap();
            assert_eq!(image_io::load(&jpeg).unwrap().w, 40);
            assert_close(quarters(&image_io::load(&heic).unwrap()), QUARTERS);
            assert!(crate::jpeg_quality::quality(&jpeg).is_some());
            assert_eq!(crate::jpeg_quality::quality(&heic), None);
            // A video's file type box is not a photo's.
            assert!(image_io::decode(include_bytes!("../tests/fixtures/hevc.mp4")).is_err());
        }

        #[test]
        fn the_size_is_checked_before_anything_is_decoded() {
            let error = |bytes: &[u8]| format!("{:#}", image_io::decode(bytes).err().expect("refused"));
            let at = UPRIGHT.windows(4).position(|w| w == b"ispe").unwrap() + 8;
            let mut huge = UPRIGHT.to_vec();
            huge[at..at + 4].copy_from_slice(&60_000u32.to_be_bytes());
            huge[at + 4..at + 8].copy_from_slice(&60_000u32.to_be_bytes());
            assert!(error(&huge).contains("Memory limit exceeded"), "{}", error(&huge));
            let refused = decode(UPRIGHT, |w, h| anyhow::bail!("{w} by {h}")).err().expect("refused");
            assert_eq!(refused.to_string(), "96 by 64");
        }

        #[test]
        fn damaged_files_are_refused_or_decoded_but_never_crash() {
            for cut in 0..UPRIGHT.len() {
                assert!(image_io::decode(&UPRIGHT[..cut]).is_err(), "cut to {cut} bytes");
            }
            // Coded picture data overwritten: an error, not a blank picture.
            let mut blank = UPRIGHT.to_vec();
            let data = blank.windows(4).position(|w| w == b"mdat").unwrap() + 4;
            blank[data..].fill(0);
            assert!(image_io::decode(&blank).is_err());
            let mut rng = crate::rng::Rng::new(5);
            for file in [UPRIGHT, MIRRORED, DISPLAY_P3, TRANSPARENT] {
                for _ in 0..60 {
                    let mut bytes = file.to_vec();
                    for _ in 0..1 + rng.u64() % 6 {
                        // Past the file type box, so that it stays a HEIC file.
                        let at = 40 + rng.u64() as usize % (bytes.len() - 40);
                        bytes[at] = rng.u64() as u8;
                    }
                    if let Ok(img) = decode(&bytes, |w, h| Ok(ensure!(w.max(h) <= 4096, "too large"))) {
                        assert_eq!(img.data.len(), img.w as usize * img.h as usize * 3);
                    }
                }
            }
        }
    }
}
