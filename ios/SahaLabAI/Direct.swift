import UIKit
import WebKit

final class Bridge: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction, decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url = action.request.url else {decisionHandler(.cancel);return}
        if url.isFileURL && url.lastPathComponent == "radar.html" {decisionHandler(.allow);return}
        if action.navigationType == .linkActivated && url.scheme == "https" {UIApplication.shared.open(url)}
        decisionHandler(.cancel)
    }
    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage) {
        guard message.frameInfo.isMainFrame, let body = message.body as? [String:Any],
              let id = body["id"] as? Int, let address = body["url"] as? String,
              let url = URL(string:address),url.scheme=="https",
              ["sportscore.com","api.openligadb.de","raw.githubusercontent.com"].contains(url.host ?? "") else {return}
        var req = URLRequest(url:url,cachePolicy:.reloadIgnoringLocalCacheData,timeoutInterval:14)
        req.setValue("application/json",forHTTPHeaderField:"Accept")
        URLSession.shared.dataTask(with:req) { [weak view = message.webView] data,response,_ in
            let status = (response as? HTTPURLResponse)?.statusCode ?? 0
            let value = status == 200 ? (data?.base64EncodedString() ?? "") : ""
            DispatchQueue.main.async {
                view?.evaluateJavaScript("receive(\(id),\(status),'\(value)')",completionHandler:nil)
            }
        }.resume()
    }
}
