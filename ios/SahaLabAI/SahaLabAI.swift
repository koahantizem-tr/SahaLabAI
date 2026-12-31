import SwiftUI
import WebKit

@main
struct SahaLabAI: App {
    @UIApplicationDelegateAdaptor(GoalDelegate.self) var delegate
    @Environment(\.scenePhase) private var phase
    var body: some Scene {
        WindowGroup {
            Radar().background(Color(red:0.031,green:0.059,blue:0.102).ignoresSafeArea())
                .onAppear { UIApplication.shared.isIdleTimerDisabled = phase == .active }
                .onChange(of: phase) { state in
                    UIApplication.shared.isIdleTimerDisabled = state == .active
                    if state == .background { Goals.schedule() }
                }
                .onDisappear { UIApplication.shared.isIdleTimerDisabled = false }
        }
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
