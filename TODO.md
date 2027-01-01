# To do before the next stable version

No new features until these lists are done: only fixes, and what the lists turn up.

`unstable` gets every change first. `main` is the stable one, and gets what's on `unstable` once it has been tried on real computers. To try `unstable`, see Updating in the README.

Tick a box when it works on a real computer. If something doesn't, leave it open and write what happened under it. What's marked **new** has never run on a real one, so start there.

## Everywhere

- [ ] The installer runs without errors, and the notch comes back after logging out and in
- [ ] Hovering opens it, leaving closes it, and clicks beside it reach the window behind
- [ ] Typing a to-do works, and the keyboard goes back to the app that had it
- [ ] Music: title, cover, play, pause, skip, seeking, and lyrics in time
- [ ] The bars follow the sound
- [ ] Call: who's in, who's talking, mute, deafen, leave
- [ ] Mail: new mail drops down, and reading it elsewhere takes the icon away
- [ ] **new** Calendar: `calendar-setup` with the calendar you really use, the events and times are right, and the reminder comes
- [ ] Focus: the timer runs out with a sound, also after the computer has slept
- [ ] Clipboard: copied text shows up and can be copied again
- [ ] Shelf: dragging a file in and out, a new screenshot, and Get a link
- [ ] Sound: volume, switching output and input
- [ ] Wi-Fi switch, and brightness on a laptop
- [ ] It hides behind fullscreen apps and comes back
- [ ] It's in the right place with a second screen, and after unplugging it
- [ ] Settings > Update finds and installs a new version
- [ ] After a day of use it's still smooth, and isn't using much processor or memory
- [ ] The uninstaller removes everything it lists (do this last)

## Linux (Fedora, Plasma 6)

- [ ] It stays over the top panel, and on Super+D
- [ ] Messages: one drops down, and goes when it's read in the app
- [ ] **new** Sound: each app playing is listed, with its own volume and mute
- [ ] **new** Widgets: all seven are in Add Widgets, work on the desktop, and work in a panel
- [ ] **new** Widgets: Settings > Widgets > Add Widgets opens Plasma's list
- [ ] Widgets come back after logging in again

## macOS

- [ ] It sits around the camera housing and above the menu bar
- [ ] Without a housing, or on another screen, it's a plain pill
- [ ] The pointer becomes an arrow over it, also when coming from a terminal
- [ ] The app in front doesn't turn grey when the notch is clicked
- [ ] **new** The sound helper (`packaging/listener`) builds, asks for permission once, and the bars follow the sound
- [ ] **new** Screenshots land on the shelf, and the question about the folder comes only once
- [ ] **new** Sound: devices have the right names and can be switched; on 14.2 or later the apps playing are listed
- [ ] **new** Widgets sit on the desktop over the icons and under windows, can be dragged, and stay put on every space
- [ ] **new** Widgets: buttons work, and a to-do can be typed

## Windows 11

Nothing here has run on a real Windows yet, only parts of it under Wine.

- [ ] **new** `install.bat` works on a computer that only has Python
- [ ] **new** It draws properly: see-through corners, no black box, no frame
- [ ] **new** It stays over the taskbar when it's at the bottom
- [ ] **new** Music shows up from Spotify and from a browser
- [ ] **new** Messages: Windows asks for permission, and then they drop down
- [ ] **new** Sound: volume, switching devices, and each app's own volume
- [ ] **new** The bars follow the sound
- [ ] **new** Wi-Fi and brightness
- [ ] **new** Widgets can be dragged, stay behind windows, and are still there after Win+D
- [ ] **new** No terminal window flashes up while it runs
- [ ] **new** `cc-notch mail-setup` works in a new terminal
- [ ] **new** `uninstall.bat` removes everything

## Calendar services

Only Radicale has been tried. Tick what you use; the rest can wait.

- [ ] **new** Nextcloud
- [ ] **new** iCloud
- [ ] **new** Google, with the secret link
- [ ] **new** Fastmail or Yahoo
