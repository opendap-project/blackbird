//! The splash screen of Blackbird OS (design system, "Splash screen"; composer and UI runtime spec §9):
//! the OpenDAP vertical lockup, light, centred on the background, shown while the OS loads. The
//! boot UI (`blackbird-apps-boot`) and the composer draw it from here, so the screen shows one image
//! from the first frame to the interface.

/// The official light vertical lockup (Blackbird UI design/brand/svg), never redrawn; build.rs checks
/// it is there.
const LOCKUP_SVG: &[u8] = include_bytes!("../../design/brand/svg/opendap-vertical-light.svg");
/// The lockup's width as a share of the display's short side.
pub const LOCKUP_SHARE: f32 = 0.40;
/// The tokens the splash screen draws with, from Blackbird UI's published tokens
/// (`export/css/tokens.css`), read by build.rs: never typed by hand.
mod tokens {
    include!(concat!(env!("OUT_DIR"), "/tokens.rs"));
}

/// The background, `--bg` (`semantic.bg`, graphite 950), as 8-bit sRGB.
pub const BACKGROUND: [u8; 3] = tokens::BG;
/// The least time the splash screen stays on screen, so it is seen as intended, not as a flash.
pub const MINIMUM_MS: u64 = 5000;
/// The fade from the splash screen to the interface, `--motion-duration-slow`.
pub const FADE_MS: u64 = tokens::MOTION_DURATION_SLOW_MS;
/// Where `blackbird-apps-boot` records, in CLOCK_MONOTONIC milliseconds, when the splash screen first showed.
pub const SHOWN_AT_PATH: &str = blackbird_platform::run::SPLASH_SHOWN;
/// The boot UI covering a restart of the composer has the display device open and its splash screen
/// ready, and waits for DRM master: a stopping composer may let it go (blackbird-apps-boot cover).
pub const COVER_ARMED_PATH: &str = blackbird_platform::run::BOOT_ARMED;
/// The boot UI's splash screen is on the display.
pub const COVER_SHOWN_PATH: &str = blackbird_platform::run::BOOT_ON_SCREEN;

/// The lockup rasterized as premultiplied RGBA, with its top-left corner on the display.
pub struct Lockup {
    pub width: u32,
    pub height: u32,
    pub x: i32,
    pub y: i32,
    pub rgba: Vec<u8>,
}

/// The lockup at its size for a display of `width` × `height` pixels, centred.
pub fn lockup(width: u32, height: u32) -> Option<Lockup> {
    let tree = resvg::usvg::Tree::from_data(LOCKUP_SVG, &resvg::usvg::Options::default()).ok()?;
    let source = tree.size();
    let w = (width.min(height) as f32 * LOCKUP_SHARE).round().max(1.0);
    let scale = w / source.width();
    let h = (source.height() * scale).round().max(1.0);
    let mut pixmap = resvg::tiny_skia::Pixmap::new(w as u32, h as u32)?;
    resvg::render(
        &tree,
        resvg::tiny_skia::Transform::from_scale(scale, scale),
        &mut pixmap.as_mut(),
    );
    Some(Lockup {
        width: w as u32,
        height: h as u32,
        x: (width as i32 - w as i32) / 2,
        y: (height as i32 - h as i32) / 2,
        rgba: pixmap.take(),
    })
}

/// The whole screen as XRGB8888 (little-endian B, G, R, X bytes): the lockup over the background.
pub fn screen_xrgb(width: u32, height: u32, stride: usize) -> Vec<u8> {
    let mut out = vec![0u8; stride * height as usize];
    for row in out.chunks_exact_mut(stride) {
        for px in row[..width as usize * 4].as_chunks_mut::<4>().0 {
            px.copy_from_slice(&[BACKGROUND[2], BACKGROUND[1], BACKGROUND[0], 0xff]);
        }
    }
    if let Some(l) = lockup(width, height) {
        for y in 0..l.height as usize {
            for x in 0..l.width as usize {
                let s = &l.rgba[(y * l.width as usize + x) * 4..][..4];
                let (dx, dy) = (l.x as usize + x, l.y as usize + y);
                let d = &mut out[dy * stride + dx * 4..][..4];
                // Premultiplied RGBA over the opaque background, into B, G, R order.
                let a = s[3] as u32;
                for (dst, src) in [(2, 0), (1, 1), (0, 2)] {
                    d[dst] = (s[src] as u32 + d[dst] as u32 * (255 - a) / 255).min(255) as u8;
                }
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    // The values these tokens had when the splash screen typed them by hand.
    #[test]
    fn every_token_keeps_its_value() {
        assert_eq!(BACKGROUND, [0x11, 0x13, 0x15]);
        assert_eq!(FADE_MS, 320);
    }

    #[test]
    fn lockup_is_centred_and_sized_by_the_short_side() {
        let l = lockup(320, 480).unwrap();
        assert_eq!(l.width, 128);
        assert_eq!(l.x, (320 - 128) / 2);
        assert!(l.height > 0 && l.y > 0);
        assert!(
            l.rgba.iter().skip(3).step_by(4).any(|&a| a == 255),
            "the lockup has opaque pixels"
        );
    }

    #[test]
    fn screen_is_background_outside_the_lockup() {
        let s = screen_xrgb(320, 480, 320 * 4);
        assert_eq!(
            &s[..4],
            &[BACKGROUND[2], BACKGROUND[1], BACKGROUND[0], 0xff]
        );
    }
}
