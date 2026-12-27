"""Minimal local HTTP proxy bridge -> upstream SOCKS5/HTTP.

Why self-written: Claude Code does not support SOCKS at all and Codex's
SOCKS support is inconsistent, so CLIs always talk HTTP CONNECT to this
bridge. sing-box/mihomo would work but are GPL-3.0 and ~50MB per profile;
CONNECT->SOCKS5 with username/password auth and remote DNS is a few
hundred lines with zero licence burden.
"""
from __future__ import annotations

import ipaddress
import socket
import struct
import threading
from typing import Optional, Tuple


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("unexpected EOF")
        data += chunk
    return data


def socks5_connect(upstream: Tuple[str, int], username: Optional[str],
                   password: Optional[str], dest_host: str,
                   dest_port: int, timeout: float = 15.0) -> socket.socket:
    """Open a TCP connection to dest via a SOCKS5 upstream (remote DNS)."""
    sock = socket.create_connection(upstream, timeout=timeout)
    try:
        if username and (len(username.encode()) > 255
                         or len((password or "").encode()) > 255):
            raise ConnectionError("SOCKS5: credential longer than 255 bytes")
        methods = b"\x02" if username else b"\x00"
        sock.sendall(b"\x05" + bytes([len(methods)]) + methods)
        ver, method = _recv_exact(sock, 2)
        if ver != 5 or method not in (0, 2) or (username and method != 2) \
                or (not username and method != 0):
            raise ConnectionError("SOCKS5: unacceptable auth method")
        if method == 2:
            u = (username or "").encode()
            p = (password or "").encode()
            sock.sendall(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
            _, status = _recv_exact(sock, 2)
            if status != 0:
                raise ConnectionError("SOCKS5: auth failed")
        host = dest_host.strip("[]")
        try:
            ip = ipaddress.ip_address(host)
            addr = (b"\x01" if ip.version == 4 else b"\x04") + ip.packed
        except ValueError:
            host_b = host.encode("idna")
            if len(host_b) > 255:
                raise ConnectionError("SOCKS5: hostname too long")
            addr = b"\x03" + bytes([len(host_b)]) + host_b
        sock.sendall(b"\x05\x01\x00" + addr + struct.pack(">H", dest_port))
        ver, rep, _, atyp = _recv_exact(sock, 4)
        if ver != 5 or rep != 0:
            raise ConnectionError(f"SOCKS5: connect refused, rep={rep}")
        if atyp == 1:
            _recv_exact(sock, 4)
        elif atyp == 3:
            _recv_exact(sock, _recv_exact(sock, 1)[0])
        elif atyp == 4:
            _recv_exact(sock, 16)
        else:
            raise ConnectionError(f"SOCKS5: unknown atyp {atyp}")
        _recv_exact(sock, 2)  # bound port
        sock.settimeout(None)  # tunnel is long-lived; no handshake timeout
        return sock
    except Exception:
        sock.close()
        raise


class ProxyBridge:
    """HTTP CONNECT (and plain HTTP forward) -> SOCKS5 upstream, loopback only."""

    def __init__(self, upstream_host: str, upstream_port: int,
                 username: Optional[str] = None, password: Optional[str] = None):
        self.upstream = (upstream_host, upstream_port)
        self.username = username
        self.password = password
        self._srv: Optional[socket.socket] = None
        self._thread: Optional[threading.Thread] = None
        self.port: Optional[int] = None
        self._slots = threading.BoundedSemaphore(128)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> "ProxyBridge":
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind(("127.0.0.1", 0))
        self._srv.listen(64)
        self._srv.settimeout(1)  # accept loop polls so stop() is prompt
        self.port = self._srv.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._srv:
            self._srv.close()
            self._srv = None

    def _serve(self) -> None:
        while self._srv is not None:
            try:
                client, _ = self._srv.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            if not self._slots.acquire(blocking=False):
                client.close()
                continue
            threading.Thread(target=self._handle_guarded, args=(client,),
                             daemon=True).start()

    def _handle_guarded(self, client: socket.socket) -> None:
        try:
            self._handle(client)
        finally:
            self._slots.release()

    def _handle(self, client: socket.socket) -> None:
        tunnelled = False
        try:
            client.settimeout(30)
            head = b""
            while b"\r\n\r\n" not in head and len(head) < 65536:
                chunk = client.recv(4096)
                if not chunk:
                    return
                head += chunk
            if b"\r\n\r\n" not in head:
                client.sendall(b"HTTP/1.1 431 Request Header Fields Too Large\r\n\r\n")
                return
            first = head.split(b"\r\n", 1)[0].decode("latin-1")
            parts = first.split(" ")
            if len(parts) < 2:
                return
            method, target = parts[0].upper(), parts[1]
            if method == "CONNECT":
                host, _, port = target.rpartition(":")
                upstream = socks5_connect(self.upstream, self.username,
                                          self.password, host, int(port))
                client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                tunnelled = True
                client.settimeout(None)
                rest = head.split(b"\r\n\r\n", 1)[1]
                if rest:
                    upstream.sendall(rest)
                self._pump(client, upstream)
            else:  # plain HTTP absolute-URI forward
                from urllib.parse import urlparse

                u = urlparse(target)
                upstream = socks5_connect(self.upstream, self.username,
                                          self.password, u.hostname,
                                          u.port or 80)
                path = u.path or "/"
                if u.query:
                    path += "?" + u.query
                lines = head.split(b"\r\n")
                lines[0] = f"{method} {path} HTTP/1.1".encode()
                hop = {b"proxy-authorization", b"proxy-connection",
                       b"connection", b"keep-alive", b"te", b"trailer",
                       b"transfer-encoding", b"upgrade"}
                lines = [lines[0]] + [
                    ln for ln in lines[1:]
                    if ln.split(b":", 1)[0].strip().lower() not in hop]
                client.settimeout(None)
                tunnelled = True
                upstream.sendall(b"\r\n".join(lines))
                self._pump(client, upstream)
        except Exception:
            if not tunnelled:  # never write HTTP into an established tunnel
                try:
                    client.sendall(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
                except OSError:
                    pass
        finally:
            try:
                client.close()
            except OSError:
                pass

    @staticmethod
    def _pump(a: socket.socket, b: socket.socket) -> None:
        def forward(src, dst):
            try:
                while True:
                    data = src.recv(65536)
                    if not data:
                        break
                    dst.sendall(data)
            except OSError:
                pass
            finally:
                try:
                    dst.shutdown(socket.SHUT_WR)
                except OSError:
                    pass

        t = threading.Thread(target=forward, args=(a, b), daemon=True)
        t.start()
        forward(b, a)
        t.join(timeout=5)
        b.close()
