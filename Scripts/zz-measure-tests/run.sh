#!/bin/zsh
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 5 -O -o "$OUT/measure" main.swift model.swift
"$OUT/measure"
