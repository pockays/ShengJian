import threading
import unittest

import numpy as np

from diary import arrange, dispatch, lines, read_file, transcribe


class DiaryTests(unittest.TestCase):
    def test_example(self):
        sample = (
            "嗯....整理书架，看书，呃，整理书架，休息一下，看视频，和朋友散步，吃晚饭。"
        )
        self.assertEqual(
            arrange(sample),
            [
                "整理书架",
                "看书",
                "整理书架",
                "休息一下",
                "看视频",
                "和朋友散步",
                "吃晚饭",
            ],
        )

    def test_filler(self):
        self.assertEqual(
            arrange("嗯……呃，今天嗯……去吃饭。我，我买了冰淇淋。"),
            ["今天去吃饭", "我买了冰淇淋"],
        )
        self.assertEqual(arrange("嗯，呃，额，嗯嗯..."), [])

    def test_preserve(self):
        self.assertEqual(
            arrange("余额充足，额外花了3.5元。早上9点至下午5点"),
            ["余额充足", "额外花了3.5元", "早上9点至下午5点"],
        )
        self.assertEqual(
            arrange("今天看视频然后去吃饭后来回家"),
            ["今天看视频", "然后去吃饭", "后来回家"],
        )

    def test_lines(self):
        self.assertEqual(lines("\n 甲，乙\n甲\n\n甲\n "), ["甲，乙", "甲", "甲"])
        self.assertEqual(
            arrange("吃饭|写字｜运动\n睡觉"), ["吃饭", "写字", "运动", "睡觉"]
        )

    def test_silence(self):
        with self.assertRaises(ValueError):
            transcribe(np.zeros((50000, 2), dtype="float32"), 48000)

    @unittest.skipUnless(
        __import__("components").asr_ready()
        and __import__("pathlib").Path("asr_runtime/python.exe").exists(),
        "需准备语音组件",
    )
    def test_audio(self):
        a, f = read_file("work/zh.wav")
        text = transcribe(np.concatenate((a, np.zeros(f), a)), f)
        self.assertEqual(len(lines(text)), 2)
        self.assertTrue(all("时间" in x for x in lines(text)))

    def test_interrupt(self):
        flag = threading.Event()
        seen = []

        def step(x):
            seen.append(x)
            flag.set()

        dispatch(["a", "b"], step, flag, lambda n: None, 0)
        self.assertEqual(seen, ["a"])
