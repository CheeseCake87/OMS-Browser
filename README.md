![screenshot_28_11_26.png](_assets/screenshot_28_11_26.png)

# OMS Browser

A desktop browser for working across multiple Microsoft admin accounts.

No more switching between Microsoft accounts using the awful 
top right "switch accounts" method.

Each added profile in the OMS Browser adds a unique folder in 
the `oms-browser-data/` folder. In that folder the log in 
sessions and open tabs are saved given you a super faster 
account switching experience.

It's essentially the same as switching profiles on Chrome
(or other profile enabled browsers) - but this one is scoped 
to prioritise that profile switching.

The library is MIT licensed, so feel free to look 
over the code to make sure it's safe. I know IT service providers 
are paranoid about security, and are often scared of code.

Or you could prompt your AI to look over it for you. Here's a prompt:

```
Look over the code in this repo https://github.com/CheeseCake87/OMS-Browser 
and tell me if it is secure.
```

```sh
uv sync
uv run oms-browser
```

All data is stored in an `oms-browser-data/` folder:

| How it's run                                                             | Data folder                                                                                                                |
|--------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------|
| From source (`uv run oms-browser`)                                       | `oms-browser-data/` in the directory you launch from                                                                       |
| macOS app                                                                | `oms-browser-data/` next to `OMS Browser.app` (this will be in the Applications folder)                                    |
| Windows app (per-user install)                                           | `oms-browser-data\` in the install folder, `%LOCALAPPDATA%\Programs\OMS Browser`                                           |
| Linux AppImage                                                           | `oms-browser-data/` next to the `.AppImage`                                                                                |
| Linux system package (.deb/.rpm), or any app whose folder isn't writable | the OS app-data folder: `~/.local/share/OMS Browser`, `%APPDATA%\OMS Browser`, `~/Library/Application Support/OMS Browser` |

### Choosing where profile data is kept

Click **Settings** (or press ⌘, / Ctrl+,) to choose a different profile data
folder, for example one on an encrypted drive (BitLocker, FileVault or a
VeraCrypt volume), and to set the start page for new profiles.

- The new folder is used the next time OMS Browser starts. You can move your
  existing profiles there; they're copied, then deleted from the old folder.
- If the chosen folder can't be found at startup (for example, the encrypted
  drive isn't unlocked yet), OMS Browser asks you to try again, use the default
  folder, or quit. It never creates the folder itself.
- The setting is saved in `settings.json` in the default data folder above.
  Without it, OMS Browser works exactly as before.

> **Don't keep profile data in OneDrive, iCloud Drive, Dropbox, Google Drive or
> any other synced folder.** It holds your signed-in admin sessions, and anyone
> with a copy can use them without a password or MFA. OMS Browser warns you if
> the folder looks synced.

### Startup PIN

In **Settings**, click **Set PIN…** to make OMS Browser ask for a PIN (4–32
digits) every time it starts. Each wrong PIN makes you wait longer before the
next try, up to 30 seconds.

- The PIN is saved only as a salted scrypt hash in `settings.json`, never as
  plain text.
- It stops someone opening OMS Browser on a computer that's already unlocked.
  It **doesn't** encrypt your profile data: anyone who can read the data folder
  can still copy the signed-in sessions. Keep the folder on an encrypted drive
  as well.
- Forgot your PIN? Quit OMS Browser, open `settings.json` in the default data
  folder, change the `"pin_hash"` value to `null`, and start it again.

## Building

Briefcase is a dev dependency, so `uv sync` installs it.

```sh
uv run briefcase build            # build the app for this OS
uv run briefcase run              # build if needed, then launch it
uv run briefcase package          # make an installer (see below)
uv run briefcase update           # copy code changes into an existing build
```

| OS            | Output                           | Notes                                                                                                                                                                                         |
|---------------|----------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| macOS 14+     | `OMS Browser.app`, `.dmg`        | Universal (Apple Silicon + Intel). Use `briefcase package --adhoc-sign` for a local, unsigned .dmg; sharing with others needs an Apple Developer ID to sign and notarize.                     |
| Windows 10/11 | `.msi` installer (or `-p zip`)   | Briefcase downloads WiX (the MSI tool) itself. Installs per user, so the app's folder is writable.                                                                                            |
| Linux         | `.deb` / `.rpm` / `.pkg.tar.zst` | `uv run briefcase package linux system --target ubuntu:24.04` (or `fedora:41`, `archlinux:latest`, …) builds in Docker for that distro. The package's CPU matches the machine that builds it. |

Build output goes to `build/` and installers to `dist/`

## Releases

Already built releases can be found on the releases link.
