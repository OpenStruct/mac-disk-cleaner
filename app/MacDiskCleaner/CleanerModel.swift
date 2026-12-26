import AppKit
import WebKit

/// Owns the bundled cleaner process and the web view that shows its interface.
@MainActor
final class CleanerModel: ObservableObject {
    static let shared = CleanerModel()

    enum Phase: Equatable {
        case starting
        case needsTools
        case failed(String)
        case ready(URL)
    }

    @Published private(set) var phase: Phase = .starting
    weak var webView: WKWebView?
    private var server: CleanerServer?
    private var pageLoaded = false
    private var pendingScript: String?

    var isReady: Bool { if case .ready = phase { return true } else { return false } }

    func start() {
        server?.stop()
        pageLoaded = false
        guard Self.commandLineToolsInstalled() else {
            phase = .needsTools
            return
        }
        phase = .starting
        let server = CleanerServer()
        self.server = server
        server.start { [weak self] result in
            Task { @MainActor in
                guard let self, self.server === server else { return }
                switch result {
                case .success(let url): self.phase = .ready(url)
                case .failure(let error): self.phase = .failed(error.localizedDescription)
                }
            }
        } onExit: { [weak self] message in
            Task { @MainActor in
                guard let self, self.server === server else { return }
                self.phase = .failed(message)
            }
        }
    }

    func stop() {
        server?.stop()
        server = nil
    }

    // MARK: Commands from the menus

    /// Scan a folder, or the home folder when path is nil.
    func scan(path: String?) {
        let arg = path.map { Self.jsString($0) } ?? "HOME"
        run("showTab('clean'); startScan(\(arg));")
    }

    func rescan() {
        run("startScan(($('#root').value || '').trim() || HOME);")
    }

    func chooseFolder() {
        let panel = NSOpenPanel()
        panel.canChooseDirectories = true
        panel.canChooseFiles = false
        panel.allowsMultipleSelection = false
        panel.directoryURL = FileManager.default.homeDirectoryForCurrentUser
        panel.prompt = "Scan"
        panel.message = "Choose a folder to scan."
        if panel.runModal() == .OK, let url = panel.url {
            scan(path: url.path)
        }
    }

    func openFullDiskAccessSettings() {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles") {
            NSWorkspace.shared.open(url)
        }
    }

    func installCommandLineTools() {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/xcode-select")
        p.arguments = ["--install"]
        try? p.run()
    }

    // MARK: Web view

    func pageDidLoad() {
        pageLoaded = true
        if let script = pendingScript {
            pendingScript = nil
            webView?.evaluateJavaScript(script)
        }
    }

    func pageWillReload() { pageLoaded = false }

    private func run(_ script: String) {
        if pageLoaded, let webView {
            webView.evaluateJavaScript(script)
        } else {
            pendingScript = script     // runs once the page has loaded
        }
    }

    static func jsString(_ s: String) -> String {
        let data = try? JSONSerialization.data(withJSONObject: [s])
        let array = data.flatMap { String(data: $0, encoding: .utf8) } ?? "[\"\"]"
        return String(array.dropFirst().dropLast())
    }

    /// /usr/bin/python3 is a stub until Apple's Command Line Tools (or Xcode) are installed.
    static func commandLineToolsInstalled() -> Bool {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/xcode-select")
        p.arguments = ["-p"]
        p.standardOutput = Pipe()
        p.standardError = Pipe()
        guard (try? p.run()) != nil else { return false }
        p.waitUntilExit()
        return p.terminationStatus == 0
    }
}
