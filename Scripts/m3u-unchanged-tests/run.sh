#!/bin/zsh
# An unattended refresh asks an M3U server whether the playlist changed
# (Networking/PlaylistParsers.swift), here against a small local server. The
# repo has no unit-test target, so this compiles the shipping source with
# swiftc and runs on macOS. Must end with ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/m3u_unchanged_tests" main.swift Stubs.swift \
    ../../Networking/PlaylistParsers.swift \
    ../../Shared/XMLTVDateFastPath.swift
python3 server.py "$OUT/port" &
SERVER=$!
trap 'kill $SERVER' EXIT
for _ in {1..50}; do [ -s "$OUT/port" ] && break; sleep 0.1; done
"$OUT/m3u_unchanged_tests" "$(cat "$OUT/port")"
