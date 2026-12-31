#!/bin/zsh
# Unit tests for Audio Sync on the normal player (Shared/AudioSyncShift.swift):
# the value saved per channel, which stored segments a moved segment takes its
# sound from, which segments the playlist may list, and the MPEG-TS and fMP4
# segments handed to the player. The repo has no unit-test target, so this
# compiles the shipping source with swiftc and runs on macOS. Must end with
# ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/audio_sync_tests" \
    main.swift \
    ../../Shared/AudioSyncShift.swift
"$OUT/audio_sync_tests"
