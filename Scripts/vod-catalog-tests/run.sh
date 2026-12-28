#!/bin/zsh
# Unit tests for the VOD catalog (Shared/VODCatalogStore.swift) on a real SQLite file: the saved
# library order, deleted rows, and which connection a row read may wait for. The repo has no
# unit-test target, so this compiles the shipping sources with swiftc and runs them on macOS.
# Stubs.swift stands in for the app types they use.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
xcrun swiftc -swift-version 6 -O -D VOD_CATALOG_TESTS -o "$OUT/vod_catalog_tests" \
    main.swift \
    Stubs.swift \
    ../../Shared/VODCatalogStore.swift \
    ../../Shared/ScanCancel.swift \
    ../../Models/VODCatalogModels.swift \
    ../../Models/SeasonalCollection.swift \
    ../../Shared/MediaServer/SweepLaneMark.swift \
    ../../Shared/MediaServer/CollectionSpeed.swift \
    ../../Shared/MediaServer/MediaServerSession.swift \
    ../../Shared/MediaServer/PlaybackQuality.swift \
    ../../Shared/MediaServer/ServerRef.swift \
    ../../Shared/MediaServer/ServerModels.swift
"$OUT/vod_catalog_tests"
