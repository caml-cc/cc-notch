# Lintel

A notch for the top of your screen, on KDE Plasma 6 (Wayland) and macOS 12 or later.

- **Discord calls:** who's in, who's talking, mute, deafen, leave
- **Music** with timed lyrics
- **WhatsApp and Telegram messages** as they arrive (Linux)
- **Clipboard history**, a **file shelf**, volume, Wi-Fi, brightness (Linux)

## Install

    ./install.sh                        # installs, starts it, and starts it at login
    ~/.local/bin/lintel discord-setup   # once per computer, to link Discord
    ./install.sh remove

It tells you if a package is missing. On macOS it needs Python 3.10 or later (`brew install python`).

## Linking Discord

1. Create an application at https://discord.com/developers/applications (any name). One works for all your computers.
2. On its OAuth2 page add the redirect `http://localhost` and save. Copy the client ID, and reset the secret to see it.
3. Run `lintel discord-setup` and enter both.
4. With Discord open, hover the notch, press Connect, and approve in Discord.

The secret and sign-in are kept in `~/.config/lintel/discord.json`, readable only by you.

## What differs on macOS

- Music works with Spotify and Apple Music. macOS doesn't let apps see what other players or browsers are playing.
- No messages: macOS has no supported way to read another app's notifications.
- No brightness slider, and the Wi-Fi network's name isn't shown.
- macOS asks before Lintel may control Spotify or Music, and may ask about the clipboard.

## Settings

Create `~/.config/lintel/config.json` with any of these, then run `./install.sh` again or restart the service:

    {
      "message_apps": ["whatsapp", "zapzap", "telegram"],
      "lyrics": true,
      "peek_seconds": 5,
      "over_fullscreen": false,
      "screen": ""
    }

- Add `"discord"` to `message_apps` to show Discord messages too (Linux).
- `lyrics` sends the song title, artist and length to lrclib.net. Set it to `false` to stop that.
- `over_fullscreen: true` keeps the notch above fullscreen apps.
- `screen` is a display's name, such as `DP-1`.

## Working on it

`./dev.sh` runs the checkout. See `CLAUDE.md` for the layout, tests and previews.
