"""Plain text in, ordered QQ messages out. No network during transcription."""

import re
import sys
from pathlib import Path

ROOT = (
    Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
)
BREAK = r"(?:[。；;|｜\n\r…]+|(?<!\d)\.{2,}|(?<=[!?！？])(?=[^!?！？]))"
ACTIONS = r"(?:然后(?:我|又|就)?|后来|接着|最后|之后|再后来|今天|明天|早上|中午|晚上|下午|刚才|回家后|吃完饭|我又|我还|我打算|我准备|去(?:看|吃|打|买|玩|睡)|休息一下|看视频|打游戏|改模|洗澡|睡觉|和[\w]{1,8}(?:打|玩))"


def arrange(raw):
    raw = raw.replace("\r\n", "\n")
    # Only remove hesitation sounds at boundaries, or unambiguous pauses inside speech.
    raw = re.sub(
        r"(?:嗯+(?!哼)|呃+|唔+|(?<!\w)额+(?=[，,。…\s\.]|$))[\.…～~· ]*", "", raw
    )
    raw = re.sub(r"(?<!\w)噢+(?=[，,。…\s\.]|$)[\.…～~· ]*", "", raw)
    raw = re.sub(r"(^|[\s，,。])([我他她你这])[,，]\s*(?=\2)", r"\1", raw)
    raw = re.sub(r"(?<=[\u4e00-\u9fff]) +(?=[\u4e00-\u9fff])", "，", raw)
    # Keep decimal points, URL punctuation and English words intact.
    raw = re.sub(r"(?<!\d)\.(?=\s|$)|(?<=\d)\.(?=\s|$)", "。", raw)
    out = []
    for sentence in re.split(BREAK, raw):
        sentence = sentence.strip(" \t、，,：:")
        if not sentence:
            continue
        # Segment unpunctuated lists of activities at strong changes of subject/action.
        begin = 0
        for m in re.finditer(r"[，,、]+|" + ACTIONS, sentence):
            lead = sentence[begin : m.start()].strip(" ，,、")
            punct = m[0][0] in "，,、"
            if not lead or (
                not punct
                and (
                    len(lead) < 3
                    or lead.endswith(
                        (
                            "想",
                            "要",
                            "想去",
                            "打算",
                            "准备",
                            "一起",
                            "可以",
                            "在",
                            "开始",
                            "决定",
                            "不想",
                            "正在",
                            "让我",
                            "继续",
                            "去",
                            "和",
                            "打算去",
                            "需要",
                            "至",
                            "到",
                            "从",
                            "直到",
                            "于",
                            "在家",
                            "喜欢",
                            "约好",
                        )
                    )
                )
            ):
                continue
            if not punct and lead in (
                "今天我",
                "然后我",
                "后来我",
                "我今天",
                "刚才我",
                "晚上我",
                "上午我",
                "下午我",
                "早上我",
                "我晚上",
                "我刚才",
                "我明天",
                "我下午",
                "我早上",
            ):
                continue
            if punct and (
                lead[-1:].isdigit() and sentence[m.end() : m.end() + 1].isdigit()
            ):
                continue
            if (
                not punct
                and m[0] in ("今天", "明天", "下午", "中午", "早上", "晚上")
                and len(lead) < 6
            ):
                continue
            out.append(lead)
            begin = m.end() if punct else m.start()
        tail = sentence[begin:].strip(" ，,、")
        if tail:
            out.append(tail)
    return out


def lines(text):
    return [s.strip() for s in text.splitlines() if s.strip()]


def transcribe(samples, rate, progress=lambda _: None):
    import numpy as np
    import sherpa_onnx as so
    import soxr

    from qwen_local import recognizer

    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    if rate != 16000:
        samples = soxr.resample(samples, rate, 16000)
    if not (ROOT / "models" / "silero_vad.onnx").is_file():
        raise RuntimeError("缺少停顿检测文件 silero_vad.onnx。")
    # Raise low input levels while keeping headroom and never amplifying digital silence.
    peak = np.max(np.abs(samples), initial=0.0)
    if peak < 0.0002:
        raise ValueError("录音没有声音，请检查默认麦克风。")
    if peak < 0.35:
        samples = samples * min(6.0, 0.35 / peak)
    config = so.VadModelConfig()
    config.silero_vad.model = "models/silero_vad.onnx"
    config.silero_vad.min_silence_duration = 0.46
    config.silero_vad.min_speech_duration = 0.16
    config.silero_vad.max_speech_duration = 17
    vad = so.VoiceActivityDetector(config, buffer_size_in_seconds=45)
    audio = np.pad(np.asarray(samples, dtype=np.float32), (4000, 10000))
    parts = []

    def drain():
        while not vad.empty():
            s = vad.front
            parts.append((s.start, s.start + len(s.samples)))
            vad.pop()

    for i in range(0, len(audio), 512):
        vad.accept_waveform(audio[i : i + 512])
        drain()
    vad.flush()
    drain()
    if not parts:
        raise ValueError("没有检测到说话声，请靠近麦克风重试。")
    # The detector only marks speech boundaries. All transcription goes to Qwen.
    chunks = (audio[max(0, start - 1600) : end + 1000] for start, end in parts)
    return recognizer.run(ROOT, chunks, len(parts), progress)


def read_file(path):
    import soundfile

    with soundfile.SoundFile(path) as f:
        if f.frames > f.samplerate * 1800:
            raise ValueError("请分段导入，每段不超过 30 分钟。")
        import numpy as np
        import soxr

        buf = []
        for block in f.blocks(
            blocksize=f.samplerate * 30, dtype="float32", always_2d=True
        ):
            mono = block.mean(axis=1)
            buf.append(
                soxr.resample(mono, f.samplerate, 16000)
                if f.samplerate != 16000
                else mono
            )
        if not buf:
            raise ValueError("音频文件为空。")
        return np.concatenate(buf), 16000


def dispatch(messages, send_one, stop, progress, delay=0.25):
    # Never retry an uncertain send. Each callback must confirm before the next starts.
    for i, message in enumerate(messages):
        if stop.is_set() or (i and stop.wait(delay)):
            return
        send_one(message)
        progress(i + 1)
