import SwiftUI

struct ContentView: View {
    @EnvironmentObject private var model: CleanerModel

    var body: some View {
        switch model.phase {
        case .starting:
            ProgressView("Starting…")
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        case .needsTools:
            MessageView(
                symbol: "wrench.and.screwdriver",
                title: "One-time setup: Apple's Command Line Tools",
                text: "Mac Disk Cleaner runs on the Python that comes with Apple's free Command Line Tools. "
                    + "Install them once (about 5 minutes), then click Try Again.") {
                Button("Install Command Line Tools") { model.installCommandLineTools() }
                    .keyboardShortcut(.defaultAction)
                Button("Try Again") { model.start() }
            }
        case .failed(let message):
            MessageView(symbol: "exclamationmark.triangle", title: "Mac Disk Cleaner couldn't start", text: nil) {
                Button("Try Again") { model.start() }
                    .keyboardShortcut(.defaultAction)
            } detail: {
                ScrollView {
                    Text(message)
                        .font(.system(.caption, design: .monospaced))
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(10)
                }
                .frame(maxWidth: 560, maxHeight: 220)
                .background(Color(nsColor: .textBackgroundColor), in: RoundedRectangle(cornerRadius: 8))
            }
        case .ready(let url):
            CleanerWebView(url: url, model: model)
        }
    }
}

private struct MessageView<Buttons: View, Detail: View>: View {
    let symbol: String
    let title: String
    let text: String?
    @ViewBuilder let buttons: Buttons
    @ViewBuilder let detail: Detail

    init(symbol: String, title: String, text: String?, @ViewBuilder buttons: () -> Buttons,
         @ViewBuilder detail: () -> Detail = { EmptyView() }) {
        self.symbol = symbol
        self.title = title
        self.text = text
        self.buttons = buttons()
        self.detail = detail()
    }

    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: symbol)
                .font(.system(size: 44, weight: .light))
                .foregroundStyle(.secondary)
            Text(title).font(.title2.weight(.semibold))
            if let text {
                Text(text)
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: 460)
            }
            detail
            HStack { buttons }.controlSize(.large)
        }
        .padding(40)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
