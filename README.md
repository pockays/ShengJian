# 声笺 · ShengJian

把中文口述整理成一条条日记。声笺在电脑上转写，清理口头停顿，按停顿和标点分句。左侧每行对应右侧一个气泡，可以继续修改、导出为文本，或在核对收信人后逐条提交 QQ 私聊。

**[下载 Windows x64 安装程序](https://github.com/pockays/ShengJian/releases/latest)** · Windows 10 / 11 · 建议 16 GB 及以上内存

## 第一次使用

1. 在 Releases 的 Assets 中选择以 `Setup.exe` 结尾的安装程序。GitHub 自动生成的 Source code 压缩包供开发使用。安装包未签名，请核对发布页 SHA-256。安装在当前用户目录下，无需管理员权限。
2. 首次点「开始录音」或「导入音频」，按提示准备 **Qwen3-ASR-1.7B-hf**。默认 CPU 版从 Hugging Face 和 PyTorch 下载约 4.2 GB。可在第一次下载时选择 NVIDIA 显卡版（CUDA 12.8），需要更多下载量和磁盘空间。请在安装盘预留 CPU 版 8 GB、显卡版 16 GB。可以点击「取消下载」或关闭窗口停止下载，已下载的分块会保留，下次操作可继续。准备完成后可离线转写。
3. 录音后点「停止并识别」。按回车拆开一条消息，删除换行合并相邻消息。重复的行分别保留，单条最多 500 字。草稿不自动存盘，退出前请按需「导出文本」。
4. 只想在本地记日记，可以不安装 QQ 组件。文本编辑、分句和导出也不依赖语音模型。

## 可选的 QQ 私聊

先在 Windows 电脑 QQ 中登录自己的一个账号。点击「连接 QQ」，阅读风险提示。首次配置时填写自己的发信 QQ 号，声笺从项目发布页下载完整的 NeroNet 2.3.3 和 Node.js 24.15.0，并在本机生成随机访问令牌。无需填写 QQ 密码。保持电脑版 QQ 在线，可最小化，无需展开聊天窗口。

**选择好友后点击「发送草稿」即发送，没有第二次确认。** 请先核对号码。声笺后台自动检查发信账号和好友关系。只提交左侧草稿，每次等上一条返回有效消息编号后再间隔 0.25 秒提交下一条。成功的行立即移出草稿。返回错误、回执不明或点击停止时，剩余内容保留。不会自动重试，请先核实再决定是否重发。

右侧灰色气泡是这台电脑使用本版本成功提交的消息，蓝色气泡是当前草稿。历史按发信账号与好友隔离，只显示最近 7 天内每组最多 100 条，不读取已有 QQ 聊天记录。点击「清历史」只清除此好友在声笺的历史。历史用当前 Windows 用户的 DPAPI 加密保存在 `%LOCALAPPDATA%\ShengJian\submitted.dat`，在应用启动或访问记录时清理过期条目。

「已提交」表示后台已返回消息编号，不能证明对方收到。有时收信人即时收到，发信人的电脑 QQ 需要重新登录才显示。不要因为本机聊天窗口暂时缺少消息而重复发送。可点击「发送时间」查看最近一批的时间。

### 数据与风险

- 录音和转写在本机处理，模型下载不上传录音。发送后消息会经过 QQ。号码组合保存在当前用户的声笺设置中。
- NeroNet 是第三方非官方组件，可能接触账号、好友列表和聊天内容，存在账号受限及版本不兼容风险。仅限本人账号和非商业使用。安装程序未内置 NeroNet，不提供机器人自动回复。请先阅读 [NeroNet 许可](https://github.com/RinkaSK/NeroNet/blob/v2.3.3/LICENSE.zh-CN.md)、[风险说明](https://github.com/RinkaSK/NeroNet/blob/v2.3.3/EULA.md) 和 [隐私说明](https://github.com/RinkaSK/NeroNet/blob/v2.3.3/PRIVACY.md)。
- 私聊接口仅监听 127.0.0.1 的 23866 端口。管理页为 http://127.0.0.1:5099/ ，健康检查使用 5100 端口。请勿开放公网访问或共享令牌。首次打开管理页请按 NeroNet 提示修改初始密码。断开连接会停止声笺启动的后台，独立启动的后台请单独停止。
- 卸载保留已下载的模型、运行库、提交记录与账号数据。从 3.7.1 起，模型、下载临时文件、PyTorch、Node.js 和 NeroNet 都保存在安装目录下的 `components` 中。请使用自己独占且可写的安装目录。升级旧版本前请退出声笺，之前的模型和运行库可以从 `%LOCALAPPDATA%\ShengJian\components` 复制到新目录，已有同名文件时请先核对。旧版 QQ 后台位于 `%LOCALAPPDATA%\Programs\ShengJian\NeroNet-2.3.3`，需要时请先退出后台再将整个 NeroNet-2.3.3 目录迁入 components。NeroNet 的 data 子目录可能包含聊天缓存、密码及令牌，请勿上传、分享或随意覆盖。

## 从源码构建

使用 Windows x64、Python 3.12 x64、PowerShell 7 和 Inno Setup 6.7.3。运行以下 PowerShell 命令，按实际位置指定 ISCC.exe。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\build.ps1 -Iscc 'C:\Program Files (x86)\Inno Setup 6\ISCC.exe'
```

构建脚本准备 Python 3.12.10 嵌入式语音进程和固定版本依赖。主程序在 `dist\ShengJian`，安装程序在 `release`。完整 ASR 请从构建后的目录运行。模型权重、PyTorch 和 QQ 组件由用户在首次使用时按需获取并校验 SHA-256。详见 [第三方组件](THIRD_PARTY.md)。

### 测试

```powershell
.\tests\fixture.ps1
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

测试用音频由本机中文语音合成生成，不包含用户的录音。没有中文语音包时可以使用自己的 16 kHz 单声道测试文件 work/zh.wav。界面集成测试需要已准备语音组件和构建后的语音运行库，运行 `.\.venv\Scripts\python.exe tests/integration.py`。传输测试使用模拟账号与本机测试服务器，不向好友发送消息。
