use std::io::{Read, Write};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use axum::extract::ws::{Message, WebSocket};
use futures_util::{SinkExt, StreamExt};
use portable_pty::{native_pty_system, CommandBuilder, PtySize};
use serde::Deserialize;

#[derive(Deserialize)]
struct PtyControlMsg {
    #[serde(rename = "type")]
    kind: String,
    cols: Option<u16>,
    rows: Option<u16>,
}

pub async fn handle_pty_ws(socket: WebSocket, cwd: PathBuf, cols: u16, rows: u16) {
    let pty_system = native_pty_system();
    let pair = match pty_system.openpty(PtySize {
        rows: rows.clamp(10, 120),
        cols: cols.clamp(40, 240),
        pixel_width: 0,
        pixel_height: 0,
    }) {
        Ok(p) => p,
        Err(e) => {
            tracing::error!("Failed to open PTY: {e}");
            return;
        }
    };

    #[cfg(unix)]
    let mut cmd = {
        let mut c = CommandBuilder::new("/bin/bash");
        c.arg("-i");
        c.env("TERM", "xterm-256color");
        c.env("LANG", "C.UTF-8");
        c
    };
    #[cfg(windows)]
    let mut cmd = {
        let mut c = CommandBuilder::new("powershell.exe");
        c.arg("-NoLogo");
        c
    };
    cmd.cwd(&cwd);

    let mut child = match pair.slave.spawn_command(cmd) {
        Ok(c) => c,
        Err(e) => {
            tracing::error!("Failed to spawn shell in PTY: {e}");
            return;
        }
    };
    drop(pair.slave);

    let mut reader = match pair.master.try_clone_reader() {
        Ok(r) => r,
        Err(_) => return,
    };
    let writer = match pair.master.take_writer() {
        Ok(w) => Arc::new(Mutex::new(w)),
        Err(_) => return,
    };
    let master = Arc::new(Mutex::new(pair.master));

    let (mut ws_tx, mut ws_rx) = socket.split();
    let (out_tx, mut out_rx) = tokio::sync::mpsc::channel::<Vec<u8>>(128);

    // Blocking PTY stdout reader thread
    std::thread::spawn(move || {
        let mut buf = [0u8; 4096];
        loop {
            match reader.read(&mut buf) {
                Ok(0) | Err(_) => break,
                Ok(n) => {
                    if out_tx.blocking_send(buf[..n].to_vec()).is_err() {
                        break;
                    }
                }
            }
        }
    });

    // Forward PTY bytes -> WebSocket
    let send_task = tokio::spawn(async move {
        while let Some(chunk) = out_rx.recv().await {
            let text = String::from_utf8_lossy(&chunk).to_string();
            if ws_tx.send(Message::Text(text)).await.is_err() {
                break;
            }
        }
    });

    // Forward WebSocket -> PTY stdin / resize
    let writer_c = writer.clone();
    let master_c = master.clone();
    while let Some(Ok(msg)) = ws_rx.next().await {
        match msg {
            Message::Text(txt) => {
                if txt.starts_with("{\"type\":\"resize\"") {
                    if let Ok(ctrl) = serde_json::from_str::<PtyControlMsg>(&txt) {
                        if ctrl.kind == "resize" {
                            if let (Some(c), Some(r)) = (ctrl.cols, ctrl.rows) {
                                if let Ok(m) = master_c.lock() {
                                    let _ = m.resize(PtySize {
                                        rows: r.clamp(10, 120),
                                        cols: c.clamp(40, 240),
                                        pixel_width: 0,
                                        pixel_height: 0,
                                    });
                                }
                            }
                            continue;
                        }
                    }
                }
                if let Ok(mut w) = writer_c.lock() {
                    let _ = w.write_all(txt.as_bytes());
                    let _ = w.flush();
                }
            }
            Message::Binary(bin) => {
                if let Ok(mut w) = writer_c.lock() {
                    let _ = w.write_all(&bin);
                    let _ = w.flush();
                }
            }
            Message::Close(_) => break,
            _ => {}
        }
    }

    send_task.abort();
    let _ = child.kill();
}
