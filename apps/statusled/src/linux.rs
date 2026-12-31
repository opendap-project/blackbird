//! The status LED's loop on Linux: woken by the battery's `power_supply` uevents and by inotify on
//! the request and run directories, and by a pattern's timer only while one blinks or breathes.

use std::{
    fs, io,
    os::fd::AsRawFd,
    path::Path,
    time::{Duration, Instant},
};

use blackbird_device::Description;
use blackbird_platform::{kernel, run};

use crate::{inputs::Sources, leds, leds::Led, model::Show, table::Table};

fn description() -> io::Result<Description> {
    blackbird_device::locate::load()
        .map(|(_, d)| d)
        .map_err(|e| match e {
            blackbird_device::locate::LoadError::NotFound(_) => {
                io::Error::new(io::ErrorKind::NotFound, e.to_string())
            }
            _ => io::Error::new(io::ErrorKind::InvalidData, e.to_string()),
        })
}

/// Waits for a uevent, a change in a watched directory, or `wait`; drains what woke it.
fn sleep(netlink: &impl AsRawFd, watch: &impl AsRawFd, wait: Option<Duration>) -> io::Result<()> {
    let timeout = wait.map_or(-1, |w| w.as_millis().max(1) as i32);
    let mut fds = [netlink.as_raw_fd(), watch.as_raw_fd()].map(|fd| libc::pollfd {
        fd,
        events: libc::POLLIN,
        revents: 0,
    });
    // SAFETY: a valid array of pollfd for its length.
    let n = unsafe { libc::poll(fds.as_mut_ptr(), 2, timeout) };
    if n < 0 {
        let e = io::Error::last_os_error();
        if e.kind() != io::ErrorKind::Interrupted {
            return Err(e);
        }
    }
    if fds[0].revents & libc::POLLIN != 0 {
        kernel::drain(netlink);
    }
    if fds[1].revents & libc::POLLIN != 0 {
        kernel::drain(watch);
    }
    Ok(())
}

pub fn run() -> io::Result<()> {
    let d = description()?;
    let table = Table::of(&d);
    let sources = Sources::system();
    let class = Path::new(leds::SYSFS);
    // Found again whenever it goes (a uevent wakes the loop when it comes back).
    let mut status = Led::of(&d, class).ok();
    fs::create_dir_all(run::LED_REQUESTS)?;
    let netlink = kernel::uevents()?;
    let watch = kernel::inotify(&[run::LED_REQUESTS, run::DIR])?;
    let mut shown: Option<Show> = None;
    let mut since = Instant::now();
    loop {
        // The composer's directory comes and goes with the composer: watched whenever it exists (adding
        // a watch twice is harmless).
        kernel::watch(&watch, run::COMPOSER_DIR);
        let now = table.decide(&sources.read());
        if now != shown {
            shown = now;
            since = Instant::now();
        }
        if status.is_none() {
            status = Led::of(&d, class).ok();
        }
        let (rgb, brightness, wait) = match shown {
            None => ([0; 3], 0.0, None),
            Some(s) => {
                let (brightness, stays) = table.timings.at(s.pattern, since.elapsed());
                (s.rgb, brightness, stays)
            }
        };
        if let Some(l) = status.as_mut()
            && !l.show(rgb, brightness)
        {
            status = None;
        }
        sleep(&netlink, &watch, wait)?;
    }
}
