# Takes the notch out with everything it saved: settings, sign-ins, to-dos, the shelf. "install.ps1 remove" keeps those. Asks first, unless given -Yes.
param([switch]$Yes)
$ErrorActionPreference = "Stop"
if (-not $HOME) { Write-Host "It isn't clear which user folder to clean."; exit 1 }
$B = "$HOME\.local\bin"
$places = @("$HOME\.config\caml\cc-notch", "$HOME\.config\lintel", "$HOME\.local\state\cc-notch", "$HOME\.local\state\lintel")
if ($env:XDG_CONFIG_HOME) { $places += "$env:XDG_CONFIG_HOME\caml\cc-notch" }
if ($env:XDG_STATE_HOME) { $places += "$env:XDG_STATE_HOME\cc-notch" }
if ($env:LOCALAPPDATA) { $places += "$env:LOCALAPPDATA\cc-notch" }   # what Qt prepared, to start faster
$found = @($places | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -Unique)
# The notch's own folder (~\cc-notch, or where Settings > More Settings > Folder says) holds your downloads, photos, the mood board and drawings.
# It's asked about on its own, and kept with -Yes. Only a folder inside your home, never your home itself.
$own = $null
try {
    $f = "~/cc-notch"; $conf = "$HOME\.config\caml\cc-notch\config.json"
    if (Test-Path -LiteralPath $conf) { $v = (Get-Content -Raw -LiteralPath $conf | ConvertFrom-Json).folder; if ($v) { $f = [string]$v } }
    $f = [Environment]::ExpandEnvironmentVariables($f) -replace "^~(?=[\\/]|$)", $HOME
    if (-not [IO.Path]::IsPathRooted($f)) { $f = Join-Path $HOME $f }
    $p = [IO.Path]::GetFullPath($f).TrimEnd("\"); $h = [IO.Path]::GetFullPath($HOME).TrimEnd("\")
    if ($p.StartsWith("$h\", [StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $p -PathType Container)) { $own = $p }
} catch { }

Write-Host "This removes cc-notch and everything it saved: settings, the Discord, mail and calendar sign-ins, to-dos and the shelf. It can't be undone."
if ($found) { Write-Host "Besides the program itself, it deletes:"; $found | ForEach-Object { Write-Host "  $_" } }
Write-Host "Files you uploaded stay on your server and their links keep working, but the notch's list of them is deleted."
if (-not $Yes -and (Read-Host "Delete all of it? [y/N]") -notmatch "^[yY]") { Write-Host "Nothing was deleted."; exit 1 }
if ($own -and $Yes) { Write-Host "$own is kept: it has your downloads and pictures."; $own = $null }
elseif ($own -and (Read-Host "Also delete $own, with your downloads, photos, mood board and drawings? [y/N]") -notmatch "^[yY]") { $own = $null }

& "$PSScriptRoot\install.ps1" remove 6> $null   # it would say that the settings are kept
# Put back the power plan that Turbo changed (pc.py keeps it in before.json)
foreach ($b in @("$HOME\.local\state\cc-notch\before.json") + $(if ($env:XDG_STATE_HOME) { "$env:XDG_STATE_HOME\cc-notch\before.json" } else { @() })) {
    if (Test-Path -LiteralPath $b) { try { $p = (Get-Content -Raw -LiteralPath $b | ConvertFrom-Json).turbo; if ($p -match "^[0-9a-f-]{36}$") { powercfg /setactive $p } } catch { } }
}
foreach ($f in $found) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Recurse -Force } }
if ($own -and (Test-Path -LiteralPath $own)) { Remove-Item -LiteralPath $own -Recurse -Force }
# These two go only if nothing else is in them
foreach ($d in "$HOME\.config\caml", $B) { if ((Test-Path -LiteralPath $d) -and -not (Get-ChildItem -LiteralPath $d -Force)) { Remove-Item -LiteralPath $d } }
if (-not (Test-Path -LiteralPath $B)) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
    if ($key) {
        $now = [string]$key.GetValue("Path", "", "DoNotExpandEnvironmentNames")
        if (($now -split ";") -contains $B) {
            $key.SetValue("Path", (($now -split ";") | Where-Object { $_ -and $_ -ne $B }) -join ";", "ExpandString")
            [Environment]::SetEnvironmentVariable("CC_NOTCH_TMP", "1", "User"); [Environment]::SetEnvironmentVariable("CC_NOTCH_TMP", $null, "User")   # makes Windows tell everyone that it changed
        }
        $key.Close()
    }
}
Write-Host "Everything is gone. You can delete this folder too."
Write-Host "The sign-ins still exist on the other side: delete the app password in your mail account, and the application at https://discord.com/developers/applications."
