param([string]$Python="$PSScriptRoot\..\.venv\Scripts\python.exe")
$ErrorActionPreference='Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
& $Python -m PyInstaller --noconfirm --windowed --onedir --name ShengJian --icon work/app.ico --collect-all sherpa_onnx --workpath build/pyinstaller --distpath dist app.py
if ($LASTEXITCODE -ne 0) {throw 'PyInstaller build failed'}
$target='dist\ShengJian'
New-Item -ItemType Directory -Force "$target\models","$target\licenses" | Out-Null
Copy-Item -LiteralPath 'models/silero_vad.onnx','models/silero-LICENSE.txt' -Destination "$target\models"
Copy-Item -LiteralPath 'model-sha256.json','README.md','THIRD_PARTY.md' -Destination $target
$lib=(& $Python -X utf8 -c "import sysconfig;print(sysconfig.get_path('purelib'))")
foreach($dist in (Get-ChildItem -Path $lib -Directory -Filter '*.dist-info')){
  if ($dist.Name -notmatch '^(pyside6_essentials|shiboken6|numpy|sounddevice|soundfile|soxr|psutil|cffi|sherpa_onnx|sherpa_onnx_core|pycparser|pywin32|pywin32_ctypes)-'){continue}
  $dest=Join-Path "$target\licenses" $dist.Name
  New-Item -ItemType Directory -Force $dest|Out-Null
  Get-ChildItem -LiteralPath $dist.FullName|Where-Object {$_.Name -match '^LICEN[CS]E|^NOTICE|^COPYING|^METADATA'}|Copy-Item -Destination $dest -Recurse
}
Copy-Item 'installer\licenses\*' -Destination "$target\licenses"
