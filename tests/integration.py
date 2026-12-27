"""Verify recording, splitting and background sending without accessing QQ or system clipboard."""

import sys
import time
from unittest.mock import patch

sys.path.insert(0, ".")
from PySide6.QtTest import QTest

from app import STYLE, Main, QApplication, Qt, icon, read_file

app = QApplication([])
app.setStyle("Fusion")
app.setWindowIcon(icon())
app.setStyleSheet(STYLE)


class FakeStream:
    def __init__(self, **kw):
        self.cb = kw["callback"]

    def start(self):
        samples, rate = read_file("work/zh.wav")
        self.cb(samples.reshape(-1, 1), len(samples), 0, 0)

    def stop(self):
        pass

    def close(self):
        pass


def until(fn):
    for _ in range(3000):
        app.processEvents()
        time.sleep(0.05)
        if fn():
            return
    import faulthandler

    faulthandler.dump_traceback()
    raise AssertionError("timeout")


import tempfile
from pathlib import Path

from app import QLabel, QSettings
from history import History

with (
    tempfile.TemporaryDirectory() as td,
    patch("app.QSettings", lambda *a: QSettings(td + "/test.ini", QSettings.IniFormat)),
    patch("app.History", lambda: History(Path(td) / "records.dat")),
    patch("app.sd.InputStream", FakeStream),
    patch("app.sd.query_devices", return_value={"default_samplerate": 16000}),
):
    w = Main()
    assert not hasattr(w, "mode") and not w.session.alive()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.show()
    QTest.qWait(200)
    assert not w.send.isEnabled()
    alerts = []
    w.warn = alerts.append
    w.rec.click()
    assert w.stream and not w.login.isEnabled()
    w.rec.click()
    until(lambda: w.job is None)
    assert "时间" in w.editor.toPlainText(), alerts
    w.editor.setPlainText(
        "嗯……整理书架，看书，整理书架，休息一下，看视频，和朋友散步，吃晚饭。"
    )
    w.split.click()
    QTest.qWait(300)
    w.grab().save("work/ui36.png")
    assert not w.session.alive()
    w.resize(860, 650)
    w.to.setCurrentText("123456789012")
    QTest.qWait(300)
    w.grab().save("work/tiny36.png")
    assert w.to.lineEdit().geometry().right() < w.to.width() - 24
    session = w.session
    session.alive = lambda: bool(session.sender)

    def login():
        session.sender = "1234567"
        return session.sender

    session.login = login
    w.setup_qq = lambda: w.launch(
        lambda cb: session.login(), lambda task: w.refresh_session()
    )
    w.login.click()
    until(lambda: w.job is None)
    assert "1234567" in w.identity.text()
    w.watch.stop()
    w.to.setCurrentText("9999999")
    w.editor.setPlainText("三\n三\n一")
    sent = []
    session.status = lambda: session.sender

    def api(action, **kw):
        if action == "get_friend_list":
            return [{"user_id": 9999999, "remark": "测试"}]
        assert action == "send_private_msg"
        sent.append(kw)
        return {"message_id": [150, 151, 151, 152, 153][len(sent) - 1]}

    session.api = api
    QTest.qWait(250)
    w.send.click()
    until(lambda: w.job is None)
    assert len(alerts) == 1 and w.editor.toPlainText() == "一", alerts
    assert [m["message"][0]["data"]["text"] for m in sent] == ["三", "三", "一"]
    assert len(w.history.recent("1234567", "9999999")) == 2
    w.editor.setPlainText("傍晚去公园散步\n拍到了晚霞")
    QTest.qWait(250)
    w.send.click()
    until(lambda: w.job is None)
    assert w.editor.toPlainText() == "" and not w.send.isEnabled()
    assert len(sent) == 5 and all(m["user_id"] == 9999999 for m in sent)
    w.editor.setPlainText("明天也要早点出门")
    QTest.qWait(350)
    assert len(w.scroll.widget().findChildren(QLabel, "pastBubble")) == 4
    assert len(w.scroll.widget().findChildren(QLabel, "bubble")) == 1
    w.grab().save("work/preview-small.png")
    w.resize(1030, 795)
    QTest.qWait(250)
    w.grab().save("work/preview.png")
    w.to.setCurrentText("8765432")
    QTest.qWait(250)
    assert not w.scroll.widget().findChildren(QLabel, "pastBubble")
    assert w.editor.toPlainText() == "明天也要早点出门"
    w.editor.clear()
    w.close()
    print(
        "Speech, draft-only send, partial failure, isolated history and preview passed"
    )
