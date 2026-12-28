import Foundation
import SQLite3

/// Stops a long catalog scan when the task that asked for it is cancelled.
/// Cancelled from any thread, read on the thread that runs the scan.
///
/// SQLite asks every `opsPerCheck` of its own steps, not once per result. A
/// sort that has no index does most of its work before the first result, and a
/// small group in a large library gives too few results to check between them.
final class ScanCancel: @unchecked Sendable {
    /// Well under a millisecond of work between two checks.
    static let opsPerCheck: Int32 = 1_000

    private let lock = NSLock()
    private var flag = false
    private var scanThread: pthread_t?

    var isCancelled: Bool { lock.lock(); defer { lock.unlock() }; return flag }
    func cancel() { lock.lock(); flag = true; lock.unlock() }

    /// Runs `scan`, in which a statement on `db` ends early once this is
    /// cancelled. The check belongs to the whole connection, and the grid reads
    /// its rows on that connection from other threads, so it only ever stops a
    /// statement of the calling thread.
    func whileScanning(_ db: OpaquePointer, _ scan: () -> Void) {
        lock.lock(); scanThread = pthread_self(); lock.unlock()
        sqlite3_progress_handler(db, Self.opsPerCheck, { context in
            guard let context else { return 0 }
            return Unmanaged<ScanCancel>.fromOpaque(context).takeUnretainedValue().stopsThisThread ? 1 : 0
        }, Unmanaged.passUnretained(self).toOpaque())
        scan()
        sqlite3_progress_handler(db, 0, nil, nil)
        lock.lock(); scanThread = nil; lock.unlock()
    }

    private var stopsThisThread: Bool {
        lock.lock(); defer { lock.unlock() }
        guard flag, let scanThread else { return false }
        return pthread_equal(scanThread, pthread_self()) != 0
    }
}
