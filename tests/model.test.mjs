import assert from "node:assert/strict"
import fs from "node:fs"
import vm from "node:vm"

// Model.js is a QML library, so it is loaded the same way QML loads it: as a
// plain script into a bare context. `.pragma library` is a QML directive that
// plain JS does not understand, so it is stripped.
const source = fs
  .readFileSync(new URL("../Model.js", import.meta.url), "utf8")
  .replace(".pragma library", "")
const context = vm.createContext({ Math, Number, String, Array, isFinite })
vm.runInContext(source, context)

// ---------------------------------------------------------------- settings

assert.equal(context.boolSetting(undefined, true), true)
assert.equal(context.boolSetting(null, false), false)
assert.equal(context.boolSetting(true, false), true)
// shell.json is hand-edited, so string forms have to be tolerated.
assert.equal(context.boolSetting("false", true), false)
assert.equal(context.boolSetting("off", true), false)
assert.equal(context.boolSetting("YES", false), true)
assert.equal(context.boolSetting(0, true), false)
// Anything unrecognised must fall back rather than silently reading as false.
assert.equal(context.boolSetting("perhaps", true), true)

assert.equal(context.intSetting(undefined, 5, 0, 60), 5)
assert.equal(context.intSetting("12", 5, 0, 60), 12)
assert.equal(context.intSetting(999, 5, 0, 60), 60)
assert.equal(context.intSetting(-4, 5, 0, 60), 0)
assert.equal(context.intSetting("nonsense", 5, 0, 60), 5)

assert.equal(context.textSetting("  spotify ", ""), "spotify")
assert.equal(context.textSetting("   ", "fallback"), "fallback")
assert.equal(context.textSetting(undefined, ""), "")

// ------------------------------------------------------------------ tracks

// Art url classification, which decides where cover art may be sourced
// from: https urls only ever reach the helper's bounded downloader.
assert.equal(context.isHttpUrl("https://covers.example/a.jpg"), true)
assert.equal(context.isHttpUrl("HTTPS://covers.example/a.jpg"), true)
assert.equal(context.isHttpUrl("https:/example.com"), false)
assert.equal(context.isHttpUrl("http://covers.example/a.jpg"), false)
assert.equal(context.isHttpUrl("file:///home/me/cover.jpg"), false)
assert.equal(context.isHttpUrl("HTTP://covers.example/a.jpg"), false)
assert.equal(context.isHttpUrl(""), false)
assert.equal(context.isHttpUrl(null), false)
assert.equal(context.isHttpUrl(undefined), false)
assert.equal(context.isHttpUrl("  https://covers.example/a.jpg  "), true)

assert.equal(context.isLocalArtUrl("/home/me/cover.jpg"), true)
assert.equal(context.isLocalArtUrl("file:///home/me/cover.jpg"), true)
assert.equal(context.isLocalArtUrl("FILE:///home/me/cover.jpg"), true)
assert.equal(context.isLocalArtUrl("file://host/cover.jpg"), false)
assert.equal(context.isLocalArtUrl("//covers.example/a.jpg"), false)
assert.equal(context.isLocalArtUrl("http://covers.example/a.jpg"), false)
assert.equal(context.isLocalArtUrl("https://covers.example/a.jpg"), false)
assert.equal(context.isLocalArtUrl("qrc:/cover.jpg"), false)
assert.equal(context.isLocalArtUrl("image://provider/a"), false)
assert.equal(context.isLocalArtUrl("cover.jpg"), false)
assert.equal(context.isLocalArtUrl(""), false)
assert.equal(context.isLocalArtUrl(null), false)

// Regression for submission #11818: http art fell through as "local" and was
// handed straight to an Image, bypassing the helper's bounded download.
const httpArt = "http://covers.example/a.jpg"
assert.equal(context.displayArtUrl(httpArt, ""), "")
assert.equal(context.displayArtUrl("HTTP://covers.example/a.jpg", ""), "")
assert.deepEqual([...context.artJob(httpArt, "file:///music/a.flac")], [])
for (const refused of ["ftp://x/a.jpg", "data:image/png;base64,AAAA", "qrc:/a.png", "image://p/a", "//x/a.jpg"]) {
  assert.equal(context.displayArtUrl(refused, ""), "", refused)
  assert.deepEqual([...context.artJob(refused, "")], [], refused)
}
// https only reaches an Image as the helper's cached file, never directly.
const httpsArt = "https://covers.example/a.jpg"
assert.equal(context.displayArtUrl(httpsArt, ""), "")
assert.equal(context.displayArtUrl(httpsArt, "file:///cache/art-1.jpg"), "file:///cache/art-1.jpg")
assert.equal(context.displayArtUrl(httpArt, httpsArt), "")
assert.deepEqual([...context.artJob(httpsArt, "")], ["fetch-art", httpsArt])
assert.equal(context.displayArtUrl("/home/me/cover.jpg", ""), "/home/me/cover.jpg")
assert.equal(context.displayArtUrl("file:///home/me/cover.jpg", ""), "file:///home/me/cover.jpg")
assert.deepEqual([...context.artJob("file:///home/me/cover.jpg", "file:///music/a.flac")], [])
assert.deepEqual([...context.artJob("", "file:///music/a.flac")], ["extract-art", "file:///music/a.flac"])
assert.deepEqual([...context.artJob("", "")], [])

// The QML must route every art decision through those functions: the
// service's artUrl is the only source the card's Images bind to.
const service = fs.readFileSync(new URL("../Service.qml", import.meta.url), "utf8")
const widget = fs.readFileSync(new URL("../BarWidget.qml", import.meta.url), "utf8")
assert.match(service, /readonly property string artUrl: Model\.displayArtUrl\(mprisArtUrl, fetchedArtUrl\)/)
assert.match(service, /helperCommand\(Model\.artJob\(|var job = Model\.artJob\(mprisArtUrl, trackFileUrl\)/)
assert.doesNotMatch(service, /localArtUrl/)
assert.match(widget, /readonly property string artUrl: service \? service\.artUrl : ""/)
for (const m of widget.matchAll(/source:\s*([^\n]+)/g)) {
  if (/artUrl/i.test(m[1])) assert.equal(m[1].trim(), "root.artUrl")
}

// ---------------------------------------------------------- settings lookup

const ID = "io.github.punkscience.omarchy-scrobble"
const paused = { id: ID, enabled: false }
const inSection = (name, entry) => ({ layout: { left: [{ id: "omarchy.menu" }], [name]: [null, entry] } })

// Omarchy 4.0.3 and later: a plugin sees barConfig and no shellConfig.
for (const section of ["left", "centerBegin", "center", "centerEnd", "right", "tray"]) {
  assert.equal(context.settingsEntry(undefined, inSection(section, paused), ID), paused, section)
}
// Before 4.0.3: the whole file, where a plugin may sit outside the bar.
assert.equal(context.settingsEntry({ bar: inSection("right", paused), plugins: [] }, undefined, ID), paused)
assert.equal(context.settingsEntry({ bar: { layout: {} }, plugins: [paused] }, undefined, ID), paused)
// Nothing to read yet means defaults, not a crash.
for (const bar of [undefined, null, {}, { layout: null }, { layout: { right: null } }, inSection("right", { id: "other" })]) {
  assert.deepEqual({ ...context.settingsEntry(null, bar, ID) }, {})
}
// The service must hand over both, or one side of 4.0.3 loses its settings.
assert.match(service, /Model\.settingsEntry\(\s*shell \? shell\.shellConfig : null, shell \? shell\.barConfig : null, pluginId\)/)

// Omarchy can hand the service a barConfig that is one change behind, so what
// the widget shares has to win, and a click has to share it straight away.
assert.match(service, /: \(widgetSettings \|\| ownSettings\)/)
assert.match(widget, /updateEntryInline\(moduleName, entry\)\s*shareSettings\(\)/)
// A service from before 1.5.4 outlives the update; copying its empty settings
// would erase the user's from shell.json.
assert.match(widget, /var current = serviceAdopts \? service\.settings : settings/)
assert.match(widget, /if \(!serviceAdopts\) return/)
assert.match(widget, /onSettingsChanged: Qt\.callLater\(shareSettings\)/)
assert.match(widget, /onServiceChanged: Qt\.callLater\(shareSettings\)/)

// Neither side is known to be current when a widget first reports, so
// whatever either one has switched off stays off.
const start = (known, reported) => ({ ...context.startingSettings(known, reported) })
assert.deepEqual(start({ id: ID, enabled: false }, {}), { id: ID, enabled: false })
assert.deepEqual(start({ id: ID, playerFilter: "x" }, { enabled: false, playerFilter: "y" }), { id: ID, playerFilter: "x", enabled: false })
assert.deepEqual(start({ id: ID, publishLastFm: false }, { publishLastFm: true }), { id: ID, publishLastFm: false })
assert.deepEqual(start(null, { enabled: false }), { enabled: false })
assert.deepEqual(start(null, undefined), {})

// MPRIS hands over an artist as a string or a list depending on the player.
assert.equal(context.artistText("Ella Fitzgerald"), "Ella Fitzgerald")
assert.equal(context.artistText(["Ella Fitzgerald", "Louis Armstrong"]), "Ella Fitzgerald, Louis Armstrong")
assert.equal(context.artistText(["Ella Fitzgerald", "", null]), "Ella Fitzgerald")
assert.equal(context.artistText([]), "")
assert.equal(context.artistText(null), "")

// A title is the one field worth publishing on; radio streams often have
// nothing else.
assert.equal(context.isPublishable("", "Blue Skies"), true)
assert.equal(context.isPublishable("Ella Fitzgerald", ""), false)
assert.equal(context.isPublishable("", "   "), false)

assert.equal(context.statusContent("Ella Fitzgerald", "Blue Skies"), "Ella Fitzgerald - Blue Skies")
assert.equal(context.statusContent("", "Blue Skies"), "Blue Skies")
assert.equal(context.statusContent("Ella Fitzgerald", ""), "Ella Fitzgerald")

// Two different tracks must never collapse onto one signature, or the second
// one is silently never published.
const a = context.trackSignature("A", "B", "C")
assert.notEqual(a, context.trackSignature("A", "B", "D"))
assert.notEqual(a, context.trackSignature("A B", "C", ""))
assert.equal(a, context.trackSignature(" A ", "B", "C"))
assert.equal(context.trackSignature(["A"], "B", "C"), a)

// --------------------------------------------------------------- scrobbling

// ListenBrainz: half the track or four minutes, whichever is sooner.
assert.equal(context.listenThresholdMs(214000), 107000)     // 3:34 -> 1:47
assert.equal(context.listenThresholdMs(600000), 240000)     // 10:00 -> 4:00 cap
assert.equal(context.listenThresholdMs(60000), 30000)       // 1:00 -> 0:30
// Tracks under 30 seconds are never submitted.
assert.equal(context.listenThresholdMs(29999), 0)
assert.equal(context.listenThresholdMs(1000), 0)
// A player that reports no length still scrobbles, on the four-minute rule.
assert.equal(context.listenThresholdMs(0), 240000)
assert.equal(context.listenThresholdMs(undefined), 240000)
assert.equal(context.listenThresholdMs(-1), 240000)

assert.equal(context.shouldSubmitListen(214000, 106999), false)
assert.equal(context.shouldSubmitListen(214000, 107000), true)
assert.equal(context.shouldSubmitListen(214000, 500000), true)
// A jingle must not scrobble no matter how long it is left running.
assert.equal(context.shouldSubmitListen(10000, 999999), false)
assert.equal(context.shouldSubmitListen(0, 239000), false)
assert.equal(context.shouldSubmitListen(0, 240000), true)

// ------------------------------------------------------------------ display

const NPUB = "npub10elfcs4fr0l0r8af98jlmgdh9c8tcxjvz9qkw038js35mp4dma8qzvjptg"
const short = context.shortNpub(NPUB)
assert.ok(short.length < NPUB.length)
assert.ok(short.startsWith("npub10elfc"))
assert.ok(short.endsWith("zvjptg"))
assert.equal(context.shortNpub("npub1short"), "npub1short")
assert.equal(context.shortNpub(""), "")

assert.equal(context.identityLabel(null), "Not signed in")
assert.equal(context.identityLabel({ displayName: "Darryl", name: "dgw", npub: NPUB }), "Darryl")
assert.equal(context.identityLabel({ displayName: "", name: "dgw", npub: NPUB }), "dgw")
assert.equal(context.identityLabel({ nip05: "dgw@punk.science", npub: NPUB }), context.shortNpub(NPUB))
assert.equal(context.identityLabel({ npub: NPUB }), short)

assert.equal(context.formatDuration(214000), "3:34")
assert.equal(context.formatDuration(65000), "1:05")
assert.equal(context.formatDuration(9000), "0:09")
assert.equal(context.formatDuration(0), "")
assert.equal(context.formatDuration(undefined), "")

// ------------------------------------------------------------- status line

const base = {
  enabled: true,
  configured: true,
  hasTrack: true,
  playing: true,
  publishing: false,
  publishedNostr: true,
  publishedListenBrainz: true,
  lastError: "",
}

assert.equal(context.statusText(null), "Starting up")
assert.equal(context.statusText({ ...base, enabled: false }), "Publishing paused")
assert.equal(context.statusText({ ...base, configured: false }), "Not configured")
assert.equal(context.statusText({ ...base, hasTrack: false }), "Nothing playing")
assert.equal(context.statusText({ ...base, playing: false }), "Paused")
assert.equal(context.statusText({ ...base, publishing: true }), "Publishing…")
// A phone signer means a prompt is waiting on the handset; say so.
assert.equal(
  context.statusText({ ...base, publishing: true, remote: true }),
  "Waiting for your phone…"
)
assert.equal(context.statusText({ ...base, lastError: "relay refused" }), "relay refused")
assert.equal(context.statusText(base), "Published to Nostr · ListenBrainz")
assert.equal(context.statusText({ ...base, publishedListenBrainz: false }), "Published to Nostr")
assert.equal(context.statusText({ ...base, publishedNostr: false }), "Published to ListenBrainz")
const withLastFm = { ...base, publishedLastFm: true }
assert.equal(context.statusText(withLastFm), "Published to Nostr · ListenBrainz · Last.fm")
assert.equal(context.statusText({ ...withLastFm, publishedNostr: false }), "Published to ListenBrainz · Last.fm")
assert.equal(context.statusText({ ...withLastFm, publishedListenBrainz: false }), "Published to Nostr · Last.fm")
assert.equal(context.statusText({ ...withLastFm, publishedNostr: false, publishedListenBrainz: false }), "Published to Last.fm")
assert.equal(
  context.statusText({ ...base, publishedNostr: false, publishedListenBrainz: false }),
  "Not published"
)

// The precedence above matters: a paused player must not report itself as
// still published.
assert.equal(context.statusText({ ...base, playing: false, publishedNostr: true }), "Paused")

assert.equal(context.isLive(base), true)
assert.equal(context.isLive({ ...base, enabled: false }), false)
assert.equal(context.isLive({ ...base, playing: false }), false)
assert.equal(context.isLive({ ...base, configured: false }), false)
assert.equal(context.isLive(null), false)

console.log("all model checks passed")
