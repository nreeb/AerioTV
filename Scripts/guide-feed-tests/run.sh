#!/bin/zsh
# Pure-logic tests for when the whole M3U guide is downloaded again
# (Shared/GuideFeedLog.swift). Must end with ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/guide_feed_tests" \
    main.swift \
    ../../Shared/GuideFeedLog.swift
"$OUT/guide_feed_tests"
