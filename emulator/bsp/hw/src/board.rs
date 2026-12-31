//! The board's loop: the two uhid devices, the command FIFO and the microphone's check, in one
//! thread blocked in poll(2).

use std::{
    fs,
    io::{self, Read},
    os::fd::AsRawFd,
    path::Path,
};

use crate::{
    als::{self, Als},
    ipc::{self, Run},
    led::{self, Led},
    uhid::{self, Device},
};

struct Board {
    run: Run,
    led_dev: Device,
    als_dev: Device,
    led: Led,
    als: Als,
}

impl Board {
    fn led_event(&mut self) -> io::Result<()> {
        let ev = self.led_dev.read()?;
        let (reply, changed) = self.led.handle(&uhid::parse(&ev));
        if let Some([r, g, b]) = changed {
            let line = format!("{r} {g} {b}\n");
            self.run.publish("led", &line);
            self.run.notify(&format!("led {line}"));
        }
        reply.map_or(Ok(()), |r| self.led_dev.write(&r))
    }

    fn als_event(&mut self) -> io::Result<()> {
        let ev = self.als_dev.read()?;
        match self.als.handle(&uhid::parse(&ev)) {
            Some(r) => self.als_dev.write(&r),
            None => Ok(()),
        }
    }

    /// A command from the host: `als <lux>`.
    fn command(&mut self, line: &str) -> io::Result<()> {
        let Some(lux) = als::command(line) else {
            eprintln!("emulator-hw: unknown command: {line}");
            return Ok(());
        };
        let input = self.als.set(lux);
        self.run.publish("als", &format!("{}\n", self.als.lux));
        input.map_or(Ok(()), |r| self.als_dev.write(&r))
    }

    /// Reads what the command FIFO has and runs each whole line.
    fn commands(&mut self, fifo: &mut fs::File, pending: &mut String) -> io::Result<()> {
        let mut buf = [0u8; 512];
        match fifo.read(&mut buf) {
            Ok(n) => pending.push_str(&String::from_utf8_lossy(&buf[..n])),
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => {}
            Err(e) => return Err(e),
        }
        while let Some(i) = pending.find('\n') {
            let line: String = pending.drain(..=i).collect();
            self.command(line.trim())?;
        }
        Ok(())
    }
}

/// Which of the descriptors are readable, after waiting up to `timeout` ms (-1: for good); `None`
/// when a signal interrupted the wait.
fn wait(fds: [i32; 3], timeout: i32) -> io::Result<Option<[bool; 3]>> {
    let mut polls = fds.map(|fd| libc::pollfd {
        fd,
        events: libc::POLLIN,
        revents: 0,
    });
    // SAFETY: a valid array of pollfd for its length.
    if unsafe { libc::poll(polls.as_mut_ptr(), polls.len() as libc::nfds_t, timeout) } < 0 {
        let err = io::Error::last_os_error();
        if err.kind() == io::ErrorKind::Interrupted {
            return Ok(None);
        }
        return Err(err);
    }
    Ok(Some(polls.map(|p| p.revents & libc::POLLIN != 0)))
}

pub fn run() -> io::Result<()> {
    let run = Run::system();
    fs::create_dir_all(&run.0)?;
    let lux = ipc::saved_light(Path::new(ipc::SETTINGS)).unwrap_or(als::DEFAULT_LUX);
    let mut board = Board {
        led_dev: Device::create(&led::IDENTITY)?,
        als_dev: Device::create(&als::IDENTITY)?,
        led: Led::default(),
        als: Als::new(lux),
        run,
    };
    board.run.publish("led", "0 0 0\n");
    board.run.publish("als", &format!("{lux}\n"));
    let mut commands = board.run.fifos()?;
    let mut pending = String::new();
    let mut mic_live = false;
    board.run.publish("mic", "0\n");
    loop {
        let (live, capture) = ipc::microphone(Path::new(ipc::ASOUND));
        if live != mic_live {
            mic_live = live;
            board.run.publish("mic", if live { "1\n" } else { "0\n" });
            board.run.notify(if live { "mic 1\n" } else { "mic 0\n" });
        }
        let fds = [
            board.led_dev.as_raw_fd(),
            board.als_dev.as_raw_fd(),
            commands.as_raw_fd(),
        ];
        let Some([led_ready, als_ready, commands_ready]) =
            wait(fds, if capture { 1000 } else { -1 })?
        else {
            continue;
        };
        if led_ready {
            board.led_event()?;
        }
        if als_ready {
            board.als_event()?;
        }
        if commands_ready {
            board.commands(&mut commands, &mut pending)?;
        }
    }
}
