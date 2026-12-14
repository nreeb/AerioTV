import Foundation
import SwiftData

// MARK: - EPG Program Model
@Model
final class EPGProgram {
    var id: UUID
    var channelID: String
    var title: String
    var programDescription: String
    var startTime: Date
    var endTime: Date
    var category: String
    var posterURL: String
    /// Identifies which server this EPG data belongs to (scopes cache per server).
    var serverID: String
    /// When this entry was fetched from the network (for staleness checks).
    var fetchedAt: Date
    /// v1.7.x: Dispatcharr's per-program primary key. Persists across
    /// launches so `ProgramInfoView`'s lazy `/api/epg/programs/<id>/`
    /// fetch survives cold starts where the orchestrator decides the
    /// cache is fresh enough to skip re-fetching the grid. Without
    /// this, every `<24h-old` cache load came back with `programID =
    /// nil` for every program, leaving the modal unable to retrieve
    /// categories that the bulk grid endpoint deliberately strips.
    /// Default `nil` for SwiftData lightweight migration: existing
    /// cached rows (from builds before this field shipped) survive
    /// the upgrade as nils and get repopulated on the next bulk
    /// grid fetch.
    var programID: Int? = nil

    // MARK: EPG badge metadata (guide/list/info-sheet badges)
    // Optional-or-defaulted stored properties so SwiftData lightweight
    // migration carries pre-badge cached rows forward (mirrors the
    // `programID` precedent above). `isLiveBroadcast` is the feed's
    // XMLTV `<live/>` / Dispatcharr `is_live` flag, distinct from the
    // clock-derived `isLive` computed below.
    var subTitle: String? = nil
    var season: Int? = nil
    var episode: Int? = nil
    var isNew: Bool = false
    var isLiveBroadcast: Bool = false
    var isPremiere: Bool = false
    var isFinale: Bool = false
    var isRepeat: Bool = false

    init(channelID: String, title: String, description: String = "",
         startTime: Date, endTime: Date, category: String = "", posterURL: String = "",
         serverID: String = "", fetchedAt: Date = Date(),
         programID: Int? = nil,
         subTitle: String? = nil, season: Int? = nil, episode: Int? = nil,
         isNew: Bool = false, isLiveBroadcast: Bool = false,
         isPremiere: Bool = false, isFinale: Bool = false, isRepeat: Bool = false) {
        self.id = UUID()
        self.channelID = channelID
        self.title = title
        self.programDescription = description
        self.startTime = startTime
        self.endTime = endTime
        self.category = category
        self.posterURL = posterURL
        self.serverID = serverID
        self.fetchedAt = fetchedAt
        self.programID = programID
        self.subTitle = subTitle
        self.season = season
        self.episode = episode
        self.isNew = isNew
        self.isLiveBroadcast = isLiveBroadcast
        self.isPremiere = isPremiere
        self.isFinale = isFinale
        self.isRepeat = isRepeat
    }

    var isLive: Bool {
        let now = Date()
        return now >= startTime && now <= endTime
    }

    var progressFraction: Double {
        let now = Date()
        guard now >= startTime else { return 0 }
        let total = endTime.timeIntervalSince(startTime)
        // Guard against a zero (or negative) span: an EPG program with
        // start == end would make elapsed / total produce inf/NaN, which
        // then feeds a progress-bar width and triggers SwiftUI layout
        // warnings / a broken bar. Treat a non-positive span as no progress.
        guard total > 0 else { return 0 }
        let elapsed = now.timeIntervalSince(startTime)
        return min(1.0, elapsed / total)
    }

    var durationMinutes: Int {
        Int(endTime.timeIntervalSince(startTime) / 60)
    }
}

