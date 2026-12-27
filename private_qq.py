"""Private text messages via this installation's local NeroNet HTTP endpoint."""

import json
import re
import subprocess
import time
from http.client import HTTPConnection, HTTPException
from pathlib import Path

import psutil

from components import NODE, SERVICE

HELPER = SERVICE / "app/index.mjs"
HOST = "127.0.0.1"
API, HEALTH, MANAGEMENT = 23866, 5100, 5099
LOGIN_URL = f"http://{HOST}:{MANAGEMENT}/"
POLICY = {
    "allow": {
        "get_login_info": {"params": "none"},
        "get_friend_list": {"params": "none"},
        "send_private_msg": {"textOnly": True},
    }
}
CONFIG_ERROR = "请检查声笺专用 NeroNet 的私聊配置。为保护账号，本次未连接。"
LOST = "本机 NeroNet 连接已变化，请重新连接并核对发信人。"
UNCERTAIN = "未取得有效的发送回执，请先在 QQ 核对最后一条。"


def account(number, who="收信人"):
    if not isinstance(number, str) or not re.fullmatch(r"[1-9][0-9]{4,11}", number):
        raise ValueError(f"请填写 5 到 12 位数字的{who} QQ 号。")
    return int(number)


def settings():
    try:
        (file,) = (SERVICE / "data/config").glob("onebot_*.json")
        uid = file.stem.removeprefix("onebot_")
        account(uid, "发信人")
        config = json.loads(file.read_text("utf-8-sig"))
        network = config["networks"]
        (node,) = network["httpServers"]
        token = node["accessToken"]
        if (
            node["host"] != HOST
            or node["port"] != API
            or node.get("path", "/") != "/"
            or not re.fullmatch(r"[-_a-zA-Z0-9]{32,128}", token)
            or node.get("enableWebSocket")
            or node.get("actionPolicy")
            not in (
                POLICY,
                {"allow": {**POLICY["allow"], "get_friend_msg_history": {}}},
            )
            or any(network.get(k) for k in ("wsServers", "httpClients", "wsClients"))
            or config["statusCommand"]["enabled"] is not False
        ):
            raise ValueError
        return uid, token
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        raise RuntimeError(CONFIG_ERROR) from None


def gateway():
    """Never send a diary or an access token to a different local listener."""
    ports = {}
    try:
        for c in psutil.net_connections("tcp"):
            if c.status != psutil.CONN_LISTEN or c.laddr.port not in (
                API,
                HEALTH,
                MANAGEMENT,
            ):
                continue
            if c.laddr.ip != HOST or c.laddr.port in ports or not c.pid:
                raise RuntimeError(LOST)
            ports[c.laddr.port] = c.pid
        if not ports:
            return None
        p = psutil.Process(next(iter(ports.values())))
        args = p.cmdline()
        if (
            len(set(ports.values())) != 1
            or Path(p.exe()) != NODE
            or len(args) < 3
            or Path(args[1]) != HELPER
            or args[2] != "gateway"
            or Path(p.cwd()) != SERVICE / "data"
        ):
            raise RuntimeError("本机端口被其他程序占用，请检查 5099、5100 和 23866。")
        return p
    except (OSError, psutil.Error):
        raise RuntimeError(LOST) from None


def cli(action):
    if not (NODE.is_file() and HELPER.is_file()):
        raise RuntimeError("找不到本机 NeroNet 或 Node.js，请检查安装位置。")
    try:
        result = subprocess.run(
            [str(NODE), str(HELPER), action],
            cwd=SERVICE,
            timeout=65,
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError(
            "NeroNet 操作未完成，请查看使用说明中的后台管理步骤。"
        ) from None
    if result.returncode:
        raise RuntimeError("NeroNet 未能正常启动或停止，请检查电脑 QQ 和后台状态。")


class PrivateSession:
    def __init__(self):
        self.owner = None
        self.close()

    def alive(self):
        return bool(self.process and self.process.is_running())

    def close(self):
        self.process = None
        self.bound = self.sender = self.token = ""
        self.target = None
        self.receipts = set()

    def shutdown(self):
        self.close()
        if self.owner and self.owner.is_running() and gateway() == self.owner:
            cli("stop")
        self.owner = None

    def login(self):
        self.close()
        uid, token = settings()
        proc = gateway()
        if not proc:
            cli("start")
            proc = gateway()
            self.owner = proc
        if not proc:
            raise RuntimeError(LOST)
        self.process, self.bound, self.token = proc, uid, token
        return self.status()

    def _http(self, port, path, params=None):
        c = HTTPConnection(HOST, port, timeout=30 if path == "/send_private_msg" else 8)
        try:
            c.connect()
            if not self.alive() or gateway() != self.process:
                raise RuntimeError(LOST)
            if port == HEALTH:
                c.request("GET", "/", headers={"Accept": "application/json"})
            else:
                c.request(
                    "POST",
                    path,
                    json.dumps(params, ensure_ascii=False).encode("utf-8"),
                    {
                        "Authorization": "Bearer " + self.token,
                        "Content-Type": "application/json",
                    },
                )
            r = c.getresponse()
            if port == HEALTH and r.status == 503:
                return {"ready": False}
            if r.status in (401, 403):
                raise RuntimeError(CONFIG_ERROR)
            if r.status != 200:
                raise RuntimeError("NeroNet 暂不可用，请检查电脑 QQ 和后台状态。")
            data = json.loads(r.read(16 * 1024 * 1024))
            if not isinstance(data, dict):
                raise ValueError
            return data
        except (OSError, HTTPException, ValueError):
            raise RuntimeError(
                "未能获取 NeroNet 的有效响应，请检查电脑 QQ 和后台状态。"
            ) from None
        finally:
            c.close()

    def api(self, action, **params):
        if action not in POLICY["allow"]:
            raise ValueError("此接口不在声笺的私聊权限范围内。")
        obj = self._http(API, "/" + action, params)
        if (
            obj.get("status") != "ok"
            or type(obj.get("retcode")) is not int
            or obj["retcode"] != 0
        ):
            code = obj.get("retcode")
            hint = re.search(
                r"\bNERONET_[A-Z_]{2,55}\b",
                str(obj.get("wording", "")) + " " + str(obj.get("message", "")),
            )
            details = str(code) if type(code) is int else "响应异常"
            if hint:
                details += " " + hint[0]
            raise RuntimeError(f"NeroNet {action} 请求失败（{details}）。")
        return obj.get("data")

    def status(self):
        try:
            if self._http(HEALTH, "/").get("ready") is not True:
                self.target = None
                self.sender = ""
                return ""
            data = self.api("get_login_info")
            if (
                not isinstance(data, dict)
                or not self.bound
                or str(data.get("user_id")) != self.bound
            ):
                raise RuntimeError(LOST)
            self.sender = self.bound
            return self.sender
        except RuntimeError:
            self.close()
            raise

    def verify(self, sender, number):
        self.target = None
        account(sender, "发信人")
        account(number)
        if sender != self.sender or self.status() != sender:
            raise RuntimeError(LOST)
        friends = self.api("get_friend_list")
        if not isinstance(friends, list):
            raise RuntimeError("获取好友列表失败，请检查电脑 QQ 的登录状态。")
        for f in friends:
            if isinstance(f, dict) and str(f.get("user_id")) == number:
                name = str(f.get("remark") or f.get("nickname") or "").strip()
                if name:
                    self.target = (sender, number)
                    self.deadline = time.monotonic() + 180
                    self.receipts.clear()
                    return " ".join(name.split())
        raise RuntimeError("未找到可核对的好友，请检查收信人 QQ 号。")

    def send(self, sender, number, text, stop, *, on_submit=None, on_receipt=None):
        if (
            self.target != (sender, number)
            or self.sender != sender
            or time.monotonic() > self.deadline
        ):
            raise RuntimeError("发信人或好友已变化，或确认已过期，请重新核对。")
        self.target = None
        if not text.strip() or len(text) > 500:
            raise ValueError("每条消息应为 1 到 500 个字。")
        if stop.is_set() or self.status() != sender or stop.is_set():
            raise RuntimeError("已停止发送，请核对当前账号。")
        if on_submit:
            on_submit()
        try:
            data = self.api(
                "send_private_msg",
                user_id=account(number),
                message=[{"type": "text", "data": {"text": text}}],
            )
        except RuntimeError as exc:
            raise RuntimeError(f"{UNCERTAIN} {exc}") from None
        if isinstance(data, dict) and data.get("degraded"):
            raise RuntimeError("后台报告消息内容发生变化，已暂停。请核对收信情况。")
        mid = data.get("message_id") if isinstance(data, dict) else None
        if type(mid) is not int or not mid or mid in self.receipts:
            raise RuntimeError(UNCERTAIN)
        self.receipts.add(mid)
        if on_receipt:
            on_receipt()
        self.target = (sender, number)
        self.deadline = time.monotonic() + 180
