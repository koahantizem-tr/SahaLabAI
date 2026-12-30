import Foundation
import JavaScriptCore

actor Direct {
    static let shared = Direct()
    private var cache: [String:(Date,String)] = [:]
    private var pending: [String:Task<String,Never>] = [:]
    private let code = Bundle.main.url(forResource:"engine",withExtension:"js").flatMap { try? String(contentsOf:$0,encoding:.utf8) }
    private func model<T:Decodable>(_ input:[String:Any]) throws -> T {
        guard let code = code, let context = JSContext(),
              let arg = String(data:try JSONSerialization.data(withJSONObject:input),encoding:.utf8) else {throw URLError(.cannotDecodeContentData)}
        context.evaluateScript(code)
        guard let result = context.objectForKeyedSubscript("run")?.call(withArguments:[arg])?.toString() else {throw URLError(.cannotParseResponse)}
        return try JSONDecoder().decode(T.self,from:Data(result.utf8))
    }
    private func fetch(_ address:String) async -> String {
        if let saved=cache[address], saved.0>Date(){return saved.1}
        if let task=pending[address]{return await task.value}
        let task = Task<String,Never> {
            guard let url=URL(string:address),url.scheme=="https" else {return ""}
            var request=URLRequest(url:url,timeoutInterval:15)
            request.setValue("application/json",forHTTPHeaderField:"Accept")
            do {
                let (data,response)=try await URLSession.shared.data(for:request)
                guard (response as? HTTPURLResponse)?.statusCode==200 else {return ""}
                return String(data:data,encoding:.utf8) ?? ""
            } catch {return ""}
        }
        pending[address]=task
        let value=await task.value
        pending[address]=nil
        cache=cache.filter{$0.value.0>Date()}
        let ttl:TimeInterval=value.isEmpty ? 60 : (address.contains("sportscore.com") ? 60 : 21600)
        cache[address]=(Date().addingTimeInterval(ttl),value)
        return value
    }
    func feed(_ tab:Int) async throws -> Feed {
        let now=Date().timeIntervalSince1970*1000
        let urls:[String]=try model(["tab":tab,"now":now])
        var raw=Array(repeating:"",count:urls.count)
        await withTaskGroup(of:(Int,String).self) { group in
            for (i,url) in urls.enumerated(){group.addTask{(i,await self.fetch(url))}}
            for await (i,result) in group {raw[i]=result}
        }
        try Task.checkCancellation()
        return try model(["tab":tab,"now":now,"raw":raw])
    }
    func detail(_ key:String) async throws -> Stats {
        guard let id=key.split(separator:"|").first else {throw URLError(.badURL)}
        let data=await fetch("https://sportscore.com/api/v1/match/?sport=football&id="+String(id))
        return try model(["key":key,"raw":data])
    }
}
