#!/bin/zsh
# Pure-logic tests for the Time Zone setting (Shared/AppTimeZone.swift) and
# what reads it: the clock (Shared/ClockFormat.swift) and event times in
# channel names (Shared/EventTimeParser.swift). Same cases as the Android
# TimeZoneRulesTest. Must end with ALL TESTS PASSED.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -o "$OUT/time_zone_tests" \
    main.swift \
    ../../Shared/AppTimeZone.swift \
    ../../Shared/ClockFormat.swift \
    ../../Shared/EventTimeParser.swift
"$OUT/time_zone_tests"
