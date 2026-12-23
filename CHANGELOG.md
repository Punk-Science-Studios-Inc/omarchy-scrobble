# Changelog

## 1.5.6

The artwork cache no longer grows without limit.

- Keep cached covers to 32 MiB and 256 files; the least recently played are
  deleted to make room before a new one is written. A cache already over the
  limit is trimmed the next time a cover is loaded
- Reuse a downloaded cover when it is played again instead of fetching it anew,
  and refuse a download that is not an image
- Keep only the current profile picture, and clean up files left by an
  interrupted download

## 1.5.5

Last.fm shows what you are playing now.

- Send the now-playing with the bare field names Last.fm expects for it; the
  indexed ones it was sent with are only for a completed listen

## 1.5.4

Pausing works again on Omarchy 4.0.3 and later. Restart the Omarchy shell after
updating: it keeps the old service running until then, and pausing won't work.

- Read the bar settings from `shell.barConfig`: since 4.0.3 a plugin no longer
  sees `shell.shellConfig`, so the on/off switch, the per-service toggles, the
  player filter and the settle delay were all stuck at their defaults
- Find the widget in every bar section, including the newer `centerBegin`,
  `centerEnd` and `tray`
- Pass the settings from the bar widget to the service, because Omarchy can
  hand a plugin a copy of them that is one change behind
- Retract the Nostr status in more cases: when you pause just after a track
  change or while a status is still being published, when a relay took it
  without confirming, when you switch Nostr off, and when the player closes
- Submit a listen once per play, even if you pause and resume publishing
- Leave ListenBrainz or Last.fm out of the completed listen when it is
  switched off; before, only the now-playing honoured the switch

## 1.5.3

Ready for Qt 6.12.

- Qualify the palette as `Commons.Color`: Qt 6.12 adds its own `Color` type
  to QtQuick, which shadows the shell's and is what the marketplace flags as
  "Needs update"

## 1.5.2

Only local files ever reach the card's images.

- Treat an art url as local only when it is an absolute path or a
  `file:///` url; `http` and every other scheme are refused before any
  `Image` sees them, closing the bypass of the bounded `https` download
  (marketplace review finding, submission #11818)
- Move the art-source decision into `Model.js` (`artJob`, `displayArtUrl`)
  and pin it, plus the QML wiring, with regression tests

## 1.5.1

Cover art from the network no longer touches the QML image pipeline.

- Route `https` MPRIS artwork through the helper's bounded download path
  and point the card at the cached file, so a hostile cover server cannot
  make the shell buffer an unbounded response (marketplace review finding,
  submission #11818)
- The download shares the profile-picture rules: public HTTPS only, 4 MiB
  cap, no automatic redirects, every resolved address checked, and the
  TCP connection pinned to the validated address
- Local artwork paths still load directly from disk; embedded-tag extraction
  remains the fallback when no art url is shipped

## 1.5.0

A calmer card, and album art from the tags.

- Split the bar card into **Now playing** and **Settings** tabs, one service
  per block with stacked buttons, so nothing overruns the card
- Round the avatar with a real mask, and wash the album cover faintly across
  the whole card as a translucent backdrop, masked to the card's corners
- Never fall back to the nip05 identifier on the card: it looks like an email
  address and the card is on screen in public
- Pin every dynamic `Text` element to `Text.PlainText`, so crafted track
  metadata can only display literally, never as rich text (marketplace review
  finding, submission #7546)
- Extract embedded cover art from the local track file (ID3v2.2/2.3/2.4, FLAC,
  MP4) when the player ships no `mpris:artUrl`: local files only, bounded
  reads, cached atomically next to the avatar
- Refresh the marketplace preview for the new card

## 1.4.0

Ship Last.fm app credentials with the plugin, so users never register anything.

- Bake the registered app's API key and shared secret into the helper;
  **Connect Last.fm** now works with a single click out of the box, with no
  `lastfmApiKey`/`lastfmApiSecret` in the config file
- The shared secret authorizes this app, not the user — Last.fm's approval
  page mints the account-specific session key, which is the only credential
  that can submit listens, and it stays locked to mode 0600 on the user's box
- The shipped pair can be overridden for emergency rotation via the
  `LASTFM_API_KEY` and `LASTFM_API_SECRET` environment variables
- Drop `lastfmApiKey` and `lastfmApiSecret` from `config.example.json` and
  the README; Last.fm is now configured to mirror the ListenBrainz flow

## 1.3.0

Add Last.fm scrobbling alongside Nostr and ListenBrainz.

- Connect Last.fm from the bar card through the official desktop approval flow
- Publish now-playing updates and completed listens with signed API requests
- Store the Last.fm session using the same bounded, no-follow private-file
  handling as the Nostr and ListenBrainz sessions
- Restrict Last.fm credential-bearing requests to the official HTTPS API origin
- Add local stub-server coverage for authentication, signatures, submissions,
  and session handling

## 1.2.3

Address the second round of marketplace security review (submission #6347).

- Cap relay WebSocket handshake headers (16 KiB) so a hostile relay cannot
  exhaust memory before the frame limits apply
- Authenticate every relay-supplied event before use: recompute the NIP-01 id
  and check the BIP-340 signature, and require it to match the requested
  filter (author, kind, tags, time range). A forged profile no longer reaches
  the picture fetch
- Confine profile-picture fetches to public HTTPS addresses: reject plain
  HTTP, loops, private/link-local/unspecified addresses, embedded credentials
  and non-443 ports; validate every redirect hop and pin the connection to the
  checked address so a later DNS change cannot redirect it

## 1.2.2

Address the marketplace security review (submission #6347).

- Run the helper through a fixed interpreter (`/usr/bin/python3`) from
  `Service.qml` instead of relying on its `env` shebang and ambient `PATH`
- Read `config.json` and the secret session files through retained no-follow
  descriptors with size, type, owner and link checks; refuse symlinks and
  oversized input rather than following a pathname and stat-ing afterwards
- Write secret session files with randomized exclusive staging and `fsync`
  instead of a predictable `.part` path
- Send ListenBrainz credentials only to first-party HTTPS origins
  (`api.listenbrainz.org`, `listenbrainz.org`); refuse any other configured URL

## 1.2.1

Harden against unbounded memory use from malicious endpoints.

- Cap ListenBrainz HTTP responses at 1 MiB before parsing; reject anything
  oversized or truncated
- Cap WebSocket relay frame payloads at 256 KiB; reject oversized frames
  and defragmented messages before they are retained

## 1.2.0

Connect ListenBrainz from the card, no token to copy.

- **Connect ListenBrainz** opens its approval page, you sign in with
  MusicBrainz and press Approve; the card picks it up on its own
- Uses the Last.fm-compatible API's desktop sign-in, because ListenBrainz is
  not an OAuth2 provider and MusicBrainz's OAuth2 scopes do not cover listen
  submission. Listens land in the same place either way
- A pasted `listenbrainzToken` still works and takes precedence
- **Disconnect ListenBrainz** forgets the session
- `state` reports both sign-ins without touching the network
- A phone signer now reads "Waiting for your phone…" rather than "Publishing…"

## 1.1.0

Sign in with your phone. The plugin no longer needs your secret key.

- Pair a phone signer over [NIP-46](https://github.com/nostr-protocol/nips/blob/master/46.md)
  by scanning a `nostrconnect://` QR code in the bar card — your key never
  touches this machine
- Also accepts a pasted `bunker://` URI
- Speaks both NIP-44 and legacy NIP-04 to the signer, detected per message
- The QR is drawn as native rectangles, so it stays crisp in any theme and
  needs no temporary image file
- Sign out from the card, which clears your Nostr status on the way out
- A local `nsec` still works, and is used only when no phone is paired

## 1.0.0

First release.

- Publishes the current track as a NIP-38 Nostr status (kind 30315, `d=music`)
  with an `expiration` tag matching the track length
- Submits a ListenBrainz now-playing, then a listen once the track has played
  for half its length or four minutes
- Music note bar widget with a hover card showing your Nostr avatar, identity
  and the current track
- Click to pause or resume publishing, middle click to refresh your profile
- Settle delay so skipping through an album does not spam the relays
- Optional player filter
- Self-contained signing helper: Python standard library only, no daemon
