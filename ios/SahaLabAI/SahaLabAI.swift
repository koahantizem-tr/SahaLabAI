import SwiftUI
import WebKit

@main
struct SahaLabAI: App {
    @UIApplicationDelegateAdaptor(GoalDelegate.self) var delegate
    var body: some Scene {
        WindowGroup { Radar().preferredColorScheme(.dark).background(Color(red:0.031,green:0.059,blue:0.102).ignoresSafeArea()) }
    }
}

struct Radar: UIViewRepresentable {
    func makeCoordinator() -> Bridge { Bridge() }
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.userContentController.add(context.coordinator, name:"data")
        let view = WKWebView(frame:.zero,configuration:config)
        view.navigationDelegate = context.coordinator
        view.isOpaque = false
        view.backgroundColor = .clear
        view.scrollView.contentInsetAdjustmentBehavior = .never
        view.scrollView.bounces = false
        if let page = Bundle.main.url(forResource:"radar",withExtension:"html") {
            view.loadFileURL(page,allowingReadAccessTo:page.deletingLastPathComponent())
        }
        return view
    }
    func updateUIView(_ view:WKWebView, context:Context) {}
}
