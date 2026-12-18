import SwiftUI
import UIKit

/// Which Browse tile wants art.
enum BrowseArtSubject {
    case brand(Brand)
    case collection(SeasonalCollection)

    var key: String {
        switch self {
        case .brand(let b): return BrowseArtParse.key(b)
        case .collection(let c): return BrowseArtParse.collectionKey(c.rawValue)
        }
    }

    /// A logo is drawn in white and centered; a backdrop fills the tile.
    var isLogo: Bool {
        if case .brand = self { return true }
        return false
    }
}

/// Art for the Browse tiles from TMDB, read once per tile and kept in memory and in
/// UserDefaults: a studio's logo or a holiday's backdrop rarely changes. A miss (no key, offline,
/// nothing found) is not kept, so it tries again next time. With TMDB off or no key a tile keeps
/// its plain look. TMDB's terms allow its images in apps that credit it, which the Movies and TV
/// Shows pages do.
@MainActor final class BrowseArtStore: ObservableObject {
    static let shared = BrowseArtStore()
    @Published private(set) var urls: [String: URL] = [:]
    private var asking = Set<String>()
    private static let defaultsPrefix = "browseArt."

    func load(_ subject: BrowseArtSubject) async {
        let tileKey = subject.key
        guard urls[tileKey] == nil, !asking.contains(tileKey), TMDBPosters.isEnabled else { return }
        if let saved = UserDefaults.standard.string(forKey: Self.defaultsPrefix + tileKey), let url = URL(string: saved) {
            urls[tileKey] = url
            return
        }
        guard let apiKey = TMDBPosters.apiKey else { return }
        asking.insert(tileKey)
        defer { asking.remove(tileKey) }
        let found: String?
        switch subject {
        case .brand(let b):
            found = await TMDBService.browseLogoURL(brandID: b.id, isStudio: b.isStudio, apiKey: apiKey)
        case .collection(let c):
            found = await TMDBService.browseBackdropURL(keywords: c.tmdbKeywords, apiKey: apiKey)
        }
        guard let found, let url = URL(string: found) else { return }
        UserDefaults.standard.set(found, forKey: Self.defaultsPrefix + tileKey)
        urls[tileKey] = url
    }
}

/// A Browse tile's face: the plain card until art arrives, then a studio's or network's logo in
/// white on a dark card (logos come in every color; in white they all read and match), or a
/// collection's backdrop under a dark fade so the name still reads. A logo hides the name, which
/// the tile's button still speaks.
struct BrowseTileFace: View {
    let title: String
    let symbol: String?
    let note: String?
    let art: BrowseArtSubject?
    @ObservedObject private var store = BrowseArtStore.shared
    @State private var image: UIImage?

    var body: some View {
        let url = art.flatMap { store.urls[$0.key] }
        let shown = url == nil ? nil : image
        let logo = (art?.isLogo ?? false) ? shown : nil
        let backdrop = (art?.isLogo ?? false) ? nil : shown
        VStack(alignment: .leading, spacing: 6) {
            if let symbol { Text(symbol).font(.largeTitle) }
            Text(title)
                .font(.headline)
                .lineLimit(2)
                .multilineTextAlignment(.leading)
                .foregroundStyle(backdrop == nil ? Color.primary : Color.white)
                .opacity(logo == nil ? 1 : 0)
            if let note {
                Text(note)
                    .font(.caption.weight(.bold))
                    .foregroundStyle(DetailBadgeRow.hue(SourceBadge.playlist))
            }
        }
        .frame(maxWidth: .infinity, minHeight: 84, alignment: .bottomLeading)
        .padding(14)
        .background {
            ZStack {
                if shown == nil {
                    Color.primary.opacity(0.08)
                } else {
                    Color(white: 0.14)
                }
                if let backdrop {
                    Image(uiImage: backdrop).resizable().scaledToFill()
                    LinearGradient(colors: [.black.opacity(0.15), .black.opacity(0.78)],
                                   startPoint: .top, endPoint: .bottom)
                }
                if let logo {
                    Image(uiImage: logo)
                        .renderingMode(BrowseArtParse.drawsWhite(key: art?.key ?? "") ? .template : .original)
                        .resizable()
                        .scaledToFit()
                        .foregroundStyle(.white)
                        .padding(.horizontal, 24)
                        .padding(.vertical, 20)
                }
            }
        }
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .task(id: art?.key) {
            if let art { await store.load(art) }
        }
        .task(id: url) { await loadImage(url) }
    }

    private func loadImage(_ url: URL?) async {
        guard let url else { image = nil; return }
        if let cached = MSImageCache.shared.image(for: url) { image = cached; return }
        guard let data = await msFetchImageData(url: url, headers: [:]), let img = UIImage(data: data) else { return }
        MSImageCache.shared.store(img, for: url)
        image = img
    }
}
