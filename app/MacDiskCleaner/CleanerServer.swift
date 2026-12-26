import Foundation
import Security

/// Runs the bundled diskclean.py with the Mac's own python3 on a free local port.
///
/// The cleaner reads its stdin until it closes, so it exits on its own whenever this app quits
/// or crashes: no server is ever left running in the background.
final class CleanerServer {
    struct StartError: LocalizedError {
        let message: String
        var errorDescription: String? { message }
    }

    private let process = Process()
    /// Secret for this run: unlocks the page and the cleaner's API. Sent over stdin, never argv or env.
    let key: String = {
        var bytes = [UInt8](repeating: 0, count: 32)
        _ = SecRandomCopyBytes(kSecRandomDefault, bytes.count, &bytes)
        return Data(bytes).base64EncodedString()
            .replacingOccurrences(of: "+", with: "-").replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }()
    private let stdin = Pipe()
    private let lock = NSLock()
    private var output = ""
    private var errors = ""
    private var started = false
    private var stopping = false

    func start(ready: @escaping (Result<URL, Error>) -> Void, onExit: @escaping (String) -> Void) {
        guard let folder = Bundle.main.resourceURL?.appendingPathComponent("cleaner"),
              FileManager.default.fileExists(atPath: folder.appendingPathComponent("diskclean.py").path) else {
            ready(.failure(StartError(message: "The app is incomplete: its cleaner files are missing. Download it again.")))
            return
        }
        process.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        // -I: isolated mode, so PYTHONPATH, PYTHONSTARTUP, user site-packages and the current folder can't
        // inject code into a process that may hold this app's Full Disk Access. -B: no .pyc in the bundle.
        // -u: unbuffered, so the READY line arrives at once.
        process.arguments = ["-I", "-B", "-u", folder.appendingPathComponent("diskclean.py").path,
                             "--app", "--port", "0", "--no-scan"]
        process.currentDirectoryURL = FileManager.default.homeDirectoryForCurrentUser
        // A fixed, minimal environment instead of whatever launched the app.
        let inherited = ProcessInfo.processInfo.environment
        var env = ["PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8"]
        for name in ["HOME", "USER", "LOGNAME", "TMPDIR"] { env[name] = inherited[name] }
        process.environment = env

        let out = Pipe(), err = Pipe()
        process.standardInput = stdin
        process.standardOutput = out
        process.standardError = err

        var answered = false
        let answer: (Result<URL, Error>) -> Void = { [weak self] result in
            guard let self else { return }
            self.lock.lock()
            let first = !answered
            answered = true
            if case .success = result { self.started = true }
            self.lock.unlock()
            if first { ready(result) }
        }

        out.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let chunk = handle.availableData
            guard let self, !chunk.isEmpty else { handle.readabilityHandler = nil; return }
            self.lock.lock()
            self.output += String(decoding: chunk, as: UTF8.self)
            let text = self.output
            self.lock.unlock()
            if let line = text.split(separator: "\n").first(where: { $0.hasPrefix("MDC_READY ") }),
               var parts = URLComponents(string: String(line.dropFirst("MDC_READY ".count))),
               parts.host == "127.0.0.1" {
                parts.queryItems = [URLQueryItem(name: "k", value: self.key)]
                if let url = parts.url { answer(.success(url)) }
            }
        }
        err.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let chunk = handle.availableData
            guard let self, !chunk.isEmpty else { handle.readabilityHandler = nil; return }
            self.lock.lock()
            self.errors = String((self.errors + String(decoding: chunk, as: UTF8.self)).suffix(4000))
            self.lock.unlock()
        }
        process.terminationHandler = { [weak self] p in
            guard let self else { return }
            self.lock.lock()
            let (wasStarted, stopping, log) = (self.started, self.stopping, self.errors)
            self.lock.unlock()
            if stopping { return }
            let message = "The cleaner stopped (exit code \(p.terminationStatus))." +
                (log.isEmpty ? "" : "\n\n" + log.trimmingCharacters(in: .whitespacesAndNewlines))
            if wasStarted { onExit(message) } else { answer(.failure(StartError(message: message))) }
        }

        do {
            try process.run()
            stdin.fileHandleForWriting.write(Data((key + "\n").utf8))
        } catch {
            answer(.failure(StartError(message: "Couldn't run /usr/bin/python3: \(error.localizedDescription)")))
            return
        }
        DispatchQueue.global().asyncAfter(deadline: .now() + 30) { [weak self] in
            guard let self else { return }
            self.lock.lock()
            let started = self.started
            self.lock.unlock()
            if !started {
                answer(.failure(StartError(message: "The cleaner didn't start within 30 seconds.")))
                self.stop()
            }
        }
    }

    func stop() {
        lock.lock()
        stopping = true
        lock.unlock()
        try? stdin.fileHandleForWriting.close()
        if process.isRunning { process.terminate() }
    }
}
