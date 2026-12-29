import SwiftUI
import Foundation

@main
struct SahaLabAI: App {
    var body: some Scene {
        WindowGroup { Board().preferredColorScheme(.dark).tint(.mint) }
    }
}

struct SourceStatus: Decodable {
    let source: String
    let error: String
}
struct Fixture: Decodable {
    let home, away, league, label, summary, url: String
    let detail: String?
    let sources: [String]
}
struct Feed: Decodable {
    let partial: Bool
    let matches: [Fixture]
    let feeds: [SourceStatus]
}
struct Stats: Decodable { let summary: String }

func read<T: Decodable>(_ address: String) async throws -> T {
    guard let url = URL(string: address), url.scheme == "https", url.host != nil
    else { throw URLError(.badURL) }
    let request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 90)
    let (data, response) = try await URLSession.shared.data(for: request)
    guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
    return try JSONDecoder().decode(T.self, from: data)
}

struct Board: View {
    @AppStorage("server") private var server = ""
    @Environment(\.scenePhase) private var phase
    @State private var draft = ""
    @State private var config = false
    @State private var selection = 0
    @State private var query = ""
    @State private var feed: Feed?
    @State private var message = ""
    @State private var revision = 0
    private let paths = ["live", "today", "tomorrow"]
    private var root: String {
        draft.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
    }
    private var valid: Bool {
        guard let u = URLComponents(string: root) else { return false }
        return u.scheme == "https" && !(u.host ?? "").isEmpty && u.path.isEmpty &&
            u.query == nil && u.fragment == nil && u.user == nil && u.password == nil
    }
    private var filtered: [Fixture] {
        (feed?.matches ?? []).filter {
            query.isEmpty || [$0.home, $0.away, $0.league].joined(separator:" ").localizedCaseInsensitiveContains(query)
        }
    }
    private var job: String { server + paths[selection] + String(revision) + (phase == .active ? "active" : "paused") }
    var body: some View {
        NavigationStack {
            VStack(spacing: 10) {
                Picker("Liste", selection: $selection) {
                    Text("● Canlı").tag(0)
                    Text("Bugün").tag(1)
                    Text("Yarın").tag(2)
                }.pickerStyle(.segmented).padding(.horizontal)
                TextField("Takım veya lig ara",text:$query).textFieldStyle(.roundedBorder).padding(.horizontal)
                HStack {
                    Link("Powered by SportScore",destination: URL(string:"https://sportscore.com/")!)
                    Spacer()
                    Text("TSİ · " + String(filtered.count) + " maç")
                }.font(.footnote).padding(.horizontal)
                if server.isEmpty {
                    Button("Sunucuyu bağla") { config = true }.buttonStyle(.borderedProminent)
                }
                if !message.isEmpty { Text(message).font(.footnote).foregroundStyle(.secondary) }
                List {
                    ForEach(Array(filtered.enumerated()), id: \.offset) { entry in
                        MatchCard(match:entry.element,server:server)
                            .id(server + entry.element.url + entry.element.label)
                    }
                    Section {
                        Link("OpenFootball",destination:URL(string:"https://github.com/openfootball/football.json")!)
                        Link("OpenLigaDB · ODbL",destination:URL(string:"https://openligadb.de/lizenz")!)
                        Text("İY ve MS skorları model tahminidir. 1/X/2 ev, beraberlik ve deplasman olasılıklarını gösterir.")
                            .font(.caption)
                    }
                }.refreshable { revision += 1 }
            }
            .navigationTitle("SahaLabAI")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                Button { draft=server; config=true } label: { Image(systemName:"gearshape") }
            }
            .task(id:job) {
                guard phase == .active else {return}
                feed=nil
                guard !server.isEmpty else {message="";return}
                message="Maçlar yükleniyor…"
                while !Task.isCancelled {
                    do {
                        let result: Feed = try await read(server + "/feed/" + paths[selection])
                        try Task.checkCancellation()
                        feed=result
                        if result.feeds.allSatisfy({$0.error != ""}) {message="Kaynaklara ulaşılamadı"}
                        else if result.partial {message="Bazı kaynaklar eksik"}
                        else {message=result.matches.isEmpty ? "Bu listede maç yok" : ""}
                    } catch {
                        if Task.isCancelled {return}
                        feed=nil
                        message="Sunucuya ulaşılamadı. Adresi kontrol edin."
                    }
                    do {try await Task.sleep(nanoseconds: selection==0 ? 60_000_000_000 : 300_000_000_000)}
                    catch {return}
                }
            }
            .sheet(isPresented:$config) {
                NavigationStack {
                    Form {
                        Section("Render HTTPS adresi") {
                            TextField("https://…onrender.com",text:$draft)
                                .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                            Button("Kaydet ve bağlan") {server=root; revision+=1; config=false}.disabled(!valid)
                        }
                    }.navigationTitle("Sunucu").toolbar { Button("Kapat") {config=false} }
                }
            }
        }
    }
}

struct MatchCard: View {
    let match: Fixture
    let server: String
    @State private var info=""
    @State private var busy=false
    var body: some View {
        VStack(alignment:.leading,spacing:8) {
            Text(match.league).font(.caption).foregroundStyle(.secondary)
            HStack {
                VStack(alignment:.leading) {Text(match.home); Text(match.away)}.font(.headline)
                Spacer()
                Text(match.label).foregroundStyle(.mint).bold()
            }
            if !match.summary.isEmpty { Text(match.summary).font(.subheadline) }
            HStack {
                Text(match.sources.joined(separator:" · ")).font(.caption)
                Spacer()
                if let link=URL(string:match.url),link.scheme=="https" {
                    Link("Kaynak",destination:link).font(.caption).buttonStyle(.borderless)
                }
            }
            if let key=match.detail {
                Button(busy ? "Yükleniyor…" : "İstatistikler") {
                    busy=true
                    Task {
                        defer {busy=false}
                        do {
                            let result:Stats=try await read(server + "/detail/" + key)
                            info=result.summary
                        } catch { info="Detay alınamadı. Listeyi yenileyin." }
                    }
                }.buttonStyle(.borderless).disabled(busy)
                if !info.isEmpty {Text(info).font(.footnote)}
            }
        }.padding(.vertical,5)
    }
}
