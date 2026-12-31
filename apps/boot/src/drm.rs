//! The display through DRM/KMS: the first card with a connected display, its mode, and the splash
//! screen in a dumb buffer, shown once the boot UI holds DRM master.

use std::{
    fs::{File, OpenOptions},
    os::fd::{AsFd, BorrowedFd},
    time::{Duration, Instant},
};

use drm::{
    Device as _,
    buffer::Buffer as _,
    buffer::DrmFourcc,
    control::{
        Device as ControlDevice, Mode, ModeTypeFlags, connector, crtc, dumbbuffer, framebuffer,
    },
};

use crate::log;

struct Card(File);

impl AsFd for Card {
    fn as_fd(&self) -> BorrowedFd<'_> {
        self.0.as_fd()
    }
}
impl drm::Device for Card {}
impl ControlDevice for Card {}

/// The splash screen ready on a display: the buffer drawn, its framebuffer made, not yet shown.
pub struct Screen {
    card: Card,
    conn: connector::Handle,
    crtc: crtc::Handle,
    mode: Mode,
    fb: framebuffer::Handle,
    // Kept for as long as the framebuffer shows it.
    _buffer: dumbbuffer::DumbBuffer,
}

fn panel_size() -> Option<(u16, u16)> {
    let (_, d) = blackbird_device::locate::load().ok()?;
    d.display.map(|d| (d.width_px as u16, d.height_px as u16))
}

fn open_card() -> Option<Card> {
    let mut cards: Vec<_> = std::fs::read_dir("/dev/dri")
        .ok()?
        .flatten()
        .map(|e| e.path())
        .collect();
    cards.sort();
    cards
        .into_iter()
        .filter(|p| {
            p.file_name()
                .is_some_and(|n| n.to_string_lossy().starts_with("card"))
        })
        .find_map(|p| {
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(p)
                .ok()
                .map(Card)
        })
}

/// The panel's own size from the description, then a kernel command-line mode, then the
/// preferred one: the same choice as the composer's, so the hand-over keeps the mode.
fn choose_mode(modes: &[Mode], native: Option<(u16, u16)>) -> Option<Mode> {
    modes
        .iter()
        .find(|m| Some(m.size()) == native)
        .or_else(|| {
            modes
                .iter()
                .find(|m| m.mode_type().contains(ModeTypeFlags::USERDEF))
        })
        .or_else(|| {
            modes
                .iter()
                .find(|m| m.mode_type().contains(ModeTypeFlags::PREFERRED))
        })
        .or_else(|| modes.first())
        .copied()
}

/// What `prepare` stops at: nothing to show (exit 0) or a failure (exit 1).
fn none(msg: &str) -> i32 {
    log(msg);
    0
}

fn failed(msg: &str) -> i32 {
    log(msg);
    1
}

impl Screen {
    /// Opens the display and draws the splash screen into a buffer; `Err` is the exit code.
    pub fn prepare() -> Result<Self, i32> {
        let card = open_card().ok_or_else(|| none("no display device: nothing to show"))?;
        let resources = card
            .resource_handles()
            .map_err(|_| none("not a KMS device"))?;
        let conn = resources
            .connectors()
            .iter()
            .filter_map(|c| card.get_connector(*c, true).ok())
            .find(|c| c.state() == connector::State::Connected)
            .ok_or_else(|| none("no connected display"))?;
        let crtc = conn
            .encoders()
            .iter()
            .filter_map(|e| card.get_encoder(*e).ok())
            .flat_map(|e| resources.filter_crtcs(e.possible_crtcs()))
            .next()
            .ok_or_else(|| none("no CRTC for the display"))?;
        let mode = choose_mode(conn.modes(), panel_size())
            .ok_or_else(|| none("the display has no modes"))?;
        let (w, h) = mode.size();
        let mut buffer = card
            .create_dumb_buffer((w as u32, h as u32), DrmFourcc::Xrgb8888, 32)
            .map_err(|_| failed("cannot allocate a buffer"))?;
        let pitch = buffer.pitch() as usize;
        let mut map = card
            .map_dumb_buffer(&mut buffer)
            .map_err(|err| failed(&format!("cannot map the buffer: {err}")))?;
        let pixels = blackbird_ui_splash::screen_xrgb(w as u32, h as u32, pitch);
        let n = pixels.len().min(map.as_mut().len());
        map.as_mut()[..n].copy_from_slice(&pixels[..n]);
        drop(map);
        let fb = card
            .add_framebuffer(&buffer, 24, 32)
            .map_err(|_| failed("cannot create a framebuffer"))?;
        Ok(Screen {
            conn: conn.handle(),
            card,
            crtc,
            mode,
            fb,
            _buffer: buffer,
        })
    }

    /// At boot nobody holds the display. When the boot UI covers a restart of the composer, DRM
    /// master may still be on its way out of the old composer: wait for it, up to `timeout`.
    pub fn take_master(&self, timeout: Duration) -> bool {
        let deadline = Instant::now() + timeout;
        while self.card.acquire_master_lock().is_err() {
            if Instant::now() >= deadline {
                return false;
            }
            std::thread::sleep(Duration::from_millis(5));
        }
        true
    }

    /// Puts the splash screen on the display.
    pub fn show(&self) -> std::io::Result<()> {
        self.card.set_crtc(
            self.crtc,
            Some(self.fb),
            (0, 0),
            &[self.conn],
            Some(self.mode),
        )
    }

    /// Gives DRM master up but keeps the framebuffer: the composer becomes master and replaces it.
    pub fn release(&self) {
        if let Err(err) = self.card.release_master_lock() {
            log(&format!("cannot release the display: {err}"));
        }
    }
}
