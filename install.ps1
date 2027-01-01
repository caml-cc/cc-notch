# Installs for your user only and starts when you sign in. "remove" takes it out again. Windows 11.
#   powershell -ExecutionPolicy Bypass -File install.ps1 [remove]
param([string]$Action = "")
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$D = "$HOME\.local\share\cc-notch"; $B = "$HOME\.local\bin"   # not in AppData: Python from the Microsoft Store sees a private copy of that
$Link = Join-Path ([Environment]::GetFolderPath("Startup")) "cc-notch.lnk"
$Log = "$HOME\.local\state\cc-notch\cc-notch.log"

function Running { Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains("$D\cc_notch.py") } }
function Stop-Notch { Running | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Sleep -Milliseconds 500 }
function Find-Python {
    $tries = @(); foreach ($v in "3.14", "3.13", "3.12", "3.11") { $tries += , @("py", "-$v") }; $tries += , @("python"); $tries += , @("python3")
    foreach ($t in $tries) {
        if (-not (Get-Command $t[0] -ErrorAction SilentlyContinue)) { continue }
        $rest = @($t | Select-Object -Skip 1) + @("-c", "import sys; print(sys.executable if sys.version_info >= (3, 11) and sys.maxsize > 2**32 else '')")
        try { $found = & $t[0] @rest 2>$null | Select-Object -Last 1 } catch { continue }   # the Microsoft Store's stand-in only prints a hint
        if ($LASTEXITCODE -eq 0 -and $found -and (Test-Path $found)) { return $found }
    }
}
# Changes only the entry for this user, and leaves things like %USERPROFILE% in it as they are
function Add-ToPath($dir) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
    $now = [string]$key.GetValue("Path", "", "DoNotExpandEnvironmentNames")
    if (($now -split ";") -notcontains $dir) {
        $key.SetValue("Path", (@($now.TrimEnd(";"), $dir) | Where-Object { $_ }) -join ";", "ExpandString")
        [Environment]::SetEnvironmentVariable("CC_NOTCH_TMP", "1", "User"); [Environment]::SetEnvironmentVariable("CC_NOTCH_TMP", $null, "User")   # makes Windows tell everyone that it changed
    }
    $key.Close()
}

if ($Action -eq "remove") {
    Stop-Notch
    foreach ($f in $Link, "$B\cc-notch.cmd") { if (Test-Path $f) { Remove-Item $f } }
    if (Test-Path $D) { Remove-Item $D -Recurse -Force }
    Write-Host "Removed. Your settings and the Discord, mail and calendar sign-ins are still in $HOME\.config\caml\cc-notch; delete that folder to clear them."
    exit
}
if ($Action) { Write-Host "use: install.ps1 [remove]"; exit 1 }

$py = Find-Python
if (-not $py) { Write-Host "First run:  winget install Python.Python.3.13"; Write-Host "then open a new terminal and run install.ps1 again."; exit 1 }

Stop-Notch
New-Item -ItemType Directory -Force $D, $B, (Split-Path $Log) | Out-Null
function Start-Notch { Start-Process "$D\venv\Scripts\pythonw.exe" -ArgumentList "`"$D\cc_notch.py`"" -WorkingDirectory $HOME }
# The old one goes on if the new one can't be put together
function Give-Up($why) { Write-Host $why; if ((Test-Path "$D\cc_notch.py") -and (Test-Path "$D\venv\Scripts\pythonw.exe")) { Start-Notch }; exit 1 }
$run = "$D\venv\Scripts\python.exe"
if (-not (Test-Path $run)) { & $py -m venv "$D\venv"; if ($LASTEXITCODE) { Give-Up "Python couldn't make a place for the notch's parts." } }
Write-Host "Getting Qt (a minute or two the first time)..."
& $run -m pip install -q --disable-pip-version-check -r requirements-windows.txt
if ($LASTEXITCODE) { Give-Up "The notch's parts couldn't be downloaded." }
Get-ChildItem $D -Force | Where-Object { $_.Name -ne "venv" } | Remove-Item -Recurse -Force
Copy-Item src\* $D -Recurse -Force
$v = @(); if (Test-Path .git) { try { $v = @(& git log -1 "--format=%H%n%cs" 2>$null) } catch { } }
[IO.File]::WriteAllLines("$D\from", [string[]](@("$PSScriptRoot") + $v))   # for Settings > Update

Set-Content "$B\cc-notch.cmd" "@`"%~dp0..\share\cc-notch\venv\Scripts\python.exe`" `"%~dp0..\share\cc-notch\cc_notch.py`" %*" -Encoding ascii
Add-ToPath $B
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($Link)
$s.TargetPath = "$D\venv\Scripts\pythonw.exe"; $s.Arguments = "`"$D\cc_notch.py`""; $s.WorkingDirectory = $HOME; $s.Description = "cc-notch"; $s.Save()
if (Test-Path $Log) { Remove-Item $Log -ErrorAction SilentlyContinue }
Start-Notch
Start-Sleep 5
if (-not (Running)) { if (Test-Path $Log) { Get-Content $Log -Tail 25 }; Write-Host "It did not start. What it said is above."; exit 1 }
Write-Host "The notch is running."
if (-not (Test-Path "$HOME\.config\caml\cc-notch\discord.json")) { Write-Host "For Discord, open a new terminal and run:  cc-notch discord-setup" }
if (-not (Test-Path "$HOME\.config\caml\cc-notch\mail.json")) { Write-Host "For mail, open a new terminal and run:  cc-notch mail-setup" }
if (-not (Test-Path "$HOME\.config\caml\cc-notch\calendar.json")) { Write-Host "For calendars, open a new terminal and run:  cc-notch calendar-setup" }
# Links to files are made by cc-store, which is a separate program and has no ready-made Windows version.
if (-not ((Get-Command cc-store -ErrorAction SilentlyContinue) -or (Test-Path "$HOME\.cargo\bin\cc-store.exe") -or (Test-Path "$B\cc-store.exe"))) {
    $a = ""
    if ((Get-Command cargo -ErrorAction SilentlyContinue) -and -not [Console]::IsInputRedirected) { $a = Read-Host "Getting a link to a file needs cc-store (github.com/caml-cc/cc-store). Build it with cargo now? [y/N]" }
    if ($a -match "^[yY]") { & cargo install --git https://github.com/caml-cc/cc-store; if ($LASTEXITCODE) { Write-Host "cc-store wasn't installed. The rest of the notch works without it." } }
    else { Write-Host "Without cc-store the notch can't make links. To get it later, install Rust and run:  cargo install --git https://github.com/caml-cc/cc-store" }
}
