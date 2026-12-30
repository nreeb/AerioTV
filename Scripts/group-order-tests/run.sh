#!/bin/zsh
# Pure-logic tests for the saved manual group order (Shared/GroupOrderKeep.swift).
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/group_order_tests" main.swift ../../Shared/GroupOrderKeep.swift
"$OUT/group_order_tests"
