#!/usr/bin/env bash
# Runs the notch from this checkout, in place of the installed one. Ctrl+C puts the installed one back.
set -uo pipefail
cd "$(dirname "$0")"; L=com.circuitcamel.cc-notch
if [[ $(uname) == Darwin ]]; then
    [[ -x .venv/bin/python ]] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements-mac.txt || exit 1; }
    launchctl bootout "gui/$UID/$L" 2>/dev/null
    trap 'launchctl bootstrap "gui/$UID" "$HOME/Library/LaunchAgents/$L.plist" 2>/dev/null' EXIT; trap : INT
    .venv/bin/python src/cc_notch.py
else
    systemctl --user stop cc-notch.service 2>/dev/null
    trap 'systemctl --user start cc-notch.service 2>/dev/null' EXIT; trap : INT
    /usr/bin/python3 src/cc_notch.py
fi
