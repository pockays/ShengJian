$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Speech
$tts=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $voice=$tts.GetInstalledVoices()|Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'zh-CN'}|Select-Object -First 1
    if(!$voice){throw '需要安装中文语音包或自行准备 work/zh.wav'}
    $tts.SelectVoice($voice.VoiceInfo.Name)
    $tts.SetOutputToWaveFile((Join-Path (Split-Path -Parent $PSScriptRoot) 'work\zh.wav'))
    $tts.Speak('今天下午我有时间去公园散步')
} finally {$tts.Dispose()}
