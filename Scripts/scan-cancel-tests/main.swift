// Tests for ScanCancel: a catalog scan nobody waits for any more must end
// early, whatever its sort and however few titles it finds, and must not take
// the reads of other threads on the same connection with it.

import Foundation
import SQLite3

nonisolated(unsafe) var failures = 0
nonisolated(unsafe) var checks = 0

func check(_ cond: Bool, _ msg: String, line: Int = #line) {
    checks += 1
    if !cond { failures += 1; print("FAIL \(line): \(msg)") }
}

struct Connection: @unchecked Sendable { let db: OpaquePointer }

func open() -> Connection {
    var handle: OpaquePointer?
    let flags = SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_FULLMUTEX
    guard sqlite3_open_v2(":memory:", &handle, flags, nil) == SQLITE_OK, let handle else { fatalError("no database") }
    sqlite3_exec(handle, """
        CREATE TABLE title (id INTEGER PRIMARY KEY, sortKey INTEGER, grp INTEGER);
        CREATE INDEX idx_sort ON title(sortKey);
        WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 50000)
        INSERT INTO title SELECT i, (i * 7919) % 50000, i % 500 FROM n;
        """, nil, nil, nil)
    return Connection(db: handle)
}

/// Rows read, and how the statement ended.
func read(_ c: Connection, _ sql: String) -> (rows: Int, end: Int32) {
    var stmt: OpaquePointer?
    guard sqlite3_prepare_v2(c.db, sql, -1, &stmt, nil) == SQLITE_OK else { return (-1, SQLITE_ERROR) }
    defer { sqlite3_finalize(stmt) }
    var rows = 0
    var rc = sqlite3_step(stmt)
    while rc == SQLITE_ROW { rows += 1; rc = sqlite3_step(stmt) }
    return (rows, rc)
}

let scans = [
    ("a sort with an index", "SELECT id FROM title ORDER BY sortKey", 50_000),
    ("a sort without one", "SELECT id FROM title ORDER BY sortKey + 0 DESC", 50_000),
    ("a small group", "SELECT id FROM title WHERE grp = 3 ORDER BY sortKey", 100),
]
let c = open()

for (name, sql, all) in scans {
    let wanted = ScanCancel()
    var got = (rows: 0, end: Int32(0))
    wanted.whileScanning(c.db) { got = read(c, sql) }
    check(got.rows == all && got.end == SQLITE_DONE, "\(name): a scan that is still wanted reads everything, got \(got)")

    let left = ScanCancel()
    left.cancel()
    left.whileScanning(c.db) { got = read(c, sql) }
    check(got.end == SQLITE_INTERRUPT && got.rows < all, "\(name): a cancelled scan ends early, got \(got)")

    got = read(c, sql)
    check(got.rows == all && got.end == SQLITE_DONE, "\(name): the next scan is not stopped by the last one, got \(got)")
}

// The grid reads its rows on the same connection from another thread.
let left = ScanCancel()
left.cancel()
nonisolated(unsafe) var other = (rows: 0, end: Int32(0))
left.whileScanning(c.db) {
    let done = DispatchSemaphore(value: 0)
    Thread.detachNewThread { other = read(c, scans[0].1); done.signal() }
    done.wait()
}
check(other.rows == 50_000 && other.end == SQLITE_DONE, "a read of another thread runs to its end, got \(other)")

// Cancelled from another thread while it runs.
let running = ScanCancel()
var stopped = (rows: 0, end: Int32(0))
Thread.detachNewThread { Thread.sleep(forTimeInterval: 0.05); running.cancel() }
let begun = Date()
running.whileScanning(c.db) { stopped = read(c, "SELECT a.id FROM title a, title b WHERE a.sortKey + b.sortKey = -1") }
check(stopped.end == SQLITE_INTERRUPT, "a running scan is stopped, got \(stopped)")
check(Date().timeIntervalSince(begun) < 5, "it stops soon after")

print(failures == 0 ? "scan-cancel-tests: \(checks) checks passed" : "scan-cancel-tests: \(failures) of \(checks) FAILED")
exit(failures == 0 ? 0 : 1)
