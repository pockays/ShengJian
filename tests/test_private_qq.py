import unittest
from threading import Event
from unittest.mock import Mock, patch

import private_qq as qq


class BackgroundTests(unittest.TestCase):
    def setUp(self):
        self.s = s = qq.PrivateSession()
        s.bound = s.sender = "1234567"
        self.friends = [{"user_id": 7654321, "remark": "测试", "nickname": "小明"}]
        self.login = {"user_id": 1234567}
        self.ready = True
        self.receipt = {"message_id": -888}

        def transport(port, path, params=None):
            if port == qq.HEALTH:
                return {"ready": self.ready}
            data = {
                "/get_login_info": self.login,
                "/get_friend_list": self.friends,
                "/send_private_msg": self.receipt,
            }[path]
            return {"status": "ok", "retcode": 0, "data": data}

        s._http = Mock(side_effect=transport)
        self.stop = Event()

    def check(self):
        self.assertEqual(self.s.verify("1234567", "7654321"), "测试")
        self.s._http.reset_mock()

    def send(self):
        self.s.send("1234567", "7654321", "日记", self.stop)

    def test_number(self):
        for key in [
            "0",
            "012345",
            "123",
            "1.01",
            "１１２３４",
            "a1234",
            "1234567890123",
        ]:
            with self.assertRaises(ValueError):
                qq.account(key)

    def test_no_preflight(self):
        with self.assertRaises(RuntimeError):
            self.send()
        self.s._http.assert_not_called()

    def test_not_a_friend(self):
        self.friends.clear()
        with self.assertRaises(RuntimeError):
            self.s.verify("1234567", "7654321")
        self.assertIsNone(self.s.target)

    def test_change_sender(self):
        self.check()
        self.login["user_id"] = 1111111
        with self.assertRaises(RuntimeError):
            self.send()
        self.assertEqual(self.s.sender, "")
        self.assertFalse(
            any(c.args[1] == "/send_private_msg" for c in self.s._http.call_args_list)
        )

    def test_change_friend(self):
        self.check()
        with self.assertRaises(RuntimeError):
            self.s.send("1234567", "1111111", "日记", self.stop)
        self.s._http.assert_not_called()

    def test_stopped(self):
        self.check()
        self.stop.set()
        with self.assertRaises(RuntimeError):
            self.send()
        self.s._http.assert_not_called()

    def test_duplicate_receipt(self):
        self.check()
        self.send()
        with self.assertRaises(RuntimeError):
            self.send()
        self.assertIsNone(self.s.target)

    def test_missing_receipt(self):
        for value in [None, 0, True, "ok"]:
            self.check()
            self.receipt["message_id"] = value
            with self.assertRaises(RuntimeError):
                self.send()
            self.assertIsNone(self.s.target)

    def test_offline(self):
        self.check()
        self.ready = False
        with self.assertRaises(RuntimeError):
            self.send()
        self.assertEqual(self.s.sender, "")
        self.assertIsNone(self.s.target)

    def test_expired(self):
        self.check()
        self.s.deadline = 0
        with self.assertRaises(RuntimeError):
            self.send()
        self.s._http.assert_not_called()

    def test_allowlist_and_response(self):
        with self.assertRaises(ValueError):
            self.s.api("send_group_msg")
        self.s._http.assert_not_called()
        for bad in [
            {"status": "ok"},
            {"status": "failed", "retcode": 0},
            {"status": "ok", "retcode": 1},
        ]:
            self.s._http = Mock(return_value=bad)
            with self.assertRaises(RuntimeError):
                self.s.api("get_login_info")

    def test_foreign_port(self):
        with (
            patch("private_qq.HTTPConnection") as mock,
            patch("private_qq.gateway", return_value=Mock()),
        ):
            s = qq.PrivateSession()
            s.process = Mock()
            with self.assertRaises(RuntimeError):
                s.api("get_login_info")
            mock.return_value.request.assert_not_called()

    def test_does_not_stop_external_service(self):
        with patch("private_qq.cli") as cli:
            self.s.shutdown()
            cli.assert_not_called()

    def test_degraded_message_stops(self):
        self.check()
        self.receipt["degraded"] = ["changed"]
        with self.assertRaisesRegex(RuntimeError, "内容发生变化"):
            self.send()
        self.assertIsNone(self.s.target)

    def test_submit_does_not_poll_history(self):
        self.check()
        self.send()
        self.assertEqual(
            [x.args[1] for x in self.s._http.call_args_list],
            ["/", "/get_login_info", "/send_private_msg"],
        )
        with self.assertRaises(ValueError):
            self.s.api("get_friend_msg_history")
