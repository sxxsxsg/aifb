"""Bridge test with a local fake SOCKS5 upstream + local HTTP target."""
import socket
import threading
import urllib.request

from aifb.sandbox.proxy import ProxyBridge, _recv_exact


def _fake_socks5():
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    port = srv.getsockname()[1]

    def handle(c):
        try:
            ver, n = _recv_exact(c, 2)
            _recv_exact(c, n)
            c.sendall(b"\x05\x00")
            ver, cmd, _, atyp = _recv_exact(c, 4)
            if atyp == 3:
                host = _recv_exact(c, _recv_exact(c, 1)[0]).decode()
            else:
                host = socket.inet_ntoa(_recv_exact(c, 4))
            dport = int.from_bytes(_recv_exact(c, 2), "big")
            upstream = socket.create_connection((host, dport), timeout=5)
            c.sendall(b"\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00")
            def fwd(a, b):
                try:
                    while True:
                        d = a.recv(65536)
                        if not d:
                            break
                        b.sendall(d)
                except OSError:
                    pass
            threading.Thread(target=fwd, args=(c, upstream), daemon=True).start()
            fwd(upstream, c)
        except Exception:
            pass
        finally:
            c.close()

    def serve():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return
            threading.Thread(target=handle, args=(c,), daemon=True).start()

    threading.Thread(target=serve, daemon=True).start()
    return srv, port


def test_bridge_http_forward():
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = b"hello-bridge"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    target = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=target.serve_forever, daemon=True).start()
    socks_srv, socks_port = _fake_socks5()
    bridge = ProxyBridge("127.0.0.1", socks_port).start()
    try:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": bridge.url}))
        with opener.open(f"http://127.0.0.1:{target.server_port}/x",
                         timeout=10) as r:
            assert r.read() == b"hello-bridge"
    finally:
        bridge.stop()
        socks_srv.close()
        target.shutdown()
