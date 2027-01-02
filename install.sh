#!/usr/bin/env bash
# Installs for your user only and starts at login. "./install.sh remove" takes it out again. Works on Fedora KDE and macOS.
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID -ne 0 ]] || { echo "Run this as your normal user, not with sudo."; exit 1; }
D="$HOME/.local/share/cc-notch"; B="$HOME/.local/bin"
U="$HOME/.config/systemd/user"                                         # Linux
L=com.circuitcamel.cc-notch; A="$HOME/Library/LaunchAgents/$L.plist"     # macOS
mac() { [[ $(uname) == Darwin ]]; }
# Before it was called cc-notch this was "lintel". Takes that copy out so two don't run at once; cc-notch moves its settings over itself.
retire() {
    if mac; then
        launchctl bootout "gui/$UID/com.circuitcamel.lintel" 2>/dev/null || true; rm -f "$HOME/Library/LaunchAgents/com.circuitcamel.lintel.plist"
    elif [[ -f $U/lintel.service ]]; then
        systemctl --user disable --now lintel.service 2>/dev/null || true; rm -f "$U/lintel.service"; systemctl --user daemon-reload || true
    fi
    rm -rf "$HOME/.local/share/lintel"; rm -f "$B/lintel"
}
# A small app that hears what the Mac is playing, for the bars. Built here with Apple's own tools. Rebuilt only when it changes, because macOS would ask for permission again.
listener() {
    local a="$D/cc-notch.app" v; IFS=. read -ra v <<< "$(sw_vers -productVersion)"
    (( v[0] > 14 || (v[0] == 14 && ${v[1]:-0} >= 2) )) || { echo "The bars can follow the music on macOS 14.2 or later. Here they just sway."; return 0; }
    cmp -s packaging/listener/main.m "$a/Contents/Resources/main.m" && cmp -s packaging/listener/Info.plist "$a/Contents/Info.plist" && return 0
    rm -rf "$a"
    xcode-select -p >/dev/null 2>&1 && mkdir -p "$a/Contents/MacOS" "$a/Contents/Resources" && cp packaging/listener/Info.plist "$a/Contents/" && cp packaging/listener/main.m "$a/Contents/Resources/" &&
        clang -fobjc-arc -O2 -mmacosx-version-min=14.2 -framework Foundation -framework CoreAudio packaging/listener/main.m -o "$a/Contents/MacOS/listener" && codesign --force --sign - "$a" && return 0
    rm -rf "$a"; echo "The bars will just sway, because the part that hears the music couldn't be built. To have them follow it, run:  xcode-select --install   then ./install.sh again."
}
# macOS's own widgets, in a small app built here with Xcode. Built again only when they change.
G="$HOME/Applications/cc-notch Widgets.app"; LS=/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister
widgets() {
    local t sum v; v=$(sw_vers -productVersion); (( ${v%%.*} >= 14 )) || { echo "macOS's own widgets need macOS 14 or later. Until then the notch draws them itself."; return 0; }
    sum=$(find packaging/widgets -type f ! -path '*/xcuserdata/*' ! -path '*/project.xcworkspace/*' ! -name .DS_Store -exec shasum {} + | sort | shasum); [[ -d $G && $sum == "$(cat "$D/widgets.built" 2>/dev/null)" ]] && { echo "The widgets are already the newest."; return 0; }
    xcodebuild -version >/dev/null 2>&1 || { echo "macOS's own widgets need Xcode. Install it from the App Store, open it once, run  sudo xcode-select -s /Applications/Xcode.app  and then ./install.sh again. Until then the notch draws them itself."; return 0; }
    echo "Building the widgets (a minute or two)..."; t=$(cd "$(mktemp -d)" && pwd -P)
    # A higher version each time, or macOS can keep using the copy it already knows
    if xcodebuild -project "packaging/widgets/cc-notch Widgets.xcodeproj" -target "cc-notch Widgets" -configuration Release SYMROOT="$t/made" OBJROOT="$t/work" CURRENT_PROJECT_VERSION="$(date +%s)" build > "$t/log" 2>&1 && [[ -d "$t/made/Release/cc-notch Widgets.app/Contents/PlugIns/Widgets.appex" ]]; then
        mkdir -p "$HOME/Applications"; rm -rf "$G"; ditto "$t/made/Release/cc-notch Widgets.app" "$G"
        pluginkit -r "$t/made/Release/cc-notch Widgets.app/Contents/PlugIns/Widgets.appex" 2>/dev/null || true; "$LS" -u "$t/made/Release/cc-notch Widgets.app" >/dev/null 2>&1 || true; rm -rf "$t/made"   # Xcode tells macOS about the copy it makes
        "$LS" -f -R "$G" || true; pluginkit -a "$G/Contents/PlugIns/Widgets.appex" || true; echo "$sum" > "$D/widgets.built"
        # The old one goes on running otherwise. chronod is what draws widgets; macOS starts it again by itself.
        pkill -U "$UID" -f "cc-notch Widgets.app/Contents/PlugIns/Widgets.appex" || true; killall -u "$(id -un)" chronod 2>/dev/null || true
        mkdir -p "$HOME/Library/Logs"; { cat "$t/log"; echo "--- what macOS has now"; pluginkit -m -A -D -v -i com.circuitcamel.cc-notch.widgets.extension || true; } > "$HOME/Library/Logs/cc-notch-widgets.log" 2>&1
        echo "The widgets are in: right-click the desktop, Edit Widgets, and search for cc-notch."
    else
        mkdir -p "$HOME/Library/Logs"; cp "$t/log" "$HOME/Library/Logs/cc-notch-widgets.log"; grep -E "error:|requires|license" "$t/log" | sort -u | head -n 15 || true
        echo "The widgets couldn't be built. Everything Xcode said is in ~/Library/Logs/cc-notch-widgets.log. The rest of the notch isn't affected."
    fi
    rm -rf "$t"
}
stop() {
    if mac; then
        launchctl bootout "gui/$UID/$L" 2>/dev/null || true
        for _ in {1..100}; do launchctl print "gui/$UID/$L" >/dev/null 2>&1 || break; sleep .1; done   # it can't be started again until it's really gone
    else systemctl --user stop cc-notch.service 2>/dev/null || true; fi
}

if [[ ${1:-} == remove ]]; then
    stop; retire
    if mac; then rm -f "$A"; [[ ! -d $G ]] || { pluginkit -r "$G/Contents/PlugIns/Widgets.appex" || true; "$LS" -u "$G" || true; rm -rf "$G"; }; else python3 src/plasmoids.py remove || true; systemctl --user disable cc-notch.service 2>/dev/null || true; rm -f "$U/cc-notch.service"; systemctl --user daemon-reload || true; fi
    rm -rf "$D"; rm -f "$B/cc-notch"
    echo "Removed. Your settings and the Discord, mail and calendar sign-ins are still in ~/.config/caml/cc-notch; delete that folder to clear them."; exit
fi

if mac; then
    # The one it already has comes first: started from the notch's Update button, this has no PATH that leads to another
    py=; for p in "$D/venv/bin/python" python3.14 python3.13 python3.12 python3.11 python3.10 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
        command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null && { py=$p; break; }; done
    [[ -n $py ]] || { echo "It needs Python. In a terminal, run  brew install python  and then ./install.sh again."; exit 1; }
else
    # true if the QML module exists in any one of the usual places (Fedora: lib64, Debian: lib/<arch>)
    qml() { local d; for d in /usr/lib*/qt6/qml/org/kde/"$1" /usr/lib/*/qt6/qml/org/kde/"$1"; do [[ -d $d ]] && return 0; done; return 1; }
    need=()
    /usr/bin/python3 -c 'import PySide6.QtQml, PySide6.QtNetwork' 2>/dev/null || need+=(python3-pyside6)
    /usr/bin/python3 -c 'import dbus' 2>/dev/null || need+=(python3-dbus)
    qml layershell || need+=(layer-shell-qt)
    qml kirigami || need+=(kf6-kirigami)
    if ((${#need[@]})); then echo "In a terminal, run  sudo dnf install ${need[*]}  and then ./install.sh again."; exit 1; fi
fi

mkdir -p "$D" "$B"
if mac; then   # before stopping the old one, so that it stays if this fails
    [[ -x $D/venv/bin/python ]] || "$py" -m venv "$D/venv"
    echo "Getting Qt (a minute or two the first time)..."; "$D/venv/bin/python" -m pip install -q --disable-pip-version-check -r requirements-mac.txt
    widgets
fi
stop; retire
find "$D" -mindepth 1 -maxdepth 1 ! -name venv ! -name cc-notch.app ! -name widgets.built -exec rm -rf {} +
cp -R src/. "$D/"
v=; [[ -e .git ]] && v=$(git log -1 --format='%H%n%cs' 2>/dev/null) || true
printf '%s\n' "$PWD" "$v" > "$D/from"   # for Settings > Update
if mac; then
    run="$D/venv/bin/python"; listener
    mkdir -p "$(dirname "$A")" "$HOME/Library/Logs"; sed "s|@HOME@|$HOME|g" packaging/$L.plist > "$A"
    : > "$HOME/Library/Logs/cc-notch.log"; launchctl bootstrap "gui/$UID" "$A"
else
    run=/usr/bin/python3
    mkdir -p "$U"; cp packaging/cc-notch.service "$U/"
    "$run" "$D/plasmoids.py" install || true   # the desktop widgets, which Plasma lists under Add Widgets; before the notch starts, which tells them what to load
    systemctl --user daemon-reload; systemctl --user enable cc-notch.service; systemctl --user restart cc-notch.service
fi
printf '#!/bin/sh\nexec "%s" "%s/cc_notch.py" "$@"\n' "$run" "$D" > "$B/cc-notch"; chmod 755 "$B/cc-notch"
sleep 4
if mac; then
    if launchctl print "gui/$UID/$L" 2>/dev/null | grep -q 'state = running'; then ok=1; else ok=; tail -n 25 "$HOME/Library/Logs/cc-notch.log"; fi
else
    if systemctl --user is-active -q cc-notch.service; then ok=1; else ok=; journalctl --user -u cc-notch.service -n 25 --no-pager; fi
fi
[[ $ok ]] || { echo "It did not start. The log is above."; exit 1; }
echo "The notch is running."
[[ -f $HOME/.config/caml/cc-notch/discord.json ]] || echo "For Discord, next run:  ~/.local/bin/cc-notch discord-setup"
[[ -f $HOME/.config/caml/cc-notch/mail.json ]] || echo "For mail, next run:  ~/.local/bin/cc-notch mail-setup"
[[ -f $HOME/.config/caml/cc-notch/calendar.json ]] || echo "For calendars, next run:  ~/.local/bin/cc-notch calendar-setup"
# Links to files are made by cc-store, which is a separate program. Only asks when there's someone to answer.
if ! PATH="$PATH:$B:/usr/local/bin:$HOME/.cargo/bin" command -v cc-store >/dev/null; then
    a=; [[ -t 0 ]] && read -rp "Getting a link to a file needs cc-store (github.com/caml-cc/cc-store). Download it now? [y/N] " a || true
    if [[ $a == [yY]* ]]; then
        t=$(mktemp); { curl -fsSL https://raw.githubusercontent.com/caml-cc/cc-store/refs/heads/main/scripts/install.sh -o "$t" && bash "$t"; } || echo "cc-store wasn't installed. The rest of the notch works without it."
        rm -f "$t"
    else echo "Without cc-store the notch can't make links. To get it later: https://github.com/caml-cc/cc-store"; fi
fi
