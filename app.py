import json
import math
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from PySide6.QtCore import (
    QDate,
    QLockFile,
    QSettings,
    QStandardPaths,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPen,
    QPixmap,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

import components
from diary import (
    ROOT,
    arrange,
    dispatch,
    lines,
    read_file,
    transcribe,
)
from history import History
from private_qq import API, POLICY, PrivateSession, account

STYLE = """
QWidget { font: 14px 'Microsoft YaHei UI'; color:#21344a; }
QMainWindow, QDialog, #base {background:#f1f5fa;}
QFrame#panel {background:#ffffff;border:1px solid #dee6ef;border-radius:18px;}
QFrame#record {background:#eef6ff;border:1px solid #d3e7ff;border-radius:13px;}
QLabel#heading {font-size:23px;font-weight:bold;color:#162e49;}
QLabel#h2 {font-size:17px;font-weight:bold;color:#162e49;}
QLabel#muted {color:#62768c;font-size:13px;}
QLabel#small {color:#39678c;font-size:13px;font-weight:600;}
QLabel#tag {color:#137264;font-size:12px;background:#dcf5eb;border-radius:11px;padding:4px 10px;}
QLabel#pastBubble {background:#e3eaf2;color:#43617a;padding:9px 13px;border-radius:12px;font-size:15px;}
QLabel#bubble {font-size:16px;background:#caebff;color:#112b40;border-radius:14px;padding:8px 14px;}
QLabel#badge {font-size:12px;color:#2665b5;background:#e5f1ff;border-radius:11px;padding:3px 10px;}
QLabel#avatar {font-weight:bold;color:white;background:#5883c0;border-radius:16px;}
QPushButton {color:#315678;background:#eff4fa;border:0;border-radius:9px;padding:8px 13px;font-weight:600;}
QPushButton:hover {background:#dfeafb;}
QPushButton:pressed {background:#ccdff8;}
QPushButton#primary {background:#1769df;color:white;padding:11px 20px;}
QPushButton#primary:hover {background:#105ac1;}
QPushButton#danger {background:#d24654;color:white;padding:11px 16px;}
QPushButton#flat {background:transparent;color:#3169a9;padding:6px 8px;}
QPushButton#flat:hover {background:#e7f0fa;}
QPushButton:disabled, QPushButton#primary:disabled, QPushButton#flat:disabled {background:#edf1f6;color:#91a2b5;}
QLineEdit,QComboBox,QPlainTextEdit {border:1px solid #d9e3ef;border-radius:9px;padding:8px 10px;background:white;selection-background-color:#2478e8;}
QComboBox {padding:6px 32px 6px 11px;min-height:23px;}
QComboBox:hover {border-color:#95baf0;}
QComboBox::drop-down {subcontrol-origin:border;subcontrol-position:center right;width:30px;border:none;background:transparent;}
QComboBox::down-arrow {image:none;width:0px;height:0px;border:0px;}
QComboBox QLineEdit {border:0;border-radius:0;padding:0;background:transparent;}
QComboBox QAbstractItemView {border:1px solid #d3e0ee;outline:none;background:white;selection-color:#1453aa;selection-background-color:#e9f3ff;padding:4px;}
QComboBox QAbstractItemView::item {min-height:30px;padding-left:6px;}
QPlainTextEdit {font-size:16px;padding:12px;}
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus {border-color:#5395f5;}
QScrollArea,#preview {background:#f6f8fb;border:none;border-radius:12px;}
QScrollBar:vertical {width:7px;background:transparent;}
QScrollBar::handle:vertical {background:#c5d4e7;border-radius:3px;min-height:30px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QMessageBox {background:white;}
QToolTip {background:white;color:#21344a;border:1px solid #b5c9df;}
"""


def label(s, style=""):
    a = QLabel(s)
    a.setTextFormat(Qt.PlainText)
    a.setObjectName(style)
    return a


def button(s, style, fn):
    b = QPushButton(s)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(fn)
    b.setAutoDefault(False)
    return b


def row(parent, *items):
    r = QHBoxLayout()
    r.setSpacing(8)
    for i in items:
        if i is None:
            r.addStretch()
        elif isinstance(i, tuple):
            r.addWidget(*i)
        else:
            r.addWidget(i)
    parent.addLayout(r)
    return r


def panel(kind="panel", padding=20):
    f = QFrame()
    f.setObjectName(kind)
    v = QVBoxLayout(f)
    v.setContentsMargins(padding, padding, padding, padding)
    v.setSpacing(13)
    return f, v


def icon():
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#1868de"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(3, 3, 122, 122, 34, 34)
    p.setPen(QPen(QColor("#ffffff"), 9, Qt.SolidLine, Qt.RoundCap))
    for i, h in enumerate([10, 26, 50, 28, 62, 36, 14]):
        p.drawLine(22 + i * 14, 63 - h // 2, 22 + i * 14, 63 + h // 2)
    p.end()
    return QIcon(pix)


class Choice(QComboBox):
    """Paint the same centered chevron on editable and fixed choices at any DPI."""

    def __init__(self, placeholder=None):
        super().__init__()
        self.setMaxVisibleItems(9)
        if placeholder:
            self.setEditable(True)
            self.setInsertPolicy(QComboBox.NoInsert)
            self.setCompleter(None)
            self.lineEdit().setPlaceholderText(placeholder)
            self.setMinimumWidth(150)
            self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(
            QPen(
                QColor("#50729a" if self.isEnabled() else "#adbac9"),
                1.7,
                Qt.SolidLine,
                Qt.RoundCap,
                Qt.RoundJoin,
            )
        )
        x, y = self.width() - 17, self.height() // 2
        p.drawLine(x - 4, y - 2, x, y + 2)
        p.drawLine(x, y + 2, x + 4, y - 2)
        p.end()

    def wheelEvent(self, event):
        if self.view().isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()


class Meter(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(70, 36)
        self.level = 0

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(
            QPen(
                QColor("#4083e7" if not self.level else "#e0545c"),
                3,
                Qt.SolidLine,
                Qt.RoundCap,
            )
        )
        for i in range(self.width() // 6):
            h = (3 + abs(math.sin(i * 0.42)) * 6 + 4 * math.sin(i * 2.5)) * (
                1 + self.level
            )
            h = min(32, max(h, 2))
            p.drawLine(
                3 + i * 6,
                round((self.height() - h) / 2),
                3 + i * 6,
                round((self.height() + h) / 2),
            )


class Task(QThread):
    update = Signal(object)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.error = ""
        self.value = None

    def run(self):
        try:
            self.value = self.fn(self.update.emit)
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
        finally:
            self.fn = None


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("声笺  ·  QQ 语音日记  3.7.1")
        self.resize(1030, 795)
        self.setMinimumSize(860, 650)
        self.job = None
        self.download_cancel = None
        self.exit_after_cancel = False
        self.stream = None
        self.sent = 0
        self.history = History()
        self.last_run = []
        self.seen_at = None
        self.phase_timer = QTimer(self)
        self.phase_timer.setInterval(500)
        self.phase_timer.timeout.connect(self.show_phase)
        self.undo_text = ""
        self.stop = threading.Event()
        self.sending = False
        self.settings = QSettings("ShengJian", "VoiceDiary")
        self.people = self.settings.value("recipients", "").split()
        self.profiles = json.loads(self.settings.value("profilesV2", "{}"))
        # Keep recipient lists from earlier versions, without their delivery settings.
        self.profiles = {
            number: {k: v for k, v in profile.items() if k in ("recipients", "last")}
            for number, profile in self.profiles.items()
        }
        central = QWidget()
        central.setObjectName("base")
        self.setCentralWidget(central)
        body = QVBoxLayout(central)
        body.setContentsMargins(24, 17, 24, 16)
        body.setSpacing(15)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(42, 42))
        row(
            body,
            logo,
            label("声笺", "heading"),
            label("  QQ 语音日记", "muted"),
            None,
            label(QDate.currentDate().toString("yyyy 年 M 月 d 日   "), "muted"),
            label("●  本地识别   Qwen3-ASR-1.7B", "tag"),
        )
        middle = QHBoxLayout()
        middle.setSpacing(16)
        body.addLayout(middle, 1)
        left, l = panel()
        right, r = panel()
        middle.addWidget(left, 11)
        middle.addWidget(right, 10)
        self.imp = button("导入音频", "flat", self.load_file)
        row(l, label("今天做了什么？", "h2"), None, self.imp)
        record, rv = panel("record", 13)
        self.rec = button("开始录音", "primary", self.record)
        self.duration = label("00:00", "small")
        self.wave = Meter()
        row(rv, self.rec, (self.wave, 1), self.duration)
        l.addWidget(record)
        self.split = button("智能分句", "", self.organize)
        self.undo = button("恢复原文", "flat", self.revert)
        self.undo.setEnabled(False)
        row(l, label("日记草稿", "h2"), None, self.undo, self.split)
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText(
            "按下「开始录音」，说完一件事稍作停顿。\n\n也可以粘贴文字，点「智能分句」。\n换行会生成一条新消息。"
        )
        self.editor.setTabChangesFocus(True)
        l.addWidget(self.editor, 1)
        self.save = button("导出文本", "flat", self.export)
        self.clear = button("清空", "flat", self.clear_text)
        row(l, label("每行一条，可直接编辑", "muted"), None, self.save, self.clear)
        self.count = label("0 条", "badge")
        self.copy = button("复制草稿", "flat", self.copy_text)
        self.forget = button("清历史", "flat", self.clear_history)
        self.forget.setToolTip("仅清除此好友在声笺中的本地提交记录")
        row(r, label("消息预览", "h2"), self.count, None, self.forget, self.copy)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        r.addWidget(self.scroll, 1)
        r.setSpacing(9)
        self.session = PrivateSession()
        self.watch = QTimer(self)
        self.watch.setInterval(2400)
        self.watch.timeout.connect(self.probe_account)
        self.login = button("连接 QQ", "", self.login_qq)
        self.identity = label("", "small")
        row(r, label("后台私聊", "h2"), None, self.identity, self.login)
        self.direct = QWidget()
        direct = QHBoxLayout(self.direct)
        direct.setContentsMargins(0, 0, 0, 0)
        self.to = Choice("输入或选择好友 QQ 号")
        direct.addWidget(label("收信人", "small"))
        direct.addWidget(self.to, 1)
        r.addWidget(self.direct)
        self.hint = label("", "muted")
        self.hint.setWordWrap(True)
        r.addWidget(self.hint)
        self.refresh_session()
        self.send = button("发送草稿", "primary", self.prepare)
        self.send.setMinimumHeight(45)
        r.addWidget(self.send)
        self.status = label("准备就绪   ·   录音仅在本机处理，不自动保存。", "muted")
        self.status.setWordWrap(True)
        self.timing = button("发送时间", "flat", self.show_timing)
        self.timing.hide()
        self.cancel_btn = button("取消下载", "flat", self.cancel_download)
        self.cancel_btn.hide()
        row(body, (self.status, 1), self.cancel_btn, self.timing)
        self.freeze = [
            self.imp,
            self.undo,
            self.split,
            self.save,
            self.clear,
            self.login,
            self.to,
            self.copy,
            self.forget,
            self.timing,
        ]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.render)
        self.editor.textChanged.connect(self.changed)
        self.to.currentTextChanged.connect(self.changed)
        self.render()

    def info(self, text):
        self.status.setText(text)

    def warn(self, text):
        self.info("已暂停   ·   " + text.splitlines()[0][:82])
        QMessageBox.warning(self, "声笺", text)

    def changed(self):
        self.debounce.start(125)

    def clear_history(self):
        sender, peer = self.session.sender, self.to.currentText().strip()
        if not self.history.recent(sender, peer):
            return
        if (
            QMessageBox.question(
                self,
                "清除本地历史",
                "只清除声笺中与这位好友的历史记录。草稿和 QQ 消息不受影响。",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self.history.clear(sender, peer)
            self.render()
            self.info(
                "本地历史已清除。"
                if not self.history.error
                else "仅清除了本次显示，无法更新本地历史文件。"
            )

    def render(self):
        msgs = lines(self.editor.toPlainText())
        past = self.history.recent(self.session.sender, self.to.currentText().strip())
        self.count.setText(f"草稿 {len(msgs)}")
        self.forget.setVisible(bool(past))
        if not self.sending:
            self.send.setText("发送草稿" if self.session.sender else "连接 QQ 后发送")
        self.send.setEnabled(
            (self.sending and not self.stop.is_set())
            or (bool(msgs) and self.job is None and self.stream is None)
        )
        preview, v = panel("preview", 12)
        v.setSpacing(8)
        v.addStretch()
        if not msgs and not past:
            for t, style in [
                ("还没有消息", "h2"),
                ("连接并选择好友后，这里会显示近期提交和草稿", "muted"),
            ]:
                v.addWidget(label(t, style), 0, Qt.AlignCenter)
            v.addStretch()
        if past:
            v.addWidget(label("最近 7 天 · 已提交", "muted"), 0, Qt.AlignCenter)
        previous = ""
        for i, (stamp, m) in enumerate([*past, *[(None, m) for m in msgs]]):
            if stamp is not None:
                when = time.strftime("%m-%d  %H:%M", time.localtime(stamp))
                if when != previous:
                    v.addWidget(label(when, "muted"), 0, Qt.AlignCenter)
                    previous = when
            elif i == len(past):
                v.addWidget(
                    label(f"待发送草稿  ·  {len(msgs)} 条", "badge"), 0, Qt.AlignCenter
                )
            bubble = label(m, "pastBubble" if stamp is not None else "bubble")
            bubble.setWordWrap(True)
            bubble.setTextInteractionFlags(Qt.TextSelectableByMouse)
            bubble.setMaximumWidth(max(185, self.scroll.width() - 130))
            avatar = label("我", "avatar")
            avatar.setFixedSize(32, 32)
            avatar.setAlignment(Qt.AlignCenter)
            rr = row(v, None, bubble, avatar)
            rr.setAlignment(avatar, Qt.AlignTop)
        self.scroll.setWidget(preview)
        QTimer.singleShot(25, self.scroll_bottom)

    def scroll_bottom(self):
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "debounce"):
            self.debounce.start(120)

    def lock(self, busy):
        for w in self.freeze:
            w.setEnabled(not busy)
        self.undo.setEnabled(not busy and bool(self.undo_text))
        self.editor.setReadOnly(busy)
        self.rec.setEnabled(not busy or self.stream is not None)
        self.send.setEnabled(
            self.sending or (not busy and bool(lines(self.editor.toPlainText())))
        )

    def launch(self, fn, done, update=None):
        self.job = Task(fn)
        self.lock(True)
        self.job.update.connect(update or self.info)

        def finish():
            task = self.job
            self.job = None
            self.lock(False)
            done(task)
            task.deleteLater()

        self.job.finished.connect(finish)
        self.job.start()

    def cancel_download(self):
        if self.download_cancel is not None:
            self.download_cancel.set()
            self.cancel_btn.setEnabled(False)
            self.info("正在停止下载，已下载的分块会保留。")

    def install_components(self, fn, done):
        cancel = self.download_cancel = threading.Event()
        self.cancel_btn.setEnabled(True)
        self.cancel_btn.show()

        def work(report):
            try:
                components.DATA.mkdir(parents=True, exist_ok=True)
                fn(report, cancel)
            except PermissionError:
                raise RuntimeError(
                    f"无法写入 {components.DATA}。请把声笺安装到自己有写入权限的目录。"
                ) from None

        def finish(task):
            self.cancel_btn.hide()
            self.download_cancel = None
            if cancel.is_set():
                self.info("下载已停止，下次准备组件时可继续。")
                if self.exit_after_cancel:
                    self.exit_after_cancel = False
                    self.close()
            else:
                done(task)

        self.launch(work, finish, lambda text: None if cancel.is_set() else self.info(text))

    def ensure_asr(self, resume):
        if components.asr_ready():
            return True
        d = QDialog(self)
        d.setWindowTitle("准备本地语音识别")
        d.setFixedWidth(510)
        f = QVBoxLayout(d)
        f.setContentsMargins(24, 22, 24, 22)
        f.setSpacing(14)
        f.addWidget(label("Qwen3-ASR-1.7B", "h2"))
        note = label(
            "首次使用需从 Hugging Face 下载约 4.1 GB 的模型，并从 PyTorch 官网下载运行库。下载完成后可离线转写。音频留在本机。"
            f"\n\n保存位置  {components.DATA}",
            "muted",
        )
        note.setWordWrap(True)
        f.addWidget(note)
        gpu = QCheckBox("启用 NVIDIA 显卡加速（CUDA 12.8，额外下载约 3 GB）")
        f.addWidget(gpu)
        f.addWidget(label("默认使用 CPU。请预留至少 8 GB，显卡版建议 16 GB。", "small"))
        row(
            f,
            None,
            button("取消", "", d.reject),
            button("下载并继续", "primary", d.accept),
        )
        if d.exec():
            accelerated = gpu.isChecked()

            def done(task):
                if task.error:
                    return self.warn(task.error)
                self.info("语音组件已准备好，请再次点击录音或导入音频。")
                if resume:
                    self.load_file()

            self.install_components(
                lambda report, cancel: components.install_asr(accelerated, report, cancel), done
            )
        return False

    def record(self):
        if self.stream is None and not self.ensure_asr(False):
            return
        if self.stream is not None:
            self.timer.stop()
            self.stream.stop()
            self.stream.close()
            self.stream = None
            self.rec.setText("开始录音")
            self.rec.setObjectName("primary")
            self.rec.style().unpolish(self.rec)
            self.rec.style().polish(self.rec)
            self.wave.level = 0
            self.wave.update()
            if not self.chunks:
                self.lock(False)
                return self.warn("没有录到声音。")
            data = np.concatenate(self.chunks)
            self.chunks = []
            self.info("正在整理录音…")
            self.recognize(lambda: (data, self.rate))
            return
        try:
            self.chunks = []
            self.level = 0
            self.rate = int(sd.query_devices(kind="input")["default_samplerate"])

            def receive(indata, n, t, status):
                self.chunks.append(indata[:, 0].copy())
                self.level = min(3, float(np.max(np.abs(indata))) * 9)

            self.stream = sd.InputStream(
                samplerate=self.rate, channels=1, dtype="float32", callback=receive
            )
            self.stream.start()
        except Exception as ex:
            if self.stream is not None:
                self.stream.close()
            self.stream = None
            return self.warn(
                "无法打开系统默认麦克风，请检查设备及录音权限。\n" + str(ex)
            )
        self.rec.setText("停止并识别")
        self.rec.setObjectName("danger")
        self.rec.style().unpolish(self.rec)
        self.rec.style().polish(self.rec)
        self.lock(True)
        self.start = time.monotonic()
        self.tick()
        self.timer.start(90)
        self.info("正在录音   ·   说完一件事，停顿半秒再继续。单次最长 30 分钟。")

    def tick(self):
        sec = int(time.monotonic() - self.start)
        self.duration.setText(f"{sec // 60:02d}:{sec % 60:02d}")
        self.wave.level = self.level
        self.wave.update()
        if sec >= 1800:
            self.record()

    def load_file(self):
        if not self.ensure_asr(True):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "选择音频", "", "音频文件 (*.wav *.flac *.ogg *.mp3)"
        )
        if path:
            self.info("正在读取音频…")
            self.recognize(lambda: read_file(path))

    def replace(self, s):
        c = self.editor.textCursor()
        c.select(QTextCursor.Document)
        c.insertText(s)
        self.editor.setTextCursor(c)

    def recognized(self, previous, raw):
        old = previous.rstrip()
        prefix = (old + "\n") if old else ""
        self.undo_text = prefix + raw
        self.undo.setEnabled(True)
        self.replace(prefix + "\n".join(arrange(raw)))
        self.info("识别完成   ·   已去除停顿词并分句，请核对人名、游戏名和换行。")

    def organize(self):
        s = self.editor.toPlainText()
        if not s.strip():
            return self.info("请先录音或输入日记。")
        x = "\n".join(arrange(s))
        if s != x:
            self.undo_text = s
            self.undo.setEnabled(True)
            self.replace(x)
        self.info(
            "已整理为 " + str(len(lines(x))) + " 条消息   ·   可在左侧手动调整换行。"
        )

    def revert(self):
        self.replace(self.undo_text)
        self.undo_text = ""
        self.undo.setEnabled(False)
        self.info("已恢复整理前的内容。")

    def clear_text(self):
        if (
            self.editor.toPlainText()
            and QMessageBox.question(
                self,
                "清空草稿",
                "确定清空当前日记吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self.last_run = []
            self.timing.hide()
            self.replace("")
            self.undo_text = ""
            self.undo.setEnabled(False)

    def export(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "保存日记",
            "日记-" + QDate.currentDate().toString("yyyy-MM-dd") + ".txt",
            "文本文档 (*.txt)",
        )
        if filename:
            try:
                Path(filename).write_text(
                    self.editor.toPlainText(), encoding="utf-8-sig"
                )
            except OSError as e:
                return self.warn(str(e))
            self.info("日记已保存到 " + filename)

    def copy_text(self):
        if self.editor.toPlainText():
            QApplication.clipboard().setText(self.editor.toPlainText())
            self.info("已复制，换行顺序与预览一致。")

    def recognize(self, loader):
        previous = self.editor.toPlainText()

        def run(progress):
            data, rate = loader()
            return transcribe(data, rate, progress)

        def done(task):
            if task.error:
                return self.warn(task.error)
            self.recognized(previous, task.value)

        self.info("正在处理录音…")
        self.launch(run, done)

    def refresh_session(self):
        if not self.session.alive():
            self.session.close()
        sender = self.session.sender
        self.identity.setText("发信人   " + (sender or "未连接"))
        active = self.session.alive()
        self.login.setText("断开连接" if active else "连接 QQ")
        self.hint.setText(
            "点击即发，只发送左侧草稿。灰色气泡为本机提交记录。"
            if sender
            else "等待电脑 QQ 登录。请保持 QQ 在线，声笺会自动检查。"
            if active
            else "请先登录电脑 QQ。第三方 NeroNet 会在本机缓存消息，使用有账号受限风险。"
        )
        if sender != getattr(self, "shown_sender", None):
            prev = (
                self.to.currentText().strip()
                if not getattr(self, "shown_sender", "")
                else ""
            )
            self.shown_sender = sender
            self.to.clear()
            profile = self.profiles.get(sender, {})
            numbers = (
                profile.get("recipients", [])
                if sender
                else list(
                    dict.fromkeys(
                        self.people
                        + [
                            n
                            for v in self.profiles.values()
                            for n in v.get("recipients", [])
                        ]
                    )
                )
            )
            self.to.addItems(numbers)
            self.to.setCurrentText(prev or profile.get("last", ""))
            if hasattr(self, "debounce"):
                self.render()

    def probe_account(self):
        if self.job or self.stream or self.sending or QApplication.activeModalWidget():
            return
        if not self.session.alive():
            self.watch.stop()
            self.refresh_session()
            self.info("后台连接已断开，请重新连接。")
            return
        previous = self.session.sender

        def done(task):
            self.refresh_session()
            if task.error:
                self.watch.stop()
                self.info(task.error)
            elif task.value:
                self.watch.setInterval(15000)
                if task.value != previous:
                    self.info("已连接后台 QQ，请核对发信人和收信人。")
            elif previous:
                self.watch.setInterval(2400)
                self.info("请重新登录电脑 QQ，声笺会自动检查。")

        self.launch(lambda cb: self.session.status(), done)

    def setup_qq(self):
        d = QDialog(self)
        d.setWindowTitle("准备后台私聊")
        d.setFixedWidth(510)
        f = QVBoxLayout(d)
        f.setContentsMargins(24, 22, 24, 22)
        f.setSpacing(14)
        f.addWidget(label("连接已登录的电脑 QQ", "h2"))
        note = label(
            "仅限个人非商业使用。将从官方发布页下载 Node.js 和 NeroNet 2.3.3。NeroNet 是非腾讯组件，可接触好友及消息，会在本机缓存记录，可能导致账号受限。仅在电脑 QQ 登录自己的一个账号后继续。"
            f"\n\n保存位置  {components.DATA}",
            "muted",
        )
        note.setWordWrap(True)
        f.addWidget(note)
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        for title, page in [
            ("查看许可", "LICENSE.zh-CN.md"),
            ("查看使用须知与隐私说明", "PRIVACY.md"),
        ]:
            url = "https://github.com/RinkaSK/NeroNet/blob/v2.3.3/" + page
            f.addWidget(
                button(
                    title,
                    "flat",
                    lambda checked=False, url=url: QDesktopServices.openUrl(QUrl(url)),
                )
            )
        edit = QLineEdit()
        edit.setPlaceholderText("发信人 QQ 号（自己的账号）")
        edit.setMaxLength(12)
        f.addWidget(edit)
        agree = QCheckBox("我已了解风险并同意使用上述第三方组件")
        f.addWidget(agree)
        go = button("准备并连接", "primary", d.accept)
        go.setEnabled(False)
        agree.toggled.connect(go.setEnabled)
        row(f, None, button("取消", "", d.reject), go)
        if not d.exec() or not agree.isChecked():
            return
        uid = edit.text().strip()
        try:
            account(uid, "发信人")
        except ValueError as exc:
            return self.warn(str(exc))

        def done(task):
            if task.error:
                return self.warn(task.error)
            self.login_qq()

        self.install_components(
            lambda report, cancel: components.install_qq(uid, POLICY, API, report, cancel), done
        )

    def login_qq(self):
        if self.job or self.stream:
            return
        self.watch.stop()
        disconnect = self.session.alive()
        if not disconnect and (
            not components.NODE.is_file()
            or not (components.SERVICE / "app/index.mjs").is_file()
            or not list((components.SERVICE / "data/config").glob("onebot_*.json"))
        ):
            return self.setup_qq()
        self.info("正在断开连接…" if disconnect else "正在连接电脑 QQ，请稍候…")

        def done(task):
            self.refresh_session()
            if task.error:
                return self.warn(task.error)
            if disconnect:
                return self.info("声笺已断开连接，电脑 QQ 可继续使用。")
            self.watch.start(15000 if task.value else 2400)
            if task.value:
                self.info("已连接，请核对发信人并填写好友 QQ 号。")
            else:
                self.info(
                    "等待电脑 QQ 就绪。若长时间未连接，请查看使用说明中的后台管理步骤。"
                )

        self.launch(
            lambda cb: self.session.shutdown() if disconnect else self.session.login(),
            done,
        )

    def remember(self):
        sender, number = self.sender_number, self.number
        profile = self.profiles.setdefault(sender, {})
        profile["last"] = number
        profile["recipients"] = [number] + [
            n for n in profile.get("recipients", []) if n != number
        ]
        self.settings.setValue("profilesV2", json.dumps(self.profiles))
        self.settings.sync()
        if self.to.findText(number) < 0:
            self.to.addItem(number)

    def prepare(self):
        if self.sending:
            self.stop.set()
            self.send.setEnabled(False)
            self.info("已请求停止，正在核对当前消息。")
            return
        if self.job or self.stream:
            return
        self.msgs = lines(self.editor.toPlainText())
        if not self.msgs:
            return
        if any(len(m) > 500 for m in self.msgs):
            return self.warn("有一条消息超过 500 字，请先手动换行。")
        self.refresh_session()
        self.sender_number = self.session.sender
        if not self.sender_number:
            return self.login_qq()
        self.number = self.to.currentText().strip()
        try:
            account(self.number)
        except ValueError as e:
            return self.warn(str(e))
        self.phase("核对发信账号和好友")
        check_start = time.monotonic()

        def ready(task):
            self.phase_timer.stop()
            self.check_elapsed = time.monotonic() - check_start
            if task.error:
                self.refresh_session()
                return self.warn(task.error)
            self.begin_batch()

        self.launch(
            lambda cb: self.session.verify(self.sender_number, self.number), ready
        )

    def begin_batch(self):
        if (
            self.sender_number != self.session.sender
            or self.number != self.to.currentText().strip()
            or self.msgs != lines(self.editor.toPlainText())
        ):
            return self.warn("账号、好友或草稿已变化，未提交。")
        self.remember()
        self.last_run = []
        self.last_check = self.check_elapsed
        self.seen_at = None
        self.timing.hide()
        self.batch_start = time.monotonic()
        self.sent = 0
        self.attempted = 0
        self.sending = True
        self.watch.stop()
        self.stop.clear()
        self.send.setText("停止发送")
        self.send.setObjectName("danger")
        self.send.style().unpolish(self.send)
        self.send.style().polish(self.send)
        self.phase("核对发信人", 1)

        def work(report):
            def mark(kind, index):
                report((kind, index, time.monotonic(), time.strftime("%H:%M:%S")))

            def submit(m):
                index = self.attempted + 1

                def on_submit():
                    self.attempted = index
                    mark("submit", index)

                mark("check", index)
                self.session.send(
                    self.sender_number,
                    self.number,
                    m,
                    self.stop,
                    on_submit=on_submit,
                    on_receipt=lambda: mark("receipt", index),
                )

            dispatch(self.msgs, submit, self.stop, lambda n: None)

        self.launch(work, self.finished_send, self.progress)

    def phase(self, title, index=0):
        self.phase_title = (
            f"第 {index} / {len(self.msgs)} 条   ·   " if index else ""
        ) + title
        self.phase_start = time.monotonic()
        self.phase_timer.start()
        self.show_phase()

    def show_phase(self):
        if self.sending and self.stop.is_set():
            self.info("正在停止，已提交的消息仍可能稍后出现。")
            return
        elapsed = int(time.monotonic() - self.phase_start)
        self.info(
            self.phase_title
            + f"   ·   {elapsed} 秒"
            + ("   ·   请勿重复点击" if elapsed >= 3 else "")
        )

    def progress(self, event):
        kind, index, at, clock = event
        if kind == "check":
            self.last_run.append({})
        self.last_run[-1][kind] = (at, clock)
        if kind == "receipt":
            self.sent = index
            self.history.add(self.sender_number, self.number, self.msgs[index - 1])
            self.undo_text = ""
            self.editor.setPlainText("\n".join(self.msgs[index:]))
            self.render()
        titles = {
            "check": "核对发信人",
            "submit": "等待后台返回消息编号",
            "receipt": f"{clock} 已提交",
        }
        self.phase(titles[kind], index)

    def timing_text(self):
        result = [
            f"发送前核对账号和好友   {self.last_check:.2f} 秒",
            f"提交阶段总用时   {self.batch_elapsed:.2f} 秒（含逐条间隔）",
            "",
        ]
        names = {
            "check": "开始核对发信人",
            "submit": "请求发送",
            "receipt": "后台返回消息编号",
        }
        for i, item in enumerate(self.last_run, 1):
            result.append(f"第 {i} 条")
            previous = None
            for key, (at, clock) in item.items():
                delta = "" if previous is None else f"   +{at - previous:.2f} 秒"
                result.append(f"{clock}   {names[key]}{delta}")
                previous = at
            if "receipt" not in item:
                result.append("本条未取得有效编号")
            result.append("")
        if self.seen_at:
            result.append(f"{self.seen_at[1]}   手动标记在 QQ 看到本批消息")
            result.append(
                f"距最后一条返回编号 {max(0, self.seen_at[0] - self.last_run[-1]['receipt'][0]):.1f} 秒"
            )
        return "\n".join(result)

    def show_timing(self):
        if not self.last_run or self.sending:
            return
        d = QDialog(self)
        d.setWindowTitle("最近一批的发送时间")
        d.resize(540, 430)
        f = QVBoxLayout(d)
        f.setContentsMargins(20, 18, 20, 18)
        f.addWidget(label("发送时间", "h2"))
        note = label(
            "本机时间。后台返回编号后，QQ 可能稍后才显示。手动标记仅记录你看到的时间，不能证明对方收到。",
            "muted",
        )
        note.setWordWrap(True)
        f.addWidget(note)
        view = QPlainTextEdit()
        view.setReadOnly(True)
        view.setPlainText(self.timing_text())
        f.addWidget(view)

        def mark_seen():
            self.seen_at = (time.monotonic(), time.strftime("%H:%M:%S"))
            view.setPlainText(self.timing_text())
            view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())
            seen.hide()

        seen = button("我已在 QQ 看到本批消息", "", mark_seen)
        seen.setVisible(self.seen_at is None and self.batch_verified)
        row(f, seen, None, button("关闭", "primary", d.accept))
        d.exec()

    def finished_send(self, task):
        self.phase_timer.stop()
        self.batch_elapsed = time.monotonic() - self.batch_start
        self.batch_verified = self.sent == len(self.msgs)
        self.timing.setVisible(bool(self.last_run))
        self.sending = False
        if self.session.alive():
            self.watch.start(15000)
        self.refresh_session()
        self.send.setObjectName("primary")
        self.send.style().unpolish(self.send)
        self.send.style().polish(self.send)
        self.undo_text = ""
        self.undo.setEnabled(False)
        self.render()
        note = "（历史仅本次可见，本地写入失败）" if self.history.error else ""
        if self.batch_verified:
            self.info(
                f"已提交 {self.sent} 条   ·   用时 {self.batch_elapsed:.1f} 秒。QQ 本机显示可能延迟。"
                + note
            )
        else:
            self.warn(
                f"已提交 {self.sent} / {len(self.msgs)} 条，其余保留在草稿中。"
                + note
                + "\n"
                + (task.error or "已停止发送。")
                + "\n请核实草稿首条是否已发出，避免重复。"
            )

    def closeEvent(self, e):
        if self.download_cancel is not None:
            e.ignore()
            self.exit_after_cancel = True
            self.cancel_download()
            return
        if self.job or self.stream:
            e.ignore()
            self.info("请先停止录音或发送，并等待当前处理结束。")
        elif (
            self.editor.toPlainText().strip()
            and QMessageBox.question(
                self,
                "关闭声笺",
                "草稿不会自动保存。确定退出吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            e.ignore()
        else:
            self.watch.stop()
            try:
                self.session.shutdown()
            except RuntimeError as exc:
                self.warn(str(exc) + "\n后台可能仍在运行。请查看使用说明中的停止方法。")
            e.accept()


if __name__ == "__main__":
    os.chdir(ROOT)
    app = QApplication(sys.argv)
    app.setWindowIcon(icon())
    lock = QLockFile(
        str(
            Path(QStandardPaths.writableLocation(QStandardPaths.TempLocation))
            / "ShengJianDiary.lock"
        )
    )
    if not (len(sys.argv) == 4 and sys.argv[1] == "--self-test") and not lock.tryLock(
        50
    ):
        QMessageBox.information(
            None, "声笺", "声笺已在运行。若已打开旧版，请先保存草稿并退出旧版。"
        )
        sys.exit()
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    if len(sys.argv) == 4 and sys.argv[1] == "--self-test":
        import traceback

        report = Path(sys.argv[3])
        try:
            win = Main()
            data, rate = read_file(sys.argv[2])
            from qwen_local import recognizer

            t = transcribe(data, rate)
            assert t
            assert (
                not hasattr(win, "retry")
                and not hasattr(win, "engine")
                and not hasattr(win, "words")
            )
            win.editor.setPlainText(t)
            win.organize()
            win.render()
            assert len(sd.query_devices()) > 0
            assert not hasattr(win, "mode") and not win.session.alive()
            assert not win.login.isHidden()
            assert components.asr_ready()
            report.write_text("OK " + recognizer.device + " " + t, encoding="utf-8")
        except BaseException:
            report.write_text(traceback.format_exc(), encoding="utf-8")
        sys.exit()
    win = Main()
    win.show()
    sys.exit(app.exec())
