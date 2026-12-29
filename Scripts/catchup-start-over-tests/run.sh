#!/bin/zsh
# Pure-logic tests for "Play from Beginning" (Shared/CatchupStartOver.swift).
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/catchup_start_over_tests" main.swift ../../Shared/CatchupStartOver.swift
"$OUT/catchup_start_over_tests"
