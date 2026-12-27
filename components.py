"""On-demand dependencies for the Windows distribution. No personal data is packaged."""

import hashlib
import json
from http.client import HTTPException
import secrets
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from diary import ROOT

DATA = ROOT / "components"
MODEL_NAME = "Qwen3-ASR-1.7B-hf"
MODEL = DATA / "models" / MODEL_NAME
TORCH = DATA / "pytorch-2.9.1"
NODE = DATA / "node-v24.15.0-win-x64/node.exe"
SERVICE = DATA / "NeroNet-2.3.3/NeroNet-2.3.3-win-x64"
REVISION = "bcd2b5b7f32b480ab5790554cfa8347f246a14f3"
MODEL_URL = f"https://huggingface.co/Qwen/{MODEL_NAME}/resolve/{REVISION}/"
OFFICIAL = {
    "nero.zip": (
        "https://github.com/RinkaSK/NeroNet/releases/download/v2.3.3/NeroNet-2.3.3-win-x64.zip",
        "823ed588372307929d627cd2579c7a5100f4a50391e0be86754e8d02ea6e64b5",
    ),
    "node.zip": (
        "https://nodejs.org/dist/v24.15.0/node-v24.15.0-win-x64.zip",
        "cc5149eabd53779ce1e7bdc5401643622d0c7e6800ade18928a767e940bb0e62",
    ),
    "cpu.whl": (
        "https://download.pytorch.org/whl/cpu/torch-2.9.1%2Bcpu-cp312-cp312-win_amd64.whl",
        "a4e06b4f441675d26b462123c8a83e77c55f1ec8ebc081203be2db1ea8054add",
    ),
    "cu128.whl": (
        "https://download.pytorch.org/whl/cu128/torch-2.9.1%2Bcu128-cp312-cp312-win_amd64.whl",
        "3a01f0b64c10a82d444d9fd06b3e8c567b1158b76b2764b8f51bfd8f535064b0",
    ),
}


class Cancelled(Exception):
    pass


def checkpoint(cancel):
    if cancel is not None and cancel.is_set():
        raise Cancelled("已取消下载")


def check_file(path, expected, cancel=None):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        digest = hashlib.sha256()
        while block := f.read(4 * 1024 * 1024):
            checkpoint(cancel)
            digest.update(block)
        return digest.hexdigest() == expected


def download(dest, url, checksum, report, cancel=None):
    checkpoint(cancel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if check_file(dest, checksum, cancel):
        return
    part = dest.with_suffix(dest.suffix + ".part")
    for attempt in range(3):
        checkpoint(cancel)
        offset = part.stat().st_size if part.exists() else 0
        report(f"准备下载 {dest.name}…")
        req = urllib.request.Request(
            url, headers={"Range": f"bytes={offset}-"} if offset else {}
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                checkpoint(cancel)
                if not response.url.startswith("https://"):
                    raise RuntimeError("下载地址未使用 HTTPS。")
                if response.status == 200:
                    offset = 0
                elif response.status != 206 or not response.headers.get(
                    "Content-Range", ""
                ).startswith(f"bytes {offset}-"):
                    raise RuntimeError("下载服务器未返回有效的数据范围。")
                total = offset + int(response.headers.get("Content-Length") or "0")
                last = 0
                with part.open("ab" if offset else "wb") as out:
                    while block := response.read1(1024 * 1024):
                        out.write(block)
                        checkpoint(cancel)
                        if time.monotonic() - last > 0.3:
                            last = time.monotonic()
                            report(
                                f"{dest.name}   ·   {out.tell() / 1048576:.1f} MB"
                                + (
                                    f" / {total / 1048576:.1f} MB"
                                    if total > offset
                                    else ""
                                )
                            )
                    if total > offset and total != out.tell():
                        raise OSError("下载不完整")
        except (OSError, HTTPException) as exc:
            checkpoint(cancel)
            if getattr(exc, "code", None) == 416:
                part.unlink(missing_ok=True)
            if attempt == 2:
                raise RuntimeError(
                    f"{dest.name} 下载失败，请检查网络并重试。已下载的分块会保留。"
                ) from None
            if cancel is None:
                time.sleep(1 + attempt)
            else:
                cancel.wait(1 + attempt)
            continue
        report("校验文件   ·   " + dest.name)
        if not check_file(part, checksum, cancel):
            part.unlink(missing_ok=True)
            raise RuntimeError(f"{dest.name} 校验失败，未安装。请重新下载。")
        part.replace(dest)
        return


def unpack(key, target, marker, report, cancel=None):
    checkpoint(cancel)
    if (target / marker).is_file():
        return
    if target.exists():
        raise RuntimeError(f"组件目录不完整，为保护已有数据未覆盖。请检查 {target}")
    source = DATA / "downloads" / key
    download(source, *OFFICIAL[key], report, cancel)
    target.parent.mkdir(parents=True, exist_ok=True)
    report(f"正在解压 {target.name}…")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        with zipfile.ZipFile(source) as z:
            for entry in z.infolist():
                checkpoint(cancel)
                z.extract(entry, tmp)
        checkpoint(cancel)
        stage = Path(tmp) if key.endswith(".whl") else Path(tmp) / target.name
        if not (stage / marker).is_file():
            raise RuntimeError(f"{key} 缺少必要文件。")
        stage.rename(target)
    source.unlink(missing_ok=True)


def asr_ready():
    weights = MODEL / "model.safetensors"
    return (
        (TORCH / "torch/__init__.py").is_file()
        and weights.is_file()
        and weights.stat().st_size == 4076193080
        and all(
            (MODEL / n).is_file()
            for n in (
                "config.json",
                "chat_template.jinja",
                "generation_config.json",
                "processor_config.json",
                "tokenizer_config.json",
                "tokenizer.json",
            )
        )
    )


def install_asr(gpu, report, cancel=None):
    unpack("cu128.whl" if gpu else "cpu.whl", TORCH, "torch/__init__.py", report, cancel)
    manifest = json.loads((ROOT / "model-sha256.json").read_text("utf-8-sig"))
    for filename, digest in manifest.items():
        download(MODEL / filename, MODEL_URL + filename, digest, report, cancel)
    if not asr_ready():
        raise RuntimeError("本地模型不完整，请重新准备语音组件。")


def install_qq(uid, policy, port, report, cancel=None):
    import re

    if not re.fullmatch("[1-9][0-9]{4,11}", uid):
        raise ValueError("请填写你自己的发信 QQ 号。")
    unpack("node.zip", NODE.parent, "node.exe", report, cancel)
    unpack("nero.zip", SERVICE, "app/index.mjs", report, cancel)
    checkpoint(cancel)
    config = SERVICE / "data/config"
    config.mkdir(parents=True, exist_ok=True)
    path = config / f"onebot_{uid}.json"
    if list(config.glob("onebot_*.json")):
        if not path.exists():
            raise RuntimeError("已有其他账号的配置。请使用已绑定的电脑 QQ。")
        return
    server = {
        "name": "shengjian",
        "host": "127.0.0.1",
        "port": port,
        "path": "/",
        "enableWebSocket": False,
        "accessToken": secrets.token_urlsafe(32),
        "messageFormat": "array",
        "reportSelfMessage": False,
        "actionPolicy": policy,
    }
    cfg = {
        "mode": "snapshot",
        "networks": {
            "httpServers": [server],
            "httpClients": [],
            "wsServers": [],
            "wsClients": [],
        },
        "statusCommand": {
            "enabled": False,
            "swallow": True,
            "cooldownSeconds": 5,
            "trigger": "#状态",
        },
        "notifications": {"channelIds": []},
    }
    with path.open("x", encoding="utf-8") as out:
        json.dump(cfg, out, ensure_ascii=False, indent=2)
