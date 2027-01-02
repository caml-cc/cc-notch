#!/usr/bin/env bash
# Takes the notch out with everything it saved: settings, sign-ins, to-dos, the shelf. "./install.sh remove" keeps those. Asks first, unless given --yes.
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID -ne 0 ]] || { echo "Run this as your normal user, not with sudo."; exit 1; }
[[ -n ${HOME:-} && $HOME != / ]] || { echo "HOME isn't set, so it isn't clear what to delete."; exit 1; }
[[ $# -eq 0 || ( $# -eq 1 && $1 == --yes ) ]] || { echo "use: uninstall.sh [--yes]"; exit 1; }
found=()
add() { local f; for f in "$@"; do [[ ! -e $f && ! -L $f ]] || found+=("$f"); done; }
for c in "$HOME/.config" ${XDG_CONFIG_HOME:+"$XDG_CONFIG_HOME"}; do add "$c/caml/cc-notch" "$c/lintel"; done   # lintel is the old name
for s in "$HOME/.local/state" ${XDG_STATE_HOME:+"$XDG_STATE_HOME"}; do add "$s/cc-notch" "$s/lintel"; done
for c in "$HOME/.cache" ${XDG_CACHE_HOME:+"$XDG_CACHE_HOME"} "$HOME/Library/Caches"; do add "$c/cc-notch"; done
# The notch's own folder (~/cc-notch, or where Settings > More Settings > Folder says) holds your downloads, photos, the mood board and drawings.
# It's asked about on its own, and kept with --yes. Only a folder inside your home, never your home itself.
own=$(python3 -c 'import json, os, sys
home = os.path.realpath(sys.argv[1]); f = "~/cc-notch"
for c in sys.argv[2:]:
    try: f = json.load(open(os.path.join(c, "caml/cc-notch/config.json"))).get("folder") or f; break
    except Exception: pass
p = os.path.expandvars(os.path.expanduser(f)); p = os.path.realpath(p if os.path.isabs(p) else os.path.join(home, p))
if p.startswith(home + os.sep) and os.path.isdir(p): print(p)' "$HOME" ${XDG_CONFIG_HOME:+"$XDG_CONFIG_HOME"} "$HOME/.config" 2>/dev/null || true)
add "$HOME/Library/Logs/cc-notch.log" "$HOME/Library/Logs/lintel.log" "$HOME/Library/Logs/cc-notch-widgets.log"

echo "This removes cc-notch and everything it saved: settings, the Discord, mail and calendar sign-ins, to-dos and the shelf. It can't be undone."
if ((${#found[@]})); then echo "Besides the program itself, it deletes:"; printf '  %s\n' "${found[@]}"; fi
echo "Files you uploaded stay on your server and their links keep working, but the notch's list of them is deleted."
if [[ ${1:-} != --yes ]]; then
    a=; read -rp "Delete all of it? [y/N] " a || true
    [[ $a == [yY]* ]] || { echo "Nothing was deleted."; exit 1; }
    if [[ -n $own ]]; then
        a=; read -rp "Also delete $own, with your downloads, photos, mood board and drawings? [y/N] " a || true
        [[ $a == [yY]* ]] || own=
    fi
elif [[ -n $own ]]; then echo "$own is kept: it has your downloads and pictures."; own=
fi
./install.sh remove >/dev/null
# Put back what the notch's night light changed (and turbo, which older versions had) (pc.py keeps it in before.json)
for b in "$HOME/.local/state/cc-notch/before.json" ${XDG_STATE_HOME:+"$XDG_STATE_HOME/cc-notch/before.json"}; do
    [[ -f $b ]] || continue
    while IFS='=' read -r k v; do
        case $k in turbo) command -v powerprofilesctl >/dev/null && powerprofilesctl set "$v" 2>/dev/null || true;;
            Active|Mode) command -v kwriteconfig6 >/dev/null && kwriteconfig6 --file kwinrc --group NightColor --key "$k" "$v" || true;; esac
    done < <(python3 -c 'import json, sys
d = json.load(open(sys.argv[1]))
for k, v in d.items():
    if k == "turbo" and isinstance(v, str) and v.replace("-", "").isalnum(): print("turbo=" + v)
    if k == "night" and isinstance(v, dict): [print(a + "=" + b) for a, b in v.items() if a in ("Active", "Mode") and isinstance(b, str) and b.isalnum()]' "$b" 2>/dev/null || true)
done
if ((${#found[@]})); then rm -rf -- "${found[@]}"; fi
if [[ -n $own ]]; then rm -rf -- "$own"; fi
rm -rf "$HOME/Library/Containers/com.circuitcamel.cc-notch.widgets.extension" 2>/dev/null || true   # where macOS keeps pictures of the widgets; it may not allow this
rmdir "$HOME/.config/caml" ${XDG_CONFIG_HOME:+"$XDG_CONFIG_HOME/caml"} 2>/dev/null || true   # only if nothing else is in there
if [[ $(uname) == Darwin ]]; then tccutil reset All com.circuitcamel.cc-notch.listener >/dev/null 2>&1 || true; fi   # the permission to hear the sound
echo "Everything is gone. You can delete this folder too."
echo "The sign-ins still exist on the other side: delete the app password in your mail account, and the application at https://discord.com/developers/applications."
