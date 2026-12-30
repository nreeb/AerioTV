import Foundation

/// How to record, in words, the same as Android's RecordHelp. Only ways the
/// playlist offers are named: with a server that records (`toServer`) a later
/// program can be scheduled. Everywhere else a program that is on now is
/// recorded to this device. Foundation only: Scripts/record-help-tests
/// compiles it.
enum RecordHelp {
    struct Way: Equatable, Sendable {
        let title: String
        let text: String
    }

    static func ways(toServer: Bool) -> [Way] {
        [
            Way(title: "A show that is on now",
                text: "Press and hold it in the guide, then choose Record from Now. You don't need to open the channel."),
            Way(title: "A future show",
                text: toServer
                    ? "Scroll the guide to the show, press and hold it, then choose Record."
                    : "This playlist can't schedule ahead. Record the show once it is on."),
            Way(title: "From the channel list",
                text: "Press and hold a channel, then choose Record from Now."),
            // Unlike Android, the player here records on every playlist.
            Way(title: "While watching", text: "Show the player controls and tap Record."),
            Way(title: "Your recordings", text: "Find, stop or delete them on the DVR tab.")
        ]
    }

    /// Under "No Recordings" on the DVR tab.
    static func noRecordings(toServer: Bool, isTv: Bool) -> String {
        let what = toServer ? "To record" : "To record what is on now"
        let hold = isTv ? "hold Select on" : "press and hold"
        let player = isTv ? "use the Record button in the player" : "tap Record in the player"
        return "\(what), \(hold) a channel or guide program and choose Record, or \(player)."
    }
}
