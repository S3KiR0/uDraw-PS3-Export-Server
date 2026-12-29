"""uDraw Studio: Instant Artist (PS3) — Local Export Server GUI.

One-click DNS + HTTPS server that restores painting exports on stock OFW PS3s.
"""

import ctypes
import datetime as dt
import os
import queue
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext, ttk

from cert_gen import ensure_certificates
from servers import UDrawDNSServer, UDrawHTTPSServer, detect_local_ips

BASE_DIR = Path(__file__).resolve().parent
CERTS_DIR = BASE_DIR / "certs"
EXPORTS_DIR = BASE_DIR / "exports"


def is_admin() -> bool:
    if os.name != "nt":
        return os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


class UDrawApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("uDraw Studio PS3 — Local Export Server (OFW)")
        self.root.geometry("680x560")
        self.root.minsize(620, 500)

        self.log_queue: queue.Queue[str] = queue.Queue()
        self.dns_server: UDrawDNSServer | None = None
        self.https_server: UDrawHTTPSServer | None = None
        self.running = False
        self.upload_count = 0

        self.ips = detect_local_ips()
        self.selected_ip = tk.StringVar(value=self.ips[0])
        self.status_text = tk.StringVar(value="STOPPED")
        self.uploads_text = tk.StringVar(value="Saved Paintings: 0")

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_logs()

        if not is_admin():
            self.log(
                "[WARNING] Not running as Administrator! Ports 53 and 443 usually require "
                "Administrator rights. Run START.bat to launch with elevated permissions."
            )
        else:
            # Auto-start for zero-friction setup
            self.root.after(200, self.start_server)

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista" if os.name == "nt" else "clam")
        except tk.TclError:
            pass

        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)

        # Header
        header = ttk.Frame(main)
        header.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(
            header,
            text="uDraw Studio: Instant Artist — PS3 Export Server",
            font=("Segoe UI", 13, "bold"),
        ).pack(side=tk.LEFT)
        self.status_badge = tk.Label(
            header,
            textvariable=self.status_text,
            bg="#c0392b",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=3,
        )
        self.status_badge.pack(side=tk.RIGHT)

        # PS3 DNS Instructions Box
        dns_box = ttk.LabelFrame(main, text="Step 1 — Set This IP as Primary DNS on Your PS3", padding=10)
        dns_box.pack(fill=tk.X, pady=(0, 10))

        ip_row = ttk.Frame(dns_box)
        ip_row.pack(fill=tk.X)

        ttk.Label(ip_row, text="Your PC IP:", font=("Segoe UI", 10)).pack(side=tk.LEFT)
        self.ip_combo = ttk.Combobox(
            ip_row,
            textvariable=self.selected_ip,
            values=self.ips,
            width=18,
            state="readonly",
            font=("Consolas", 11, "bold"),
        )
        self.ip_combo.pack(side=tk.LEFT, padx=(8, 8))

        ttk.Button(ip_row, text="Copy IP", command=self._copy_ip).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(ip_row, text="Refresh IPs", command=self._refresh_ips).pack(side=tk.LEFT)

        ttk.Label(
            dns_box,
            text=(
                "PS3: Settings -> Network Settings -> Internet Connection Settings -> Custom ->\n"
                "IP Address: Automatic -> DNS Setting: Manual -> Primary DNS: <IP above>, Secondary DNS: 1.1.1.1"
            ),
            foreground="#444444",
            font=("Segoe UI", 9),
        ).pack(anchor=tk.W, pady=(8, 0))

        # Controls Row
        ctrl = ttk.Frame(main)
        ctrl.pack(fill=tk.X, pady=(0, 10))

        self.toggle_btn = ttk.Button(
            ctrl, text="Start Server", command=self.toggle_server, width=16
        )
        self.toggle_btn.pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(
            ctrl, text="Open Saved Paintings", command=self._open_exports, width=20
        ).pack(side=tk.LEFT, padx=(0, 8))

        ttk.Button(
            ctrl, text="Regenerate Certs", command=self._regen_certs, width=16
        ).pack(side=tk.LEFT)

        ttk.Label(
            ctrl, textvariable=self.uploads_text, font=("Segoe UI", 9, "bold")
        ).pack(side=tk.RIGHT)

        # Activity Log
        log_frame = ttk.LabelFrame(main, text="Live Activity Log", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_widget = scrolledtext.ScrolledText(
            log_frame,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#1e1e1e",
            fg="#e0e0e0",
            insertbackground="white",
            state=tk.DISABLED,
        )
        self.log_widget.pack(fill=tk.BOTH, expand=True)

    def log(self, message: str) -> None:
        ts = dt.datetime.now().strftime("%H:%M:%S")
        self.log_queue.put(f"[{ts}] {message}")

    def _poll_logs(self) -> None:
        while True:
            try:
                line = self.log_queue.get_nowait()
            except queue.Empty:
                break
            self.log_widget.configure(state=tk.NORMAL)
            self.log_widget.insert(tk.END, line + "\n")
            self.log_widget.see(tk.END)
            self.log_widget.configure(state=tk.DISABLED)
        self.root.after(100, self._poll_logs)

    def _copy_ip(self) -> None:
        ip = self.selected_ip.get()
        self.root.clipboard_clear()
        self.root.clipboard_append(ip)
        self.log(f"[UI] Copied {ip} to clipboard.")

    def _refresh_ips(self) -> None:
        self.ips = detect_local_ips()
        self.ip_combo["values"] = self.ips
        if self.selected_ip.get() not in self.ips:
            self.selected_ip.set(self.ips[0])
        self.log(f"[UI] Detected local IPs: {', '.join(self.ips)}")

    def _open_exports(self) -> None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(EXPORTS_DIR)  # type: ignore[attr-defined]
        else:
            self.log(f"[UI] Exports folder: {EXPORTS_DIR}")

    def _regen_certs(self) -> None:
        was_running = self.running
        if was_running:
            self.stop_server()
        try:
            _c, _k, msg = ensure_certificates(CERTS_DIR, force=True)
            self.log(f"[CERTS] {msg}")
        except Exception as e:
            self.log(f"[CERT ERROR] {e}")
            messagebox.showerror("Certificate Error", str(e))
            return
        if was_running:
            self.start_server()

    def _on_upload(self, saved_path: Path, code: str) -> None:
        self.upload_count += 1
        self.root.after(
            0, lambda: self.uploads_text.set(f"Saved Paintings: {self.upload_count}")
        )

    def toggle_server(self) -> None:
        if self.running:
            self.stop_server()
        else:
            self.start_server()

    def start_server(self) -> None:
        if self.running:
            return
        ip = self.selected_ip.get().strip()
        try:
            cert_path, key_path, cert_msg = ensure_certificates(CERTS_DIR, force=False)
            self.log(f"[CERTS] {cert_msg}")

            self.dns_server = UDrawDNSServer(ip, self.log)
            self.dns_server.start()

            self.https_server = UDrawHTTPSServer(
                cert_path, key_path, EXPORTS_DIR, self.log, self._on_upload
            )
            self.https_server.start()
        except PermissionError as e:
            self.stop_server()
            msg = (
                f"Permission denied binding port 53 or 443:\n{e}\n\n"
                "Please close this window and run START.bat as Administrator."
            )
            self.log(f"[ERROR] {msg}")
            messagebox.showerror("Administrator Rights Required", msg)
            return
        except OSError as e:
            self.stop_server()
            msg = (
                f"Could not bind UDP 53 or TCP 443:\n{e}\n\n"
                "Another program (like IIS, Apache, Skype, VPN, or another DNS/web server) "
                "may already be using port 53 or 443."
            )
            self.log(f"[ERROR] {msg}")
            messagebox.showerror("Port Already In Use", msg)
            return
        except Exception as e:
            self.stop_server()
            self.log(f"[ERROR] {e}")
            messagebox.showerror("Startup Error", str(e))
            return

        self.running = True
        self.status_text.set("RUNNING")
        self.status_badge.configure(bg="#27ae60")
        self.toggle_btn.configure(text="Stop Server")
        self.ip_combo.configure(state="disabled")
        self.log(
            f"[READY] Set PS3 Primary DNS to {ip}, launch uDraw Studio, and export a painting!"
        )

    def stop_server(self) -> None:
        if self.dns_server:
            self.dns_server.stop()
            self.dns_server = None
        if self.https_server:
            self.https_server.stop()
            self.https_server = None
        self.running = False
        self.status_text.set("STOPPED")
        self.status_badge.configure(bg="#c0392b")
        self.toggle_btn.configure(text="Start Server")
        self.ip_combo.configure(state="readonly")
        self.log("[INFO] Server stopped.")

    def _on_close(self) -> None:
        self.stop_server()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    UDrawApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
