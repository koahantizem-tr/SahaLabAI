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
              let id = body["id"] as? Int else {return}
        if let op = body["op"] as? String {
            if op == "goals" { Goals.configure(body["value"] as? String ?? "", id:id, page:message.webView); return }
            ai(id,op,body["value"] as? String ?? "",message.webView)
            return
        }
        guard let address = body["url"] as? String,
              let url = URL(string:address),url.scheme=="https",
              ["sahalabai.onrender.com","sportscore.com","api.openligadb.de","raw.githubusercontent.com"].contains(url.host ?? "") else {return}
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

import Security

private func vault(_ op:String, _ value:String, _ account:String="nvidia") -> String? {
    let base:[String:Any] = [
        kSecClass as String:kSecClassGenericPassword,
        kSecAttrService as String:"tr.sahalab.ai.nim",
        kSecAttrAccount as String:account
    ]
    var query = base
    if op == "erase" {
        let status = SecItemDelete(base as CFDictionary)
        return status == errSecSuccess || status == errSecItemNotFound ? "ok" : nil
    }
    if op == "save" {
        let data = Data(value.utf8)
        query[kSecValueData as String] = data
        query[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        var status = SecItemAdd(query as CFDictionary,nil)
        if status == errSecDuplicateItem {
            status = SecItemUpdate(base as CFDictionary,[kSecValueData as String:data] as CFDictionary)
        }
        return status == errSecSuccess ? "ok" : nil
    }
    query[kSecReturnData as String] = true
    var out:CFTypeRef?
    guard SecItemCopyMatching(query as CFDictionary,&out)==errSecSuccess,let data = out as? Data else {return nil}
    return String(data:data,encoding:.utf8)
}

extension Bridge: URLSessionTaskDelegate {
    func urlSession(_ session:URLSession, task:URLSessionTask, willPerformHTTPRedirection response:HTTPURLResponse, newRequest request:URLRequest, completionHandler:@escaping (URLRequest?)->Void) {
        completionHandler(nil)
    }

    func ai(_ id:Int,_ op:String,_ value:String,_ page:WKWebView?) {
        let reply: (Int,Data?)->Void = { [weak page] code,data in
            let b64 = data?.base64EncodedString() ?? ""
            DispatchQueue.main.async {
                page?.evaluateJavaScript("receive(\(id),\(code),'\(b64)')",completionHandler:nil)
            }
        }
        if op == "journal" || op == "license" {
            let token:String
            let payload:String
            if op == "license" {
                if let saved = vault("read","","installation10") {token=saved}
                else {
                    var bytes=[UInt8](repeating:0,count:32)
                    guard SecRandomCopyBytes(kSecRandomDefault,32,&bytes)==errSecSuccess else {reply(0,nil);return}
                    token=bytes.map{String(format:"%02x",$0)}.joined()
                    guard vault("save",token,"installation10")=="ok" else {reply(0,nil);return}
                }
                payload=value
            } else {
                guard let split = value.firstIndex(of:"|") else {reply(400,nil);return}
                token=String(value[..<split])
                payload=String(value[value.index(after:split)...])
            }
            var post=URLRequest(url:URL(string:"https://sahalabai.onrender.com/v1/journal")!,timeoutInterval:55)
            post.httpMethod="POST"
            post.setValue("Bearer "+token,forHTTPHeaderField:"Authorization")
            post.setValue("application/json",forHTTPHeaderField:"Content-Type")
            post.httpBody=Data(payload.utf8)
            let client=URLSession(configuration:.ephemeral,delegate:self,delegateQueue:nil)
            client.dataTask(with:post){data,response,_ in
                let status=(response as? HTTPURLResponse)?.statusCode ?? 0
                reply(status,status==200 ? data : nil)
            }.resume()
            client.finishTasksAndInvalidate()
            return
        }
        guard let key = vault(op,value) else { reply(0,Data("missing".utf8));return }
        guard op == "ask" else {reply(200,Data("ok".utf8));return}
        var req = URLRequest(url:URL(string:"https://integrate.api.nvidia.com/v1/chat/completions")!,timeoutInterval:55)
        req.httpMethod="POST"
        req.setValue("application/json",forHTTPHeaderField:"Content-Type")
        req.setValue("Bearer "+key,forHTTPHeaderField:"Authorization")
        req.httpBody=Data(value.utf8)
        let session=URLSession(configuration:.ephemeral,delegate:self,delegateQueue:nil)
        session.dataTask(with:req){data,response,_ in
            let status=(response as? HTTPURLResponse)?.statusCode ?? 0
            reply(status,status==200 ? data : Data("http-\(status)".utf8))
        }.resume()
        session.finishTasksAndInvalidate()
    }
}
