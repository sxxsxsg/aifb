// aifb desktop shell: thin Tauri wrapper. All business logic lives in the
// Python sidecar (aifb serve); the shell spawns it, reads the token URL
// from its stdout, and points the webview at it. Closing the window kills
// the sidecar.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{BufRead, BufReader};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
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
        .stderr(Stdio::null())
        .spawn()
        .map_err(|e| format!("failed to start aifb sidecar: {e}"))?;
    let stdout = child.stdout.take().ok_or("sidecar stdout missing")?;
    let mut reader = BufReader::new(stdout);
    let mut line = String::new();
    // First line: "aifb UI: http://127.0.0.1:<port>/#<token>"
    reader
        .read_line(&mut line)
        .map_err(|e| format!("sidecar did not report its URL: {e}"))?;
    let url = line
        .split_whitespace()
        .find(|w| w.starts_with("http://"))
        .ok_or_else(|| format!("unexpected sidecar banner: {line}"))?
        .to_string();
    app.state::<Sidecar>().0.lock().unwrap().replace(child);
    Ok(url)
}

fn main() {
    tauri::Builder::default()
        .manage(Sidecar(Mutex::new(None)))
        .setup(|app| {
            let handle = app.handle().clone();
            match spawn_sidecar(&handle) {
                Ok(url) => {
                    if let Some(window) = app.get_webview_window("main") {
                        let _ = window.navigate(url.parse().unwrap());
                    }
                }
                Err(e) => eprintln!("{e}"),
            }
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                if let Some(mut child) =
                    window.state::<Sidecar>().0.lock().unwrap().take()
                {
                    let _ = child.kill();
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running aifb desktop");
}
