#!/bin/zsh
# Unit tests for Live503WalkHold (App/Live503WalkHold.swift): what a live
# tile does with a Dispatcharr 503 that arrives while a stream walk step is
# still waiting on the server. The repo has no unit-test target, so this
# compiles the shipping source with swiftc. Must end with ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/live_503_walk_tests" \
    main.swift \
    ../../App/Live503WalkHold.swift
"$OUT/live_503_walk_tests"
