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

struct Board: View {
    @Environment(\.scenePhase) private var phase
    @State private var selection = 0
    @State private var query = ""
    @State private var feed: Feed?
    @State private var message = ""
    @State private var revision = 0
    private let paths = ["live", "today", "tomorrow"]
    private var filtered: [Fixture] {
        (feed?.matches ?? []).filter {
            query.isEmpty || [$0.home, $0.away, $0.league].joined(separator:" ").localizedCaseInsensitiveContains(query)
        }
    }
    private var job: String { paths[selection] + String(revision) + (phase == .active ? "active" : "paused") }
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
                if !message.isEmpty { Text(message).font(.footnote).foregroundStyle(.secondary) }
                List {
                    ForEach(Array(filtered.enumerated()), id: \.offset) { entry in
                        MatchCard(match:entry.element)
                            .id(entry.element.url + entry.element.label)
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
            .task(id:job) {
                guard phase == .active else {return}
                feed=nil

                message="Maçlar yükleniyor…"
                while !Task.isCancelled {
                    do {
                        let result: Feed = try await Direct.shared.feed(selection)
                        try Task.checkCancellation()
                        feed=result
                        if result.feeds.allSatisfy({$0.error != ""}) {message="Kaynaklara ulaşılamadı"}
                        else if result.partial {message="Bazı kaynaklar eksik"}
                        else {message=result.matches.isEmpty ? "Bu listede maç yok" : ""}
                    } catch {
                        if Task.isCancelled {return}
                        feed=nil
                        message="Veri alınamadı. Tekrar denenecek."
                    }
                    do {try await Task.sleep(nanoseconds: selection==0 ? 60_000_000_000 : 300_000_000_000)}
                    catch {return}
                }
            }

        }
    }
}

struct MatchCard: View {
    let match: Fixture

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
                            let result:Stats=try await Direct.shared.detail(key)
                            info=result.summary
                        } catch { info="Detay alınamadı. Listeyi yenileyin." }
                    }
                }.buttonStyle(.borderless).disabled(busy)
                if !info.isEmpty {Text(info).font(.footnote)}
            }
        }.padding(.vertical,5)
    }
}
