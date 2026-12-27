"""Local fake HTTP server. No live QQ calls."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import Mock, patch

import private_qq as qq
from diary import dispatch


class PrivateTransportTests(TestCase):
    def test_framing_and_order(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, body, self.headers.get("Authorization")))
                data = {
                    "/get_login_info": {"user_id": 1234567},
                    "/get_friend_list": [{"user_id": "7654321", "nickname": "好友"}],
                    "/send_private_msg": {"message_id": len(requests)},
                }[self.path]
                if len(requests) == 8:
                    self.close_connection = True
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(
                    json.dumps({"retcode": 0, "status": "ok", "data": data}).encode()
                )

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            t = Thread(target=server.serve_forever, daemon=True)
            t.start()
            s = qq.PrivateSession()
            s.process = Mock()
            s.bound = s.sender = "1234567"
            s.token = "fake-local-token"
            stop = Event()
            seen = []
            messages = ["测试[CQ:at,qq=123]", "重复", "重复", "结束"]
            try:
                http = s._http
                s._http = lambda port, *a: (
                    {"ready": True} if port == qq.HEALTH else http(port, *a)
                )
                with (
                    patch.object(qq, "API", server.server_port),
                    patch.object(qq, "gateway", return_value=s.process),
                ):
                    self.assertEqual(s.verify("1234567", "7654321"), "好友")
                    with self.assertRaisesRegex(RuntimeError, "回执"):
                        dispatch(
                            messages,
                            lambda m: s.send("1234567", "7654321", m, stop),
                            stop,
                            seen.append,
                            delay=0,
                        )
                self.assertEqual(seen, [1, 2])
                self.assertIsNone(s.target)
                self.assertEqual(
                    [p for p, b, h in requests],
                    ["/get_login_info", "/get_friend_list"]
                    + ["/get_login_info", "/send_private_msg"] * 3,
                )
                self.assertTrue(
                    all(h == "Bearer fake-local-token" for p, b, h in requests)
                )
                self.assertEqual(
                    [b for p, b, h in requests if p == "/send_private_msg"],
                    [
                        {
                            "user_id": 7654321,
                            "message": [{"type": "text", "data": {"text": m}}],
                        }
                        for m in messages[:3]
                    ],
                )
            finally:
                server.shutdown()
                t.join()
