#!/bin/zsh
# Unit tests for FeedRatePolicy (App/FeedRatePolicy.swift): the long
# media-progress ratio that tells a bursty live feed from a starved one, and
# the effective ratio the resume hold and hold-back learner read. Ported from
# Android FeedRatePolicyTest. The repo has no unit-test target, so this
# compiles the shipping source with swiftc and runs on macOS. Must end with
# ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/feed_rate_tests" \
    main.swift \
    ../../App/FeedRatePolicy.swift
"$OUT/feed_rate_tests"
