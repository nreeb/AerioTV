#!/bin/zsh
# Unit tests for the media server pure logic (Shared/MediaServer/*), ported case for case from
# the Android app (core/media/{plex,seerr,state,requests,match,share} tests). The repo has no
# unit-test target, so this compiles the shipping sources directly with swiftc and runs them on macOS.
set -e
cd "$(dirname "$0")"
OUT=$(mktemp -d)
SRC=../../Shared/MediaServer
NET=../../Networking/MediaServer
xcrun swiftc -swift-version 6 -O -o "$OUT/media_server_tests" \
    main.swift \
    "$SRC/ServerModels.swift" \
    "$SRC/PlaybackQuality.swift" \
    "$SRC/MediaDiscovery.swift" \
    "$SRC/PlexModels.swift" \
    "$SRC/PlexParser.swift" \
    "$SRC/PlexPlaybackRules.swift" \
    "$SRC/SeerrModels.swift" \
    "$SRC/SeerrParser.swift" \
    "$SRC/SeerrAddress.swift" \
    "$SRC/MediaSetupStep.swift" \
    "$SRC/CollectionSpeed.swift" \
    "$SRC/SweepLaneMark.swift" \
    "$SRC/BrowseArt.swift" \
    "$SRC/MediaState.swift" \
    "$SRC/RequestRules.swift" \
    "$SRC/MediaGates.swift" \
    "$SRC/TitleMatcher.swift" \
    "$SRC/SharedSetup.swift" \
    "$SRC/MediaServerConfig.swift" \
    "$SRC/MediaSharedStore.swift" \
    "$NET/MediaTransport.swift" \
    "$NET/PlexClient.swift" \
    "$NET/SeerrClient.swift"
"$OUT/media_server_tests"
