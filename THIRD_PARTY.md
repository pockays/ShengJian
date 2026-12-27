# 第三方组件

应用界面使用 PySide6 和 Qt 6 的动态链接库。它们适用 LGPL v3 等相应许可，用户可以在遵守许可的前提下替换兼容库并为调试修改进行逆向工程。随附的许可及依赖信息见安装目录 licenses。可从 [Qt 源码归档](https://download.qt.io/archive/qt/) 和 [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/) 获取相应源码。版本见 requirements.txt。

- [Python 3.12.10](https://www.python.org/downloads/release/python-31210/) 使用 PSF 许可，嵌入版保留 LICENSE.txt。运行库依赖的元数据及许可见 asr_runtime/Lib/site-packages。构建依赖见 requirements.txt 和 requirements-asr.txt。
- [Silero VAD](https://github.com/snakers4/silero-vad) 只用于停顿检测。随附 models/silero-LICENSE.txt。音频处理使用 [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)、NumPy、sounddevice、soundfile 和 soxr。
- [Qwen3-ASR-1.7B-hf](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf/tree/bcd2b5b7f32b480ab5790554cfa8347f246a14f3) 模型使用 Apache-2.0 许可。模型与 [PyTorch](https://pytorch.org/) 运行库按需从各自发布渠道下载。
- [Node.js](https://nodejs.org/dist/v24.15.0/) 与 [NeroNet](https://github.com/RinkaSK/NeroNet/releases/tag/v2.3.3) 是可选外部软件，其官方安装文件未打包进本仓库或安装程序。NeroNet 的许可限于非商业用途，请参阅其发布包内的许可证。
- QQ 为腾讯产品。本项目与腾讯、NeroNet、Qwen 无隶属或背书关系。
