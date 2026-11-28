![screenshot.png](_assets/screenshot.png)

# OMS Browser

A desktop browser for working across multiple Microsoft admin accounts.

Uses the embedded Chromium view in Qt WebEngine.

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
