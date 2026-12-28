// aifb desktop shell: thin Tauri wrapper. All business logic lives in the
// Python sidecar (aifb serve); the shell spawns it, reads the token URL
// from its stdout, and points the webview at it. Closing the window kills
// the sidecar.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use std::sync::{mpsc, Mutex};
use std::time::Duration;
use tauri::{Manager, WindowEvent};

struct Sidecar(Mutex<Option<Child>>);

fn spawn_sidecar(app: &tauri::AppHandle) -> Result<String, String> {
    // Bundled: <resources>/sidecar/aifb-sidecar[.exe]
    // Dev fallback: `aifb` on PATH.
    let exe = if cfg!(windows) { "aifb-sidecar.exe" } else { "aifb-sidecar" };
    let bundled = app
        .path()
        .resource_dir()
        .map(|d| d.join("sidecar").join("aifb-sidecar").join(exe))
        .ok()
        .filter(|p| p.exists())
        .or_else(|| {
            // Portable layout: sidecar/ next to the exe.
            std::env::current_exe().ok().and_then(|e| {
                e.parent()
                    .map(|d| d.join("sidecar").join("aifb-sidecar").join(exe))
            }).filter(|p| p.exists())
        });
    let mut cmd = match &bundled {
        Some(path) => Command::new(path),
        None => Command::new("aifb"),
    };
    let mut child = cmd
        .args(["serve", "--port", "0"])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::from(
            std::fs::File::create(
                std::env::temp_dir().join("aifb-sidecar.log"),
            )
            .map_err(|e| format!("cannot open sidecar log: {e}"))?,
        ))
        .spawn()
        .map_err(|e| format!("failed to start aifb sidecar: {e}"))?;
    let stdout = match child.stdout.take() {
        Some(s) => s,
        None => {
            let _ = child.kill();
            return Err("sidecar stdout missing".to_string());
        }
    };
    // First line: "aifb UI: http://127.0.0.1:<port>/#<token>". Keep
    // draining stdout afterwards: dropping the pipe would make later
    // sidecar writes fail with BrokenPipeError.
    let (tx, rx) = mpsc::channel::<String>();
    std::thread::spawn(move || {
        let mut reader = BufReader::new(stdout);
        let mut line = String::new();
        if reader.read_line(&mut line).is_ok() {
            let _ = tx.send(line);
        }
        let mut sink = String::new();
        while reader.read_line(&mut sink).map(|n| n > 0).unwrap_or(false) {
            sink.clear();
        }
    });
    let line = match rx.recv_timeout(Duration::from_secs(60)) {
        Ok(line) => line,
        Err(_) => {
            let _ = child.kill();
            return Err(
                "sidecar did not report its URL within 60s; \
                 see aifb-sidecar.log in your temp folder"
                    .to_string(),
            );
        }
    };
    let url = match line.split_whitespace().find(|w| w.starts_with("http://")) {
        Some(u) => u.to_string(),
        None => {
            let _ = child.kill();
            return Err(format!("unexpected sidecar banner: {line}"));
        }
    };
    app.state::<Sidecar>().0.lock().unwrap().replace(child);
    Ok(url)
}

fn main() {
    tauri::Builder::default()
        .manage(Sidecar(Mutex::new(None)))
        .setup(|app| {
            let handle = app.handle().clone();
            let window = app.get_webview_window("main");
            match spawn_sidecar(&handle) {
                Ok(url) => match url.parse() {
                    Ok(parsed) => {
                        if let Some(window) = window {
                            let _ = window.navigate(parsed);
                        }
                    }
                    Err(e) => eprintln!("bad sidecar URL {url}: {e}"),
                },
                Err(e) => {
                    // No console in release builds: show the error in
                    // the window instead of failing silently.
                    eprintln!("{e}");
                    if let Some(window) = window {
                        let html = format!(
                            "data:text/html,<body style='font-family:sans-serif;\
                             padding:2em'><h2>aifb failed to start</h2><p>{}</p>\
                             <p>Log: aifb-sidecar.log in your temp folder.</p>",
                            e.replace('<', "&lt;")
                        );
                        if let Ok(parsed) = html.parse() {
                            let _ = window.navigate(parsed);
                        }
                    }
                }
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                if let Some(mut child) =
                    window.state::<Sidecar>().0.lock().unwrap().take()
                {
                    let _ = child.kill();
                    let _ = child.wait();
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running aifb desktop");
}
