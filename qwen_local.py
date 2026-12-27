"""One local worker per app. Audio and transcripts stay in anonymous pipes."""

import atexit
import json
import os
import struct
import subprocess
import threading

from components import MODEL, PORTABLE, TORCH

WEIGHTS_SIZE = 4076193080


def installation(root):
    model = MODEL
    runtime = (PORTABLE or root) / "asr_runtime"
    for filename in (
        "config.json",
        "processor_config.json",
        "tokenizer.json",
        "tokenizer_config.json",
        "generation_config.json",
        "chat_template.jinja",
        "model.safetensors",
    ):
        if not (model / filename).is_file():
            raise RuntimeError(f"本地模型文件缺失，请检查 {model / filename}")
    if (model / "model.safetensors").stat().st_size != WEIGHTS_SIZE:
        raise RuntimeError("Qwen3-ASR-1.7B 权重不完整，请检查模型目录。")
    if not (TORCH / "torch/__init__.py").is_file():
        raise RuntimeError("Qwen3-ASR-1.7B-hf 需要 PyTorch 运行库。")
    for filename in ("python.exe", "reader.py"):
        if not (runtime / filename).is_file():
            raise RuntimeError(f"缺少本地识别运行库，请检查 {runtime / filename}")
    return runtime


class LocalQwen:
    def __init__(self):
        self.proc = None
        self.lock = threading.RLock()
        self.timer = None
        self.device = ""

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if not self.proc:
                return
            proc, self.proc = self.proc, None
            try:
                proc.stdin.close()
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
            finally:
                proc.stdout.close()

    def receive(self):
        proc = self.proc
        killed = threading.Event()

        def abort():
            if proc.poll() is None:
                killed.set()
                proc.kill()

        timeout = threading.Timer(180, abort)
        timeout.daemon = True
        timeout.start()
        try:
            line = proc.stdout.readline(65536)
        finally:
            timeout.cancel()
        if not line:
            if killed.is_set():
                raise RuntimeError("识别超时，请检查显存与内存占用。")
            raise RuntimeError(
                f"本地模型进程已退出（{proc.poll()}），请检查运行库和可用内存。"
            )
        msg = json.loads(line)
        if "error" in msg:
            raise RuntimeError("本机 Qwen3-ASR-1.7B 运行失败\n" + msg["error"])
        self.device = msg["device"]
        return msg

    def start(self, root):
        runtime = installation(root)
        env = {
            k: v for k, v in os.environ.items() if not k.startswith(("_PYI_", "PYTHON"))
        }
        self.proc = subprocess.Popen(
            [
                str(runtime / "python.exe"),
                "-I",
                "-B",
                "-X",
                "utf8",
                str(runtime / "reader.py"),
                str(MODEL),
                str(TORCH),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=runtime,
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.receive()

    def run(self, root, chunks, total, progress):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            try:
                if not self.proc or self.proc.poll() is not None:
                    self.close()
                    progress("正在加载本地 Qwen3-ASR-1.7B…")
                    self.start(root)
                output = []
                for i, samples in enumerate(chunks, 1):
                    device = "显卡" if self.device.startswith("cuda") else "CPU"
                    progress(f"本机{device}识别中   ·   {i} / {total} 段")
                    data = samples.astype("<f4", copy=False).tobytes()
                    self.proc.stdin.write(struct.pack("<I", len(data)))
                    self.proc.stdin.write(data)
                    self.proc.stdin.flush()
                    msg = self.receive()
                    if msg["text"]:
                        output.append(msg["text"])
            except Exception:
                self.close()
                raise
            finally:
                if self.proc:

                    def expire():
                        with self.lock:
                            if self.timer is threading.current_thread():
                                self.close()

                    self.timer = threading.Timer(90, expire)
                    self.timer.daemon = True
                    self.timer.start()
            if not output:
                raise ValueError("没有识别出文字，请重试。")
            return "\n".join(output)


recognizer = LocalQwen()
atexit.register(recognizer.close)
