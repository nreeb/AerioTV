#!/bin/zsh
# Pure-logic tests for "Watch from Start" (Shared/AiringCatchup.swift).
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/airing_catchup_tests" main.swift ../../Shared/AiringCatchup.swift
"$OUT/airing_catchup_tests"
