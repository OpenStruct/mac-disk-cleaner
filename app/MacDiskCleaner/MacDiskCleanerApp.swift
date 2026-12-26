import AppKit
import SwiftUI

@main
struct MacDiskCleanerApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @ObservedObject private var model = CleanerModel.shared

    var body: some Scene {
        Window("Mac Disk Cleaner", id: "main") {
            ContentView()
                .environmentObject(model)
                .frame(minWidth: 860, minHeight: 600)
        }
        .defaultSize(width: 1180, height: 840)
        .commands {
            CommandGroup(replacing: .newItem) {
                Button("Scan Home Folder") { model.scan(path: nil) }
                    .keyboardShortcut("h", modifiers: [.command, .shift])
                Button("Scan Folder…") { model.chooseFolder() }
                    .keyboardShortcut("o")
                Button("Scan Again") { model.rescan() }
                    .keyboardShortcut("r")
            }
            CommandGroup(after: .appSettings) {
                Button("Grant Full Disk Access…") { model.openFullDiskAccessSettings() }
            }
            CommandGroup(replacing: .help) {
                Button("Mac Disk Cleaner Website") { open("https://openstruct.github.io/mac-disk-cleaner/") }
                Button("Source Code on GitHub") { open("https://github.com/OpenStruct/mac-disk-cleaner") }
                Button("Report an Issue") { open("https://github.com/OpenStruct/mac-disk-cleaner/issues") }
            }
        }
    }

    private func open(_ link: String) {
        if let url = URL(string: link) { NSWorkspace.shared.open(url) }
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        CleanerModel.shared.start()
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationWillTerminate(_ notification: Notification) {
        CleanerModel.shared.stop()
    }

    /// Folders dropped on the Dock icon or opened with "Open With" are scanned.
    func application(_ application: NSApplication, open urls: [URL]) {
        guard let folder = urls.first(where: { $0.hasDirectoryPath }) else { return }
        CleanerModel.shared.scan(path: folder.path)
    }
}
