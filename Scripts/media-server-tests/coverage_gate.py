#!/usr/bin/env python3
"""Line coverage of the media server code (Shared/MediaServer, Networking/MediaServer) from the
instrumented test build. Prints a per-file table and the lines no test runs, and fails below the
bar. Every Swift file in those folders must either be in the test build or be listed in
NOT_BUILT with the reason, so a new file cannot drop out of the measure unnoticed.

Usage: coverage_gate.py <instrumented binary> <profdata> <minimum percent>
"""
import json
import os
import re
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


def uncovered_ranges(binary, profdata, filename):
    """Lines with a count of 0, as "a-b" ranges."""
    text = llvm_cov("show", binary, "-instr-profile", profdata, filename)
    lines = []
    for row in text.splitlines():
        m = re.match(r"^\s*(\d+)\|\s*0\|", row)
        if m:
            lines.append(int(m.group(1)))
    ranges = []
    for n in sorted(set(lines)):
        if ranges and n == ranges[-1][1] + 1:
            ranges[-1][1] = n
        else:
            ranges.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in ranges)


def main():
    binary, profdata, minimum = sys.argv[1], sys.argv[2], float(sys.argv[3])
    data = json.loads(llvm_cov("export", "-summary-only", "-instr-profile", profdata, binary))
    rows = {}
    for f in data["data"][0]["files"]:
        path = repo_path(f["filename"])
        if path:
            lines = f["summary"]["lines"]
            rows[path] = (f["filename"], lines["covered"], lines["count"])

    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.normpath(os.path.join(here, "..", ".."))
    on_disk = sorted(
        f"{folder}{name}"
        for folder in FOLDERS
        for name in os.listdir(os.path.join(root, folder))
        if name.endswith(".swift")
    )
    missing = [p for p in on_disk if p not in rows and p not in NOT_BUILT]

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
    print(f"{'TOTAL':<{width}}{f'{total_covered}/{total_count}':>12}{total:>8.1f}%")

    print()
    print("Lines no test runs:")
    for path in sorted(rows):
        filename, covered, count = rows[path]
        if covered < count:
            print(f"  {path}: {uncovered_ranges(binary, profdata, filename)}")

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
