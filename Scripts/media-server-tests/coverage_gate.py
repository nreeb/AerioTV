#!/usr/bin/env python3
"""Line coverage of the media server code (Shared/MediaServer, Networking/MediaServer) from the
instrumented test build. Prints a per-file table and the lines no test runs, and fails below the
bar. Every Swift file in those folders must either be in the test build or be listed in
NOT_BUILT with the reason, so a new file cannot drop out of the measure unnoticed.

Usage: coverage_gate.py <instrumented binary> <profdata> <minimum percent> <built sources...>
"""
import json
import os
import subprocess
import sys

FOLDERS = ("Shared/MediaServer/", "Networking/MediaServer/")

# Files the test build cannot hold, and why. Their decisions live in files that are measured.
NOT_BUILT = {
    "Shared/MediaServer/MediaServerManager.swift":
        "the app's observable state: SwiftUI, UIKit, Keychain and app lifecycle",
    "Shared/MediaServer/MediaPlaylistWatch.swift":
        "@MainActor glue over MediaServerManager; its matching is PlaylistServerLink (TitleNames.swift)",
    "Shared/MediaServer/MediaRequestBackground.swift":
        "BackgroundTasks and UserNotifications scheduling",
    "Shared/MediaServer/MediaServerGates.swift":
        "extensions on MediaServerManager, PlayerSession and the player; the rules are MediaGates.swift",
}


def repo_path(name):
    name = name.replace("\\", "/")
    for folder in FOLDERS:
        at = name.find(folder)
        if at >= 0:
            return name[at:]
    return None


def llvm_cov(*args):
    return subprocess.run(["xcrun", "llvm-cov", *args], check=True, capture_output=True, text=True).stdout


def uncovered_lines(segments):
    """Lines that can run but never did, worked out from the segments as llvm-cov does
    (LineCoverageStats): a line's count is the larger of the region active when it starts and
    the regions that begin on it; a line in a skipped region or in no region is not counted."""
    by_line = {}
    for seg in segments:
        by_line.setdefault(seg[0], []).append(seg)
    if not by_line:
        return []
    out = []
    wrapped = None
    for line in range(min(by_line), max(by_line) + 1):
        on_line = by_line.get(line, [])
        starts = [s for s in on_line if s[3] and s[4] and not (len(s) > 5 and s[5])]
        skipped = bool(on_line) and not on_line[0][3] and on_line[0][4]
        mapped = not skipped and ((wrapped is not None and wrapped[3]) or bool(starts))
        if mapped:
            count = wrapped[2] if wrapped is not None else 0
            for s in starts:
                count = max(count, s[2])
            if count == 0:
                out.append(line)
        if on_line:
            wrapped = on_line[-1]
    return out


def as_ranges(lines):
    ranges = []
    for n in lines:
        if ranges and n == ranges[-1][1] + 1:
            ranges[-1][1] = n
        else:
            ranges.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges)


def main():
    binary, profdata, minimum = sys.argv[1], sys.argv[2], float(sys.argv[3])
    built = {repo_path(s) for s in sys.argv[4:]} - {None}
    data = json.loads(llvm_cov("export", "-instr-profile", profdata, binary))
    rows = {}
    for f in data["data"][0]["files"]:
        path = repo_path(f["filename"])
        if path:
            lines = f["summary"]["lines"]
            rows[path] = (uncovered_lines(f.get("segments", [])), lines["covered"], lines["count"])
    # A built file with nothing to run (a protocol) has no coverage record.
    no_code = sorted(p for p in built if p not in rows)

    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.normpath(os.path.join(here, "..", ".."))
    on_disk = sorted(
        f"{folder}{name}"
        for folder in FOLDERS
        for name in os.listdir(os.path.join(root, folder))
        if name.endswith(".swift")
    )
    missing = [p for p in on_disk if p not in rows and p not in no_code and p not in NOT_BUILT]

    width = max(len(p) for p in on_disk) + 2
    print()
    print("Media server line coverage")
    print(f"{'File':<{width}}{'Lines':>12}{'Cover':>9}")
    total_covered = total_count = 0
    for path in sorted(rows):
        _, covered, count = rows[path]
        total_covered += covered
        total_count += count
        pct = 100.0 * covered / count if count else 100.0
        print(f"{path:<{width}}{f'{covered}/{count}':>12}{pct:>8.1f}%")
    total = 100.0 * total_covered / total_count if total_count else 0.0
    for path in no_code:
        print(f"{path:<{width}}{'no code':>12}{'':>9}")
    print(f"{'TOTAL':<{width}}{f'{total_covered}/{total_count}':>12}{total:>8.1f}%")

    print()
    print("Lines no test runs:")
    for path in sorted(rows):
        missed, covered, count = rows[path]
        if covered < count:
            note = "" if len(missed) == count - covered else f" (llvm-cov counts {count - covered})"
            print(f"  {path}: {as_ranges(missed)}{note}")

    print()
    print("Not in the test build:")
    for path, why in sorted(NOT_BUILT.items()):
        print(f"  {path}: {why}")

    ok = True
    if missing:
        ok = False
        print()
        print("FAIL: these files are in neither the test build nor the list of files it cannot hold:")
        for path in missing:
            print(f"  {path}")
    if total < minimum:
        ok = False
        print()
        print(f"FAIL: media server line coverage {total:.1f}% is below the {minimum:.0f}% bar")
    if ok:
        print()
        print(f"COVERAGE OK: {total:.1f}% (bar {minimum:.0f}%)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
