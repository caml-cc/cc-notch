# cc-notch

A notch for the edge of your screen, on KDE Plasma 6 (Wayland), macOS 12 or later, and Windows 11.

- **Discord calls:** who's in, who's talking, mute, deafen, leave
- **Music** with timed lyrics
- **WhatsApp and Telegram messages** as they arrive (Linux, and Windows if it allows it)
- **Unread mail** from any number of IMAP accounts
- **Calendars** over CalDAV, only ever read: what's coming up, and a reminder before it starts
- A **focus timer** and a **to-do list**
- **Sound:** the volume, which speakers and microphone to use, and which apps are playing, each with its own volume (not on macOS)
- **Clipboard history**, a **file shelf** that collects your screenshots and can give you a link to a file, sound, brightness (Linux, and laptops on Windows) and night light
- **Widgets** for the desktop: music (wide or square), call, focus timer, to-do, messages, mail and calendar

## Install

    ./install.sh                        # installs, starts it, and starts it at login
    ~/.local/bin/cc-notch discord-setup     # once per computer, to link Discord
    ~/.local/bin/cc-notch mail-setup        # once per computer, to read mail
    ~/.local/bin/cc-notch calendar-setup    # once per computer, to read calendars
    ./install.sh remove

If you had it as Lintel, this replaces that copy and moves its settings over.

It tells you if a package is missing. On Linux it uses the Inter font if you have it, which is the closest to Apple's (`sudo dnf install rsms-inter-fonts`). On macOS it needs Python 3.10 or later (`brew install python`).

### Windows 11

Double-click `install.bat`. It installs the notch, starts it, and starts it again when you sign in. Or in a terminal, in this folder:

    .\install.bat
    .\install.bat remove

It needs Python 3.11 or later (`winget install Python.Python.3.13`). Afterwards `cc-notch discord-setup` and `cc-notch mail-setup` work in any new terminal. If something goes wrong, look in `.local\state\cc-notch\cc-notch.log` in your user folder.

### Updating

Hover the notch, press the gear, and go to **Update**. **Check for Updates** looks on GitHub and lists what's new, and **Update Now** installs it. The notch never looks by itself.

It runs `git fetch` in the folder you installed from and then that folder's installer, so keep the folder, and it has to be a git clone rather than a ZIP. Or do it by hand: `git pull`, then the installer again.

If it says the folder has gone a different way than GitHub, run this there, which throws away your own changes, and install again:

    git fetch
    git reset --hard @{upstream}

### Trying the unstable version

New things land on the `unstable` branch first, and come to `main` once they've been tried. To get them early, pick **Unstable** under **Branch** on the Update page and press **Switch Now**. Other branches being worked on show there too once **Check for Updates** has looked. From then on **Check for Updates** follows that branch. To go back, pick **Stable**. Switching leaves the folder alone if you changed files in it.

By hand it's this in the folder you installed from, then the installer again:

    git fetch
    git switch unstable

### Removing it

| | Linux, macOS | Windows |
|---|---|---|
| Keeps your settings and sign-ins | `./install.sh remove` | `.\install.bat remove` |
| Deletes everything | `./uninstall.sh` | double-click `uninstall.bat` |

The second one also deletes the settings, the Discord, mail and calendar sign-ins, the to-do list, the shelf and the log. It shows what it will delete and asks first. It leaves cc-store, your screenshots and the files on your server alone. It asks separately about the notch's folder (`~/cc-notch`, with your downloads and pictures), and keeps it when run with `--yes`.

## Widgets on the desktop

They show the same things as the notch and have working buttons, so the notch has to be running. Besides one for each tab there are:

- **Clock:** the time, the date and the weather, in the notch's dotted numbers; AM or PM only on the 12-hour clock. For the weather, give your town under **Settings > More Settings… > Widgets** (or `cc-notch weather London`). It comes from open-meteo.com.
- **Habits:** a heart for each of the last seven days; press today's when you've done it. Add and remove them under **Settings > More Settings… > Widgets**.
- **Photos:** three of the pictures in `~/cc-notch/Photos`, others each hour. Press them for others now.
- **Countdown:** the days in big dots, with what it's for under them; tap it for the next one. Days until something, added under **Settings > More Settings… > Widgets**: what, and when (`1 March`, `2027-06-10`, `in 12 days`).
- **Water:** glasses today, up to 20, against the goal under Settings > More Settings… > Widgets.
- **Moon:** tonight's moon and the week ahead, worked out on your computer.
- **Mood board:** pictures from your mood board; press for others, or **Open** for the board.
- **Calendar:** wide, with what's coming up on the left and the month on the right, a dot on each day that has something.
- **Music Square:** the cover from edge to edge, with the song and the buttons over it. On both music widgets the lyric fades in as in the notch.

What they keep is in `~/.local/state/cc-notch/desk.json`, readable only by you. macOS's own widgets can't be typed into, so habits and countdowns are added in the notch's settings, or from a terminal: `cc-notch habit Stretch`, `cc-notch countdown Trip 1 March`. Photos isn't among macOS's own, because they may only read what the notch sends them.

- **KDE:** the installer adds them to Plasma like any others. Right-click the desktop, **Add or Manage Widgets**, and search for cc-notch; or press the button under **Settings > More Settings… > Widgets**. They can be resized, and they also go in a panel. They need Plasma 6.3 or later. After an update they change at once, except the first time after this version, which needs one more login.
- **macOS 14 or later:** they're macOS's own. Right-click the desktop, **Edit Widgets**, and search for cc-notch. The installer builds them on your Mac, which needs Xcode from the App Store: install it, open it once, and run `./install.sh` again. Buttons work, but macOS decides how often a widget is drawn again, so a song or a call can take a while to change, and to-dos can't be typed in one. macOS keeps pictures of its widgets on disk, including the mail and events they show.
- **Windows, and a Mac without those:** turn them on under **Settings > Widgets** in the notch, and drag them where you want them. They sit on the desktop behind your windows. They aren't in the system's own widget list, because that only takes apps made for it. Messages isn't there on macOS.

## Linking Discord

1. Create an application at https://discord.com/developers/applications (any name). One works for all your computers.
2. On its OAuth2 page add the redirect `http://localhost` and save. Copy the client ID, and reset the secret to see it.
3. Run `cc-notch discord-setup` and enter both.
4. With Discord open, hover the notch, go to the phone tab, press Connect, and approve in Discord.

The secret and sign-in are kept in `~/.config/caml/cc-notch/discord.json`, readable only by you.

## When the icons go away

The envelope and the speech bubble on the closed notch go away when you look at their tab, and also when you read the message somewhere else:

- **Mail** read on your phone or in a browser: at the next check, which is every 30 seconds for the first five minutes after new mail, and as often as you've set after that.
- **Messages (Linux):** at once, when the app takes its notification back, when you dismiss the notification, or when you open the app's window.

Clicking a message, or its drop-down, opens its app. For Discord (or Vesktop) on Linux that's the app only, not the chat: only Plasma could open the chat.

In the clipboard tab, hover an entry and press × to take it off the list. On Linux Klipper can't forget one, so the notch hides it until you copy it again; taking off the newest also empties the clipboard.

## Linking mail

1. Make an app password in your mail account's security settings. For Gmail that's https://myaccount.google.com/apppasswords.
2. Run `cc-notch mail-setup` and enter your address and that password. It signs in once to check before saving. Run it again for each other account.

The tab shows the unread mail in your inboxes, all accounts together, newest first. Mail you read elsewhere leaves it at the next check.

It only looks: nothing is marked read, moved or deleted. Clicking a message opens it in Gmail on the web, or in Mail on macOS; on Linux other accounts open your mail app. The passwords are kept in `~/.config/caml/cc-notch/mail.json`, readable only by you; `cc-notch mail-remove` takes one account out again. Outlook.com doesn't work, because Microsoft no longer accepts passwords from apps.

## Linking a calendar

Run `cc-notch calendar-setup` and enter one of these. Run it again for each other one.

- **Your server's address**, such as `https://cloud.example.com`, for Nextcloud, Radicale, Baikal and others that speak CalDAV. It finds the calendars itself.
- **An iCloud, Fastmail or Yahoo address**, with an app password from the account's security settings.
- **A private iCal link**, for Google and others that don't let apps sign in with a password. In Google Calendar on the web, open the calendar's settings and copy **Secret address in iCal format**. Google can take hours to put changes in there.

The tab shows the next two weeks. **Settings > More Settings… > Calendars** stops showing single calendars (they stay in your account), **Settings > Alerts** sets how long before an event the notch drops down, and how far it looks ahead and how often it checks are under **Advanced > Content**.

It can only read: the notch has no way to add, change or delete an event, and refuses to send the server any request that would. Events stay in memory. The sign-in or link is kept in `~/.config/caml/cc-notch/calendar.json`, readable only by you; `cc-notch calendar-remove` takes one out again.

## Tools

The wrench tab. Paste a link into it and press **Video** or **Sound**: it saves the best quality there is, shows how far it's got, and a ring on the closed notch that turns into a tick when it's done. The file goes to `~/cc-notch/Downloads`, and onto the shelf. If it fails, hover the red **i** for why, and **Details** shows what yt-dlp said. Videos need [yt-dlp](https://github.com/yt-dlp/yt-dlp): **Get yt-dlp** installs it for you with pip; the best quality also needs ffmpeg. The notch doesn't read your clipboard for this. Hover a video on the shelf and press the film button to make a copy that any video editor takes (needs ffmpeg). **Free up space** empties the apps' caches and the bin, after asking once more. Only save what you're allowed to.

Two buttons there open windows of their own:
- **Draw**: an endless page on blueprint, dark or white paper. Right-drag or hold Space to move around, and use the wheel to zoom. **Save picture** puts it in `~/cc-notch/Drawings`.
- **Mood board**: copy a picture in your browser and press **Paste**, or drop pictures on it. A link to a page, a Pinterest pin or a whole Pinterest board brings in its pictures. Drag them around and size them by the corner. There's a widget for it too.

The folder, `~/cc-notch`, can be moved under **Settings > More Settings… > Folder**. Your settings don't go there.

## To-do list

Press + and type; Enter adds it and Esc stops. Start with a time and it's a reminder too, which drops down from the notch when it's time: `18:00 call mum`, `at 6pm gym`, `in 20 minutes tea`. That's the only time the notch takes the keyboard. You can also add from a terminal:

    cc-notch todo gym at 6

The list is kept in `~/.local/state/cc-notch/todo.json`.

## Links to files

Drag a file or folder onto the notch and drop it on **Get a link**, or hover a file on the shelf and press the link button. It's uploaded to your own server and the link is copied. Dropping on **Keep here** uploads nothing.

Files with a link have a green mark. Pressing × on one deletes it from your server with `cc-store delete`, so the link stops working, and takes it off the shelf. The file on your computer stays.

This runs your [cc-store](https://github.com/caml-cc/cc-store) command, with its settings in `~/.config/caml/cc-store/config.toml`. Without cc-store the notch can't make links; the installer offers to download it. The server at the other end is [fs](https://github.com/caml-cc/fs). Anyone with a link can download the file until the server deletes it.

## What differs on macOS

- Music works with Spotify and Apple Music. macOS doesn't let apps see what other players or browsers are playing.
- While music plays, the closed notch shows only the cover and the bars, plus the lyric if you want it, not the song's title.
- No messages: macOS has no supported way to read another app's notifications.
- The sound tab shows which apps are playing on macOS 14.2 or later, but macOS has no way to set their volume one by one.
- No brightness slider, and the Wi-Fi network's name isn't shown.
- The notch wraps the camera housing when it's at the top centre, and is a plain pill anywhere else.
- The bars beside the song follow the music on macOS 14.2 or later. The installer builds a small app for it with Apple's command line tools, and macOS asks once whether cc-notch may record system audio. Without that they just sway.
- macOS asks before cc-notch may control Spotify or Music, and may ask about the clipboard.

## What differs on Windows

- Music works with anything that shows up in Windows' own media controls, browsers too.
- Messages are read from the notification centre. Windows doesn't promise this to apps installed this way, so the tab only appears if it works. If it doesn't, look under Settings > Privacy & security > Notifications.
- Brightness only works on a laptop's own screen.
- Changing the output or input uses a Windows call that Microsoft doesn't document, as other sound switchers do. If a Windows update ever breaks it, the rest keeps working.
- It hides while an app is fullscreen on its screen, unless you turn on **Stay above fullscreen apps**.
- cc-store has no ready-made Windows version. The installer offers to build it if you have Rust.

## Screenshots

A new screenshot goes on the shelf by itself, and the notch drops down for a moment to show it. Hover to drag it into a chat or get a link to it. It isn't copied, moved or uploaded: the shelf only remembers where it is. The newest five stay, and any with a link; older ones leave the shelf but stay on your computer.

- **macOS** asks once whether cc-notch (it may say Python) can see your Desktop, or whichever folder you save screenshots in. The screenshot arrives when the small picture in the corner of the screen is gone; swipe it away to have it at once.
- **Windows:** Win+Print Screen, and the Snipping Tool while it saves automatically.
- **KDE:** Spectacle only saves when you press Save, unless you turn on saving automatically in its settings. Screenshots that are only copied don't show up.

If you said no, allow it under System Settings > Privacy & Security > Files and Folders. Turn it off under Tabs, or only the drop-down under Alerts.

## Settings

Hover the notch and press the gear. Changes apply at once:

- **Place:** which screen, top or bottom edge, left, centre or right
- **Look:** colour, what the closed notch shows (clock, song, the line being sung)
- **Tabs:** which tabs to show, which apps' messages to show (Linux and Windows), screenshots, lyrics
- **Update:** updates and which branch
- **More Settings…:** opens a window with the rest. **Place** has the fine position, Plasma's panel or the taskbar, and fullscreen apps; **Alerts** what drops down; **Mail** and **Calendars** the accounts, and a switch to show each calendar or not; **Widgets** which are on the desktop; and then, in groups: sizes and corners, colours and light, animations, how it opens and the order of the tabs, what the closed notch shows, lyrics timing, alerts, and how much is kept; the habits, countdowns and weather place for the widgets; and the notch's folder. The round arrow beside a setting puts it back; **Reset These** does a group and **All settings** everything, and both can be undone

They're kept in `~/.config/caml/cc-notch/config.json`. You can edit that too, and what you save applies at once. `DEFAULTS` in `src/core.py` and `src/options.py` list every setting. `message_apps` there takes any app's name, not only the ones in the menu.

Lyrics send the song title, artist and length to lrclib.net; turn them off to stop that. The clock widget asks open-meteo.com for the weather at the place you gave it, and nothing until you've given one.

The bars listen to everything the computer plays, but only while they're on screen and music is playing. The sound is measured and forgotten, never saved or sent. Turn it off under Look > Bars follow the sound.

## Working on it

`./dev.sh` (`dev.ps1` on Windows) runs the checkout. See `CLAUDE.md` for the layout, tests and previews.

## License

Copyright (C) 2027 caml.cc

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. It comes without any warranty. See [LICENSE](LICENSE).
