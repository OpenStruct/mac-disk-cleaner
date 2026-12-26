import AppKit
import SwiftUI
import WebKit

/// Shows the cleaner's interface. Only pages from the local cleaner load here; every other link
/// opens in the default browser.
struct CleanerWebView: NSViewRepresentable {
    let url: URL
    let model: CleanerModel

    func makeCoordinator() -> Coordinator { Coordinator(origin: url, model: model) }

    func makeNSView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        let scripts = config.userContentController
        scripts.add(context.coordinator, name: "copy")
        scripts.add(context.coordinator, name: "fullDiskAccess")
        let view = WKWebView(frame: .zero, configuration: config)
        view.navigationDelegate = context.coordinator
        view.uiDelegate = context.coordinator
        view.allowsBackForwardNavigationGestures = false
        view.setValue(false, forKey: "drawsBackground")   // no white flash in dark mode
        #if DEBUG
        if #available(macOS 13.3, *) { view.isInspectable = true }
        #endif
        model.webView = view
        model.pageWillReload()
        view.load(URLRequest(url: url))
        return view
    }

    func updateNSView(_ view: WKWebView, context: Context) {}

    static func dismantleNSView(_ view: WKWebView, coordinator: Coordinator) {
        view.configuration.userContentController.removeAllScriptMessageHandlers()
    }

    final class Coordinator: NSObject, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler {
        let origin: URL
        let model: CleanerModel

        init(origin: URL, model: CleanerModel) {
            self.origin = origin
            self.model = model
        }

        private func isLocal(_ url: URL?) -> Bool {
            guard let url else { return false }
            return url.scheme == origin.scheme && url.host == origin.host && url.port == origin.port
        }

        func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                     decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
            if isLocal(action.request.url) || action.request.url?.scheme == "about" {
                decisionHandler(.allow)
            } else {
                if let url = action.request.url { NSWorkspace.shared.open(url) }
                decisionHandler(.cancel)
            }
        }

        func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                     for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
            if let url = action.request.url { NSWorkspace.shared.open(url) }   // target="_blank" links
            return nil
        }

        func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
            Task { @MainActor in model.pageDidLoad() }
        }

        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            Task { @MainActor in model.pageWillReload() }
            webView.reload()
        }

        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            guard isLocal(message.frameInfo.request.url) else { return }
            switch message.name {
            case "copy":
                guard let text = message.body as? String else { return }
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(text, forType: .string)
            case "fullDiskAccess":
                Task { @MainActor in model.openFullDiskAccessSettings() }
            default:
                break
            }
        }
    }
}
