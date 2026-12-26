# Mac Disk Cleaner

**Free, open-source disk space cleaner for macOS.** It finds the hidden folders that make System Settings say *“Documents: 403 GB”* — runaway build caches, Xcode leftovers, package-manager caches — and helps you delete them safely.

[![CI](https://github.com/OpenStruct/mac-disk-cleaner/actions/workflows/ci.yml/badge.svg)](https://github.com/OpenStruct/mac-disk-cleaner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2f9e6e.svg)](LICENSE)
![macOS](https://img.shields.io/badge/macOS-12%2B-14212b.svg)
![Dependencies](https://img.shields.io/badge/dependencies-none-14212b.svg)

[Website](https://openstruct.github.io/mac-disk-cleaner/) · [Download](https://github.com/OpenStruct/mac-disk-cleaner/releases/latest) · [Changelog](CHANGELOG.md)

[![Watch the narrated walkthrough](docs/walkthrough-poster.jpg)](https://openstruct.github.io/mac-disk-cleaner/walkthrough.mp4)

▶ **[Watch the narrated walkthrough](https://openstruct.github.io/mac-disk-cleaner/walkthrough.mp4)** (85 s, sound on): scan, find a 42 GB cache in the treemap, delete 99 GB of caches safely.

## Why

macOS lumps everything it can't classify into “Documents” or “System Data”, and Finder hides dot-folders. On the machine this tool was built for, 403 GB of “Documents” turned out to be:

| Where | Size | What it was |
|---|---|---|
| `~/…/storefront/.next` | 162 GB | Next.js dev cache that never stops growing |
| `~/Library/Containers/com.docker.docker` | 84 GB | Unused Docker images and volumes |
| `~/Library/Developer/Xcode/iOS DeviceSupport` | 52 GB | Debug symbols for every iOS version ever plugged in |
| `~/.gradle`, `~/.npm`, `~/go` | 59 GB | Package caches |
| `~/Library/Developer/Xcode/DerivedData` | 20 GB | Xcode build cache |

No single file was big — the space was spread across hundreds of thousands of small ones. Mac Disk Cleaner adds them up for you.

## Install & run

### Mac app

[Download **Mac-Disk-Cleaner.dmg**](https://github.com/OpenStruct/mac-disk-cleaner/releases/latest/download/Mac-Disk-Cleaner.dmg), open it and drag **Mac Disk Cleaner** to Applications. It needs macOS 13 or later and runs natively on Apple silicon and Intel.

Or with [Homebrew](https://brew.sh):

```bash
brew tap openstruct/tap
brew trust --cask openstruct/tap/mac-disk-cleaner-app
brew install --cask mac-disk-cleaner-app
```

The app opens in its own window and stops the cleaner when you quit. Use **File → Scan Folder…** (⌘O) or drop a folder on its Dock icon to scan something other than your home folder. Until releases are notarized, macOS asks you to approve the app once: System Settings → Privacy & Security → **Open Anyway**.

### Command line

With [Homebrew](https://brew.sh):

```bash
brew install openstruct/tap/mac-disk-cleaner
mac-disk-cleaner
```

Or run it straight from the source:

```bash
git clone https://github.com/OpenStruct/mac-disk-cleaner.git
cd mac-disk-cleaner
python3 diskclean.py
```

No git? Download and run the latest release:

```bash
curl -L https://github.com/OpenStruct/mac-disk-cleaner/archive/refs/tags/v1.1.0.tar.gz | tar xz
python3 mac-disk-cleaner-1.1.0/diskclean.py
```

Your browser opens `http://127.0.0.1:8765/?k=…` (the key in the link changes every run and is what lets the page in) and scanning starts. A full home folder (~5 million files) takes a few minutes.

Options: `--port 9000` (`0` picks a free port), `--no-open` (don't open a browser), `--no-scan` (don't scan on launch), `--no-history` (don't remember folder sizes between scans), `--version`.

Both the app and the command line use the `python3` from Apple's Command Line Tools (macOS offers to install them the first time; the app has a button for it).

## What you get

- **Clean up** — every regenerable folder it found, grouped into *safe to delete*, *check first*, and *clean with a command* (for things like Docker, where deleting the folder by hand would break it). When you scan your whole home folder it also lists:
  - **System Data**: local Time Machine snapshots, iPhone and iPad backups, leftover macOS installers;
  - **Apps you haven't opened in 3 months**, with size and last-opened date (Trash only);
  - **Leftovers from deleted apps** in your Library;
  - **Forgotten downloads**: old installers and big files nobody has opened for months.
  - **Git worktrees**: each extra checkout with its branch and uncommitted changes; clean ones are removed with `git worktree remove`.
- **What changed** — compares this scan with the last one, shows which folders grew or shrank, and lets you clear them right there.
- **Explore** — a treemap of any folder, so the 162 GB tile is impossible to miss. Click to drill down; caches that are safe to delete show in green.
- **Largest files** — the 300 biggest files, with Show in Finder, Trash and Delete on each.

![Clean up tab: 71 GB of caches that can be deleted safely](docs/screenshot-cleanup.png)

![What changed tab: 16 GB more since the last scan, mostly a Next.js cache](docs/screenshot-changes.png)

![Explore tab: treemap of a developer folder](docs/screenshot-explore.png)

### What it detects

| Kind | Examples | Marked |
|---|---|---|
| Build output | `.next`, `.nuxt`, `.svelte-kit`, `.turbo`, Flutter `build`, Rust `target`, `.dart_tool` | safe |
| Dependencies | `node_modules`, CocoaPods `Pods`, Gradle project caches | safe |
| Xcode | DerivedData, iOS DeviceSupport | safe |
| Xcode | Archives, Simulators | check first |
| Package caches | npm, Gradle, Go build/modules, pip, pub, app caches in `~/Library/Caches` | safe |
| Big data you chose to keep | LM Studio / Hugging Face models, Android system images, Python venvs, agent worktrees | check first |
| Docker | images, containers, volumes | command: `docker system prune` |
| More caches | Homebrew, Yarn, pnpm, Bun, Cargo, Maven, NuGet, CocoaPods, conda, uv, Playwright, JetBrains, simulator caches | safe |
| Toolchains & models | Android emulators, nvm Node versions, rustup toolchains, Ollama models | check first |
| System Data | Time Machine local snapshots | delete with `tmutil` |
| System Data | iPhone/iPad backups, macOS installers, opened Mail attachments | check first |
| Git worktrees | linked worktrees made by you or coding agents (Claude Code, Cursor, …) | removed with `git worktree remove` when clean |
| Unused apps | apps not opened for 3 months | Trash only |
| Leftovers | app data and containers of apps no longer installed | check first |
| Downloads | installers older than 2 weeks, big files untouched for 3 months | check first |
| Trash | `~/.Trash` | empty |

## Safety

- **Runs only on your Mac.** No account, no telemetry, no network calls. The server listens on `127.0.0.1` only, and the page only loads with a random key created at launch, and every API request needs it, so neither websites nor other programs on your Mac can drive it.
- **Only inside your home folder.** The one exception: unused apps and old macOS installers in `/Applications` can be moved to the Trash (never deleted permanently), and apps protected by macOS, like Safari, are never offered. Core folders (`~/Documents`, `~/Library`, …) can't be removed as a whole, and keychains, iCloud Drive, Mail, Messages, Photos libraries, Docker's data folder and `.git` folders are always refused.
- **Trash or delete — your call.** *Move to Trash* is reversible. *Delete permanently* frees space immediately and is meant for caches.
- **Read the code.** It's one Python file and one HTML file, plus a small Swift wrapper for the app. No dependencies.

Some folders are protected by macOS privacy controls and are skipped (the app tells you how many). To include them, give **Mac Disk Cleaner** (or, for the command line, your terminal app) **Full Disk Access** in System Settings → Privacy & Security.

## How it works

`diskclean.py` walks the folder with `os.scandir` across a thread pool, staying on one volume and never following symlinks. Sizes come from allocated blocks, so sparse files like `Docker.raw` report what they actually use and hard links count once. Small items are folded together to keep memory low. The UI (`index.html`) is plain HTML/CSS/JS served by the same process.

The Mac app (`app/`) is a small SwiftUI wrapper: it starts the bundled `diskclean.py --app` on a free port with the system `python3`, shows the UI in a web view, and holds the cleaner's stdin open so the cleaner exits whenever the app does. Build it with `cd app && xcodegen generate && open MacDiskCleaner.xcodeproj`.

## Contributing

New cleanup rules are the most useful contribution — see [CONTRIBUTING.md](CONTRIBUTING.md). Run the tests with `python3 -m unittest -v test_diskclean`.

## License

[MIT](LICENSE) © OpenStruct. Bundles [Mona Sans](https://github.com/github/mona-sans) under the [SIL Open Font License](static/OFL.txt).
