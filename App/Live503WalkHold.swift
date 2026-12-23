import Foundation

/// A Dispatcharr 503 that arrives while a step of a live tile's stream walk
/// is still waiting on the server.
///
/// Why this exists. A live tile has two ways into the walk. A silent start
/// (connected, no bytes) walks with the ingest left open, because the server
/// swaps the stream behind that connection. An explained 503 stops the
/// pipeline first and walks with a restart at the end. Only one step runs at
/// a time. A 503 that landed while a silent-start step was in flight was
/// dropped: the 503 path saw a step running and returned, with nothing
/// scheduled. The 503 had ended the ingest, so the step went on against a
/// connection that was gone. When it switched, the tile waited out a
/// 12 second budget per remaining stream on a dead connection, changing the
/// channel's stream for everyone each time. When it could not switch, the
/// tile stayed on "Reconnecting..." with no retry left to fire. Found by
/// reading the code, not seen in a device log.
///
/// The rule (Android's Live503WalkGate, in the shape this tile needs): the
/// 503 is held, not dropped, and the step's end decides what happens.
///  - The step switched streams and restarted the pipeline itself: nothing.
///  - The step switched and left the ingest open: open the same URL again,
///    the server now has another stream behind it.
///  - The step could not switch: run the 503 recovery now.
///  - The step handed the tile to the standing retry, or ended because
///    bytes arrived or the tile was stopped: someone else acts.
///  - The step outlived its tune (channel change, Retry, tile gone): it
///    touches nothing. The held 503 was cleared with the walk.
///
/// Pure state, no clock. Main thread only, like the tile state around it.
struct Live503WalkHold {

    /// How one walk step ended.
    enum StepOutcome: Equatable {
        /// change_stream was accepted.
        case switched
        /// No switch was possible and the step scheduled nothing.
        case noSwitch
        /// The step stopped the pipeline and scheduled the standing retry.
        case standingRetry
        /// The step ended before it tried: its tune is over, an error card
        /// is up, bytes arrived, or the tile was stopped.
        case ended
    }

    /// The 503 that was held: the failure reason and the server's words.
    struct Held: Equatable {
        let reason: String
        let serverReason: String
    }

    enum Next: Equatable {
        /// Nothing to do: no 503 was held, or someone else acts.
        case nothing
        /// The server switched streams behind a connection the 503 ended:
        /// stop, then open the same URL again.
        case reopenSameURL
        /// Run the 503 recovery that was held back.
        case run503Recovery(Held)
    }

    private(set) var held: Held?

    /// A 503 arrived while a step was in flight. The latest one wins.
    mutating func hold(reason: String, serverReason: String) {
        held = Held(reason: reason, serverReason: serverReason)
    }

    /// The step in flight ended.
    ///
    /// - Parameters:
    ///   - outcome: how the step ended.
    ///   - restartedPipeline: the step was the 503 kind, which stops the
    ///     pipeline before it walks and starts a new one after a switch.
    ///   - sessionCurrent: the tune the step was started for is still the
    ///     one showing. When it is not, the held 503 is left alone: it
    ///     belongs to the tune showing now.
    ///   - tileBlocked: an error card or a stop notice owns the tile.
    mutating func stepEnded(_ outcome: StepOutcome, restartedPipeline: Bool,
                            sessionCurrent: Bool, tileBlocked: Bool) -> Next {
        guard sessionCurrent else { return .nothing }
        guard let waiting = held else { return .nothing }
        held = nil
        guard !tileBlocked else { return .nothing }
        switch outcome {
        case .switched:
            return restartedPipeline ? .nothing : .reopenSameURL
        case .noSwitch:
            return .run503Recovery(waiting)
        case .standingRetry, .ended:
            return .nothing
        }
    }

    /// New tune, Retry, stop notice or teardown: forget the held 503.
    mutating func reset() {
        held = nil
    }
}
