#!/bin/zsh
# Pure-logic tests for the words on how to record (Shared/RecordHelp.swift).
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/record_help_tests" main.swift ../../Shared/RecordHelp.swift
"$OUT/record_help_tests"
