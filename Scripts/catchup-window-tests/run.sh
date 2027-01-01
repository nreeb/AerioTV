#!/bin/zsh
# Pure-logic tests for a catch-up window that fails (App/PlaybackFailureCategory.swift).
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/catchup_window_tests" main.swift ../../App/PlaybackFailureCategory.swift
"$OUT/catchup_window_tests"
