# Runs the notch from this checkout, in place of the installed one. Ctrl+C puts the installed one back.
#   powershell -ExecutionPolicy Bypass -File dev.ps1
Set-Location $PSScriptRoot
$D = "$HOME\.local\share\cc-notch"
if (-not (Test-Path .venv\Scripts\python.exe)) {
    python -m venv .venv; if ($LASTEXITCODE) { exit 1 }
    .venv\Scripts\python.exe -m pip install -q -r requirements-windows.txt; if ($LASTEXITCODE) { exit 1 }
}
Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains("$D\cc_notch.py") } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500
try { .venv\Scripts\python.exe src\cc_notch.py }
finally { if (Test-Path "$D\venv\Scripts\pythonw.exe") { Start-Process "$D\venv\Scripts\pythonw.exe" -ArgumentList "`"$D\cc_notch.py`"" -WorkingDirectory $HOME } }
