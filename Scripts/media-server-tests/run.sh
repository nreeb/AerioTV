#!/bin/zsh
# Unit tests for the media server code (Shared/MediaServer, Networking/MediaServer): the cases
# ported from the Android app, the title and sync fixtures shared with Android and Roku
# (fixtures/), every Plex and Seerr call over a fake network, the real transport against a local
# server, and parser robustness. The repo has no unit-test target, so this compiles the shipping
# sources directly with swiftc and runs them on macOS.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
SRC=../../Shared/MediaServer
NET=../../Networking/MediaServer

SOURCES=(
    "$SRC/ServerModels.swift"
    "$SRC/PlaybackQuality.swift"
    "$SRC/MediaDiscovery.swift"
    "$SRC/PlexModels.swift"
    "$SRC/PlexParser.swift"
    "$SRC/PlexPlaybackRules.swift"
    "$SRC/PlexMediaSession.swift"
    "$SRC/MediaServerSession.swift"
    "$SRC/SeerrModels.swift"
    "$SRC/SeerrParser.swift"
    "$SRC/SeerrAddress.swift"
    "$SRC/MediaSetupStep.swift"
    "$SRC/CollectionSpeed.swift"
    "$SRC/SweepLaneMark.swift"
    "$SRC/BrowseArt.swift"
    "$SRC/MediaState.swift"
    "$SRC/MediaCopyText.swift"
    "$SRC/RequestRules.swift"
    "$SRC/MediaGates.swift"
    "$SRC/TitleMatcher.swift"
    "$SRC/TitleNames.swift"
    "$SRC/SharedSetup.swift"
    "$SRC/MediaSyncWire.swift"
    "$SRC/MediaServerConfig.swift"
    "$SRC/MediaSharedStore.swift"
    "$NET/MediaTransport.swift"
    "$NET/PlexClient.swift"
    "$NET/SeerrClient.swift"
    ../../Models/SeasonalCollection.swift
    ../../Shared/Dsync/DsyncJSON.swift
)
TESTS=(
    main.swift
    Harness.swift
    PlexClientTests.swift
    SeerrClientTests.swift
    SessionTests.swift
    TransportTests.swift
    ParserTests.swift
    SharedFixtureTests.swift
    SyncTests.swift
    LogicTests.swift
)

echo "Media server tests (optimized build)"
xcrun swiftc -swift-version 6 -O -o "$OUT/media_server_tests" "${TESTS[@]}" "${SOURCES[@]}"
"$OUT/media_server_tests"

