param([string]$Iscc='ISCC.exe',[string]$Python="$PSScriptRoot\.venv\Scripts\python.exe")
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$ProgressPreference='SilentlyContinue'
New-Item -ItemType Directory -Force build,release|Out-Null
$zip='build\python.zip'
if(!(Test-Path -LiteralPath $zip)){
    Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip' -OutFile $zip
}
if((Get-FileHash $zip).Hash -ne '4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3'){throw 'Invalid Python archive'}
& "$PSScriptRoot\installer\freeze.ps1" -Python $Python
$runtime='dist\ShengJian\asr_runtime'
Expand-Archive -LiteralPath $zip -DestinationPath $runtime -Force
'python312.zip','.', 'Lib/site-packages', 'import site'|Set-Content "$runtime\python312._pth" -Encoding ascii
Copy-Item 'asr_runtime\reader.py' -Destination $runtime
Get-Content requirements-asr.txt|Where-Object {$_ -notmatch '^torch=='}|Set-Content build\runtime.txt -Encoding ascii
& $Python -m pip install --target "$runtime\Lib\site-packages" --only-binary=:all: --no-deps --no-compile -r build\runtime.txt
if($LASTEXITCODE -ne 0){throw 'ASR runtime installation failed'}
& $Iscc 'installer\ShengJian.iss'
if($LASTEXITCODE -ne 0){throw 'Installer build failed'}
