"""Background DNS (UDP 53) and HTTPS (TCP 443) servers for uDraw Studio: Instant Artist (PS3)."""

import datetime as dt
import json
import random
import socket
import ssl
import struct
import threading
from pathlib import Path
from typing import Callable

from cert_gen import TARGET_HOST

UPSTREAM_DNS = ("1.1.1.1", 53)
FALLBACK_DNS = ("8.8.8.8", 53)
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def detect_local_ips() -> list[str]:
    """Return a deduplicated list of local IPv4 addresses, with the primary LAN IP first."""
    ips: list[str] = []

    # Primary outbound interface IP
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            primary = s.getsockname()[0]
            if primary and not primary.startswith("127."):
                ips.append(primary)
    except OSError:
        pass

    # All host IPv4 addresses
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass

    if not ips:
        ips.append("127.0.0.1")
    return ips


def parse_dns_question(packet: bytes) -> tuple[str, int, int, int] | None:
    """Parse the first DNS question from a raw UDP DNS query.

    Returns (qname_lower, qtype, qclass, question_end_offset) or None if malformed.
    """
    if len(packet) < 12:
        return None
    pos = 12
    labels = []
    while pos < len(packet):
        length = packet[pos]
        pos += 1
        if length == 0:
            break
        if length & 0xC0:
            return None
        if pos + length > len(packet):
            return None
        labels.append(packet[pos : pos + length].decode("ascii", errors="replace"))
        pos += length
    if pos + 4 > len(packet):
        return None
    qtype, qclass = struct.unpack(">HH", packet[pos : pos + 4])
    return ".".join(labels).lower(), qtype, qclass, pos + 4


def build_dns_a_response(query: bytes, q_end: int, ip: str) -> bytes:
    txid = query[:2]
    flags = 0x8180  # Standard response, recursion available, NOERROR
    header = txid + struct.pack(">HHHHH", flags, 1, 1, 0, 0)
    question = query[12:q_end]
    answer = (
        b"\xc0\x0c"
        + struct.pack(">HHIH", 1, 1, 60, 4)
        + socket.inet_aton(ip)
    )
    return header + question + answer


def build_dns_empty_response(query: bytes, q_end: int) -> bytes:
    txid = query[:2]
    flags = 0x8180
    header = txid + struct.pack(">HHHHH", flags, 1, 0, 0, 0)
    return header + query[12:q_end]


class UDrawDNSServer:
    def __init__(self, redirect_ip: str, log_cb: Callable[[str], None]):
        self.redirect_ip = redirect_ip
        self.log = log_cb
        self._sock: socket.socket | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", 53))
        sock.settimeout(0.5)
        self._sock = sock
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.log(f"[DNS] Listening on UDP 53 (redirecting {TARGET_HOST} -> {self.redirect_ip})")

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            sock = self._sock
            if not sock:
                break
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._handle_query, args=(data, addr), daemon=True
            ).start()

    def _handle_query(self, data: bytes, addr: tuple[str, int]) -> None:
        parsed = parse_dns_question(data)
        if not parsed:
            return
        qname, qtype, _qclass, q_end = parsed

        if qname == TARGET_HOST:
            if qtype == 1:  # A
                resp = build_dns_a_response(data, q_end, self.redirect_ip)
                self.log(f"[DNS REDIRECT] {addr[0]} asked for {qname} -> {self.redirect_ip}")
            else:
                resp = build_dns_empty_response(data, q_end)
            if self._sock:
                try:
                    self._sock.sendto(resp, addr)
                except OSError:
                    pass
            return

        # Forward all other PS3 queries (PSN, etc.) upstream
        for upstream in (UPSTREAM_DNS, FALLBACK_DNS):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as up:
                    up.settimeout(2.5)
                    up.sendto(data, upstream)
                    resp, _ = up.recvfrom(4096)
                if self._sock:
                    self._sock.sendto(resp, addr)
                return
            except OSError:
                continue


class UDrawHTTPSServer:
    def __init__(
        self,
        cert_file: Path,
        key_file: Path,
        exports_dir: Path,
        log_cb: Callable[[str], None],
        upload_cb: Callable[[Path, str], None],
    ):
        self.cert_file = cert_file
        self.key_file = key_file
        self.exports_dir = exports_dir
        self.log = log_cb
        self.on_upload = upload_cb
        self._sock: socket.socket | None = None
        self._ctx: ssl.SSLContext | None = None
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1
        ctx.maximum_version = ssl.TLSVersion.TLSv1
        ctx.set_ciphers("AES128-SHA:AES256-SHA:RC4-SHA:ALL:@SECLEVEL=0")
        ctx.load_cert_chain(certfile=str(self.cert_file), keyfile=str(self.key_file))
        self._ctx = ctx

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", 443))
        sock.listen(10)
        sock.settimeout(0.5)
        self._sock = sock

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self.log("[HTTPS] Listening on TCP 443 (TLS 1.0 PS3 mode)")

    def stop(self) -> None:
        self._stop_event.set()
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            sock = self._sock
            if not sock:
                break
            try:
                conn, addr = sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=self._handle_client, args=(conn, addr), daemon=True
            ).start()

    def _handle_client(self, conn: socket.socket, addr: tuple[str, int]) -> None:
        conn.settimeout(15.0)
        self.log(f"[HTTPS] Connection from PS3 ({addr[0]})")
        try:
            assert self._ctx is not None
            tls = self._ctx.wrap_socket(conn, server_side=True)
            self.log(f"[SSL OK] Handshake passed! Cipher: {tls.cipher()[0]}")

            # Read HTTP headers
            raw = b""
            while b"\r\n\r\n" not in raw:
                chunk = tls.recv(4096)
                if not chunk:
                    break
                raw += chunk

            if b"\r\n\r\n" not in raw:
                tls.close()
                return

            header_bytes, body = raw.split(b"\r\n\r\n", 1)
            headers_text = header_bytes.decode("iso-8859-1", errors="replace")

            content_length = 0
            for line in headers_text.split("\r\n")[1:]:
                if line.lower().startswith("content-length:"):
                    content_length = int(line.split(":", 1)[1].strip())
                    break

            while len(body) < content_length:
                chunk = tls.recv(4096)
                if not chunk:
                    break
                body += chunk

            code = "".join(random.choices(CODE_ALPHABET, k=7))
            saved_path: Path | None = None

            # Extract PNG payload from multipart/form-data
            png_start = body.find(b"\x89PNG\r\n\x1a\n")
            if png_start != -1:
                png_end = body.find(b"IEND", png_start)
                if png_end != -1:
                    png_data = body[png_start : png_end + 8]
                    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
                    saved_path = self.exports_dir / f"uDraw_{stamp}_{code}.png"
                    saved_path.write_bytes(png_data)
                    self.log(
                        f"[UPLOAD] Saved {saved_path.name} ({len(png_data):,} bytes)"
                    )

            resp_body = json.dumps({"status": 1, "code": code}, separators=(",", ":")).encode("ascii")
            response = (
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: application/json\r\n"
                + f"Content-Length: {len(resp_body)}\r\n".encode("ascii")
                + b"Connection: close\r\n\r\n"
                + resp_body
            )
            tls.sendall(response)
            tls.close()
            self.log(f"[SUCCESS] Returned code {code} to PS3! Trophy should unlock.")

            if saved_path is not None:
                self.on_upload(saved_path, code)

        except ssl.SSLError as e:
            self.log(f"[SSL ERROR] {e}")
            try:
                conn.close()
            except OSError:
                pass
        except Exception as e:
            self.log(f"[HTTPS ERROR] {e}")
            try:
                conn.close()
            except OSError:
                pass
