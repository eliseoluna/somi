@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist .uv\uv.exe (
    echo Installing project-local uv for Windows x64...
    powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; New-Item -Force -Type Directory .uv | Out-Null; $wheel=(Invoke-RestMethod https://pypi.org/pypi/uv/0.14.0/json).urls | Where-Object filename -like '*win_amd64.whl' | Select-Object -First 1; curl.exe -fLsS --retry 3 $wheel.url -o .uv\uv.zip; if ($LASTEXITCODE -or [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes((Resolve-Path .uv\uv.zip).Path))).Replace('-','') -ne 'BF2AA77B0798DDC74520593C4A89F37DECA603761EEC08A792587A934F42ECB3') {throw 'uv download or checksum failed'}; Add-Type -AssemblyName System.IO.Compression.FileSystem; $zip=[IO.Compression.ZipFile]::OpenRead((Resolve-Path .uv\uv.zip).Path); [IO.Compression.ZipFileExtensions]::ExtractToFile($zip.GetEntry('uv-0.14.0.data/scripts/uv.exe'),(Join-Path $PWD '.uv\uv.exe')); $zip.Dispose()"
    if errorlevel 1 goto failed
)
.uv\uv.exe sync --locked --python 3.11 --extra desktop || goto failed
.venv\Scripts\python.exe setup_models.py --deepseek || goto failed
echo Setup complete. Run Run-Somi.cmd to start.
exit /b 0

:failed
echo Setup failed. Review the error above and rerun setup.cmd.
if not defined SOMI_NO_PAUSE pause
exit /b 1
