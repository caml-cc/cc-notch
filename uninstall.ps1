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

Write-Host "This removes cc-notch and everything it saved: settings, the Discord, mail and calendar sign-ins, to-dos and the shelf. It can't be undone."
if ($found) { Write-Host "Besides the program itself, it deletes:"; $found | ForEach-Object { Write-Host "  $_" } }
Write-Host "Files you uploaded stay on your server and their links keep working, but the notch's list of them is deleted."
if (-not $Yes -and (Read-Host "Delete all of it? [y/N]") -notmatch "^[yY]") { Write-Host "Nothing was deleted."; exit 1 }

& "$PSScriptRoot\install.ps1" remove 6> $null   # it would say that the settings are kept
foreach ($f in $found) { if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Recurse -Force } }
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
