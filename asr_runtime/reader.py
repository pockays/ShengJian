"""Private offline Qwen worker. Input is length-prefixed mono float32 at 16 kHz."""

import ctypes
import json
import os
import struct
import sys
from pathlib import Path

# Avoid loading a DLL from the windowed launcher's private PyInstaller directory.
if os.name == "nt":
    ctypes.windll.kernel32.SetDllDirectoryW(None)

MODEL = Path(sys.argv[1])
ROOT = MODEL.parent.parent
sys.path.insert(0, sys.argv[2])
os.environ.update(
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
    HF_HUB_DISABLE_TELEMETRY="1",
    HF_HUB_DISABLE_PROGRESS_BARS="1",
    TOKENIZERS_PARALLELISM="false",
    HF_HOME=str(ROOT / "work" / "hf-local"),
    TRANSFORMERS_VERBOSITY="error",
)
channel = sys.stdout.buffer
sys.stdout = sys.stderr


def reply(**data):
    channel.write(json.dumps(data, ensure_ascii=True).encode("ascii") + b"\n")
    channel.flush()


class Transcriber:
    def __init__(self):
        import torch
        from transformers import AutoModelForMultimodalLM, AutoProcessor

        torch.set_num_threads(min(8, os.cpu_count() or 4))
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(
            str(MODEL), local_files_only=True, trust_remote_code=False
        )
        use_gpu = (
            torch.cuda.is_available() and torch.cuda.mem_get_info()[0] > 5 * 1024**3
        )
        self.model = AutoModelForMultimodalLM.from_pretrained(
            str(MODEL),
            local_files_only=True,
            trust_remote_code=False,
            dtype=torch.bfloat16 if use_gpu else torch.float32,
            use_safetensors=True,
        ).eval()
        if use_gpu:
            try:
                self.model.to("cuda")
            except torch.cuda.OutOfMemoryError:
                self.cpu()
        self.device = str(self.model.device)

    def cpu(self):
        self.model.to("cpu", dtype=self.torch.float32)
        self.torch.cuda.empty_cache()
        self.device = "cpu"

    def recognize(self, samples):
        with self.torch.inference_mode():
            batch = self.processor.apply_transcription_request(
                audio=samples, language="Chinese"
            )
            batch = {
                k: v.to(
                    device=self.model.device,
                    dtype=self.model.dtype if v.is_floating_point() else v.dtype,
                )
                for k, v in batch.items()
            }
            output = self.model.generate(**batch, max_new_tokens=256, do_sample=False)
            generated = output[:, batch["input_ids"].shape[1] :].cpu()
            result = self.processor.decode(
                generated, return_format="transcription_only"
            )
            return (result[0] if isinstance(result, list) else result).strip()


def read_chunk(recognizer, size):
    import numpy as np

    if not 0 < size <= 16000 * 4 * 35 or size % 4:
        raise ValueError("无效的音频分段")
    raw = sys.stdin.buffer.read(size)
    if len(raw) != size:
        raise EOFError()
    audio = np.frombuffer(raw, dtype="<f4").copy()
    try:
        return recognizer.recognize(audio)
    except recognizer.torch.cuda.OutOfMemoryError:
        if recognizer.device == "cpu":
            raise
    recognizer.cpu()
    return recognizer.recognize(audio)


def main():
    recognizer = Transcriber()
    reply(device=recognizer.device)
    while header := sys.stdin.buffer.read(4):
        size = struct.unpack("<I", header)[0]
        reply(text=read_chunk(recognizer, size), device=recognizer.device)


if __name__ == "__main__":
    try:
        main()
    except (EOFError, BrokenPipeError):
        pass
    except Exception as exc:
        reply(error=f"{type(exc).__name__}: {str(exc)[:500]}")
        raise
