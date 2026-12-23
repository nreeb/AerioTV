---
paths:
  - "App/TSHLS*.swift"
  - "App/MKVFMP4Remuxer.swift"
  - "App/Playback*.swift"
  - "App/Player*.swift"
  - "App/NowPlayingBridge.swift"
  - "App/HeadlessPlaybackController.swift"
  - "Features/Multiview/**"
  - "Shared/PlayerSession.swift"
  - "Shared/AudioSessionRefCount.swift"
  - "Networking/StreamingAPIs.swift"
  - "Networking/PlayerRelayPolicy.swift"
---
# Playback

- `PlayerSession` owns what plays. One live channel is one tile in the same container as Multiview, so test
  one stream and several. The engine is AVPlayer. mpv needs `PlaybackFeatureFlags.mpvEngineEnabled`, off by
  default; some older header comments still call it the fallback.
- A server counts every open GET. Before opening the same channel again, wait for the old one with
  `LiveConnectionRegistry` `waitForRelease` or `waitForClosing`, never on the main thread. No extra probes.
- Teardown uses the session's own saved values, not the view's current URL or item: the view may already
  show the next channel. Closures made in a view struct hold old values.
- A recovery that waits before it tunes again (a delay, a countdown, a network call) takes the tile's
  `teardownToken` before the wait and gives up when it changed. A channel change, Retry, a stop notice and
  the tile going away each make a new one. In the stream walk every wait on the server is followed by
  `walkStillWanted(token:restartPipeline:at:)` or a token check before walk state, a status line, a start
  or change_stream: a late change_stream moves a channel the viewer already left.
- Read a 503 body before acting. A limit (`LiveStopNotice`) stops and waits for Retry. "Stopping" retries
  the same URL. Only other explained 503s may change stream, and that moves everyone watching the channel.
- One stream walk step runs at a time. A 503 that arrives while a step is in flight is held, never dropped
  (`Live503WalkHold`): it ended the ingest, so when the step ends the same URL is opened again or the 503
  recovery runs. A walk step returns how it ended; a new way out of the step returns one too.
- A live tile that fails keeps trying on the standing retry (15 s, 30 s, then every 60 s). One exception:
  sound with no picture (`NoPictureLadder`). Two fresh pipelines, then the `LiveStopNotice` card with Retry,
  which never retries by itself: a stream this device cannot draw fails the same on every open, and each
  retry played seconds of sound under "Reconnecting...". Do not send that reason to the standing retry.
- Never give AVPlayer sign-in headers for another host: it sends them on after a redirect. Go through
  `PlayerRelay`. `RedirectAuthPolicy` allows the sign-in on the same host and port only.
- On screen: only `PlaybackFailure` text. Raw errors, addresses and server HTML go to the log.
  `displayableServerReason(_:)` decides which server words may be shown.
- The engine name ("AVPlayer · TS Remux") is not in the player chrome or on a tile. It is the PLAYER line of
  `StreamInfoCardView`, read from `MultiviewStore.tileEngines`.
- In the background the local servers stop with the app. Only a `BackgroundKeepalive` holder (AirPlay, Cast,
  CarPlay) keeps them. Change the audio session through `AudioSessionRefCount` only.
- Kept Live channels hold real connections. Release them on every path that needs the server's last slot.
