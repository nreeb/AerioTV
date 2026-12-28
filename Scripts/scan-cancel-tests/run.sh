#!/bin/zsh
# Unit tests for stopping a catalog scan (Shared/ScanCancel.swift), against a
# real SQLite database in memory. The repo has no unit-test target, so this
# compiles the shipping source directly with swiftc and runs it on macOS.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/scan_cancel_tests" \
    main.swift \
    ../../Shared/ScanCancel.swift
"$OUT/scan_cancel_tests"
