# Changelog

## 1.1.0 — 2026-12-26

- **Mac app.** `Mac Disk Cleaner.app` runs the same cleaner in its own window: Dock icon, menus (Scan Folder… ⌘O, Scan Again ⌘R), drop a folder on the icon to scan it, and the cleaner stops when you quit. It can be given Full Disk Access by itself instead of your terminal. Download the DMG from the release. The command line keeps working as before.
- **System Data.** Lists local Time Machine snapshots (deleted with `tmutil` after you confirm; macOS asks for your password if needed), iPhone and iPad backups with device name and date, leftover macOS installers, device software updates and opened Mail attachments.
- **Apps you don't use.** Apps in Applications you haven't opened for 3 months, with size and last-opened date. They can only be moved to the Trash, never deleted outright, and apps protected by macOS are never offered.
- **Leftovers from deleted apps.** App data and containers in your Library whose app (and every other app from the same developer) is gone.
- **Forgotten downloads.** Installers older than two weeks and big files in Downloads untouched for 3 months.
- **More developer caches.** Homebrew, Yarn, pnpm, Bun, Cargo, Maven, NuGet, CocoaPods, conda, uv, Playwright, Puppeteer, JetBrains, SwiftUI previews, simulator caches, watchOS/tvOS/visionOS DeviceSupport, Android emulators, nvm, rustup and Ollama.
- **Git worktrees.** Every linked worktree under the scanned folder (yours, Claude Code's, Cursor's…) is listed with its branch, last commit and uncommitted changes. Clean ones are removed with `git worktree remove`, which keeps the branch; ones with uncommitted work, or a detached checkout whose commits are on no branch, are listed but can't be removed. Replaces the old whole-folder `.claude/worktrees` item.
- **Clear from What changed.** Folders that grew can be moved to the Trash or deleted right from the What changed tab.
- **What changed.** Each scan is compared with the previous scan of the same folder, showing the folders that grew or shrank most. Sizes are kept in `~/Library/Application Support/Mac Disk Cleaner/history.json`; `--no-history` turns this off.
- New options: `--port 0` picks a free port, `--no-history`.
- Security: the page (which carries the API token) now only loads with the per-run key in its URL, so other programs on the Mac can't read the token and act with the cleaner's disk access. The command line prints and opens that link; the app passes its key over a private pipe and runs Python in isolated mode with a minimal environment. Git only runs in repositories whose own config holds nothing but known-harmless settings (an allowlist), pinned to the checked folders, with hooks, fsmonitor, signatures and network fetches off; anything else is listed but never touched.

## 1.0.0 — 2026-10-18

First public release.

- Local web app: scans any folder with parallel `scandir`, measuring real on-disk size (allocated blocks, hard links counted once).
- **Clean up** tab: finds `.next`, `node_modules`, Flutter `build` / `.dart_tool`, Rust `target`, CocoaPods, Xcode DerivedData / iOS DeviceSupport / Archives, Gradle / npm / Go / pip / pub caches, app caches, Docker, simulators and the Trash. Each is marked safe or check-first.
- **Explore** tab: squarified treemap plus sorted list, drill into any folder.
- **Largest files** tab: the 300 biggest files.
- Move to Trash or delete permanently; core folders, keychains, iCloud Drive, Mail, Photos, Docker data and `.git` are refused.
- Binds to 127.0.0.1 only, per-run token on every API call, Host header check.
- No dependencies beyond Python 3's standard library. Mona Sans font bundled (OFL).
