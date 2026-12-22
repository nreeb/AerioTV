#!/bin/zsh
# Unit tests for the Recommended for You scorer (Shared/Recommendations.swift).
# The repo has no unit-test target, so this compiles the shipping source with
# swiftc and runs it on macOS.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/reco_tests" main.swift ../../Shared/Recommendations.swift
"$OUT/reco_tests"
