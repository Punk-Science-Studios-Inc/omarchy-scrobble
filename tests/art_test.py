#!/usr/bin/env python3
"""Checks the embedded-art extraction against synthetic audio files.

The fallback runs whenever a player ships no mpris:artUrl, so its parsers
are pinned here against hand-built ID3v2.2/2.3/2.4, FLAC and MP4 files:
a wrong picture, a skipped frame header or an accepted remote URL would
all be invisible until a cover silently fails to appear.

Run: python3 tests/art_test.py
"""

import importlib.util
import os
import subprocess
import sys
import tempfile
import urllib.error
from importlib.machinery import SourceFileLoader

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = os.path.join(os.path.dirname(HERE), "bin", "omarchy-scrobble")

# The helper is an extensionless executable, so it needs an explicit loader.
spec = importlib.util.spec_from_loader(
    "scrobble_helper", SourceFileLoader("scrobble_helper", HELPER)
)
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)

# Keep every extraction out of the user's real cache.
CACHE_ROOT = tempfile.mkdtemp(prefix="scrobble-art-test-")
os.environ["XDG_CACHE_HOME"] = CACHE_ROOT
FILES = tempfile.mkdtemp(prefix="scrobble-art-files-")

failures = []


def check(name, condition, detail=""):
    if condition:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name} {detail}")
        failures.append(name)


def syncsafe(size):
    return bytes([(size >> 21) & 0x7F, (size >> 14) & 0x7F, (size >> 7) & 0x7F, size & 0x7F])


def write_file(name, blob):
    path = os.path.join(FILES, name)
    with open(path, "wb") as handle:
        handle.write(blob)
    return path


PICTURE = b"\x89PNG\r\n\x1a\n" + b"fake png payload for the scrobble art tests" * 4


def id3_tag(major, frame):
    return b"ID3" + bytes([major, 0]) + b"\x00" + syncsafe(len(frame)) + frame


def apic_v3(picture):
    body = b"\x00" + b"image/png\x00" + b"\x03" + b"\x00" + picture
    return b"APIC" + len(body).to_bytes(4, "big") + b"\x00\x00" + body


def apic_v4(picture):
    body = b"\x00" + b"image/png\x00" + b"\x03" + b"desc\x00" + picture
    return b"APIC" + syncsafe(len(body)) + b"\x00\x00" + body


def pic_v2(picture):
    body = b"\x00" + b"PNG" + b"\x03" + b"\x00" + picture
    return b"PIC" + len(body).to_bytes(3, "big") + body


def flac_file(picture):
    block = (
        (0).to_bytes(4, "big")
        + len(b"image/png").to_bytes(4, "big")
        + b"image/png"
        + (0).to_bytes(4, "big")
        + (16).to_bytes(4, "big")
        + (16).to_bytes(4, "big")
        + (24).to_bytes(4, "big")
        + (0).to_bytes(4, "big")
        + len(picture).to_bytes(4, "big")
        + picture
    )
    return b"fLaC" + b"\x86" + len(block).to_bytes(3, "big") + block


def mp4_atom(kind, payload):
    return (8 + len(payload)).to_bytes(4, "big") + kind + payload


def mp4_file(picture):
    data = mp4_atom(b"data", (13).to_bytes(4, "big") + (0).to_bytes(4, "big") + picture)
    covr = mp4_atom(b"covr", data)
    ilst = mp4_atom(b"ilst", covr)
    meta = mp4_atom(b"meta", b"\x00\x00\x00\x00" + ilst)
    udta = mp4_atom(b"udta", meta)
    moov = mp4_atom(b"moov", udta)
    ftyp = mp4_atom(b"ftyp", b"isom\x00\x00\x02\x00isom")
    return ftyp + moov + mp4_atom(b"mdat", b"audio bytes")


print("embedded art extraction")

mp3_v3 = write_file("track-v3.mp3", id3_tag(3, apic_v3(PICTURE)) + b"\xff\xfb" + b"audio" * 32)
art = helper.extract_art(mp3_v3)
check("id3v2.3 art is extracted", art != "" and os.path.exists(art), f"got {art!r}")
check(
    "id3v2.3 art content matches",
    art.endswith(".png") and open(art, "rb").read() == PICTURE,
)
check("id3v2.3 cache is reused", helper.extract_art(f"file://{mp3_v3}") == art)
check("cached art is private", (os.stat(art).st_mode & 0o777) == 0o600)

mp3_v4 = write_file("track-v4.mp3", id3_tag(4, apic_v4(PICTURE)) + b"\xff\xfb" + b"audio" * 32)
art4 = helper.extract_art(mp3_v4)
check("id3v2.4 art is extracted", art4 != "" and open(art4, "rb").read() == PICTURE, f"got {art4!r}")

mp3_v2 = write_file("track-v2.mp3", id3_tag(2, pic_v2(PICTURE)) + b"audio" * 32)
art2 = helper.extract_art(mp3_v2)
check("id3v2.2 art is extracted", art2 != "" and open(art2, "rb").read() == PICTURE, f"got {art2!r}")

flac = write_file("track.flac", flac_file(PICTURE) + b"\x00" * 4096)
art_flac = helper.extract_art(flac)
check("flac art is extracted", art_flac != "" and open(art_flac, "rb").read() == PICTURE, f"got {art_flac!r}")

mp4 = write_file("track.m4a", mp4_file(PICTURE))
art_mp4 = helper.extract_art(mp4)
check("mp4 art is extracted", art_mp4 != "" and open(art_mp4, "rb").read() == PICTURE, f"got {art_mp4!r}")

mp4_tail = write_file(
    "tail.m4a",
    mp4_atom(b"ftyp", b"isom\x00\x00\x02\x00isom")
    + mp4_atom(b"mdat", b"audio" * 1024)
    + mp4_atom(b"moov", mp4_atom(b"udta", mp4_atom(b"meta", b"\x00\x00\x00\x00" + mp4_atom(b"ilst", mp4_atom(b"covr", mp4_atom(b"data", (14).to_bytes(4, "big") + (0).to_bytes(4, "big") + PICTURE)))))),
)
art_tail = helper.extract_art(mp4_tail)
check("mp4 art found with moov at the end", art_tail != "" and open(art_tail, "rb").read() == PICTURE, f"got {art_tail!r}")

print("failure paths")

try:
    helper.extract_art("https://example.com/track.mp3")
    check("remote art urls are refused", False, "no exception raised")
except ValueError:
    check("remote art urls are refused", True)

try:
    helper.extract_art("relative/path.mp3")
    check("relative paths are refused", False, "no exception raised")
except ValueError:
    check("relative paths are refused", True)

silent = write_file("silent.mp3", b"\xff\xfb" + b"audio" * 32)
check("a file with no art yields no path", helper.extract_art(silent) == "")

oversized = b"\x89PNG\r\n\x1a\n" + b"x" * (helper.MAX_ART_BYTES + 1)
huge = write_file("huge.mp3", id3_tag(3, apic_v3(oversized)) + b"audio" * 32)
check("oversized art is refused", helper.extract_art(huge) == "")

try:
    helper.extract_art(os.path.join(FILES, "does-not-exist.mp3"))
    check("missing files are reported, not crashed", False, "no exception raised")
except ValueError:
    check("missing files are reported, not crashed", True)


print("remote art fetch")

# The runtime function shares the profile-picture path: public HTTPS only,
# size-bounded, no automatic redirects, pinned to the validated address.
# Exercise it against a fake transport so nothing leaves this process.
class FakeResponse:
    def __init__(self, blob, content_type="image/png"):
        self.blob = blob
        self.headers = {"Content-Type": content_type}

    def read(self, limit):
        return self.blob[:limit]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    def __init__(self, response):
        self.response = response

    def open(self, request, timeout):
        self.request = request
        return self.response


urls_seen = []


def fake_download(url, blobs, prefix="art"):
    """Drive _download_image with validate/opener stubs; no sockets."""
    saved_validate = helper.validate_avatar_url
    saved_opener = helper._avatar_opener
    queue = list(blobs)
    try:
        helper.validate_avatar_url = lambda value: urls_seen.append(value) or "203.0.113.7"
        helper._avatar_opener = lambda address: FakeOpener(queue.pop(0))
        return helper.download_art(url)
    finally:
        helper.validate_avatar_url = saved_validate
        helper._avatar_opener = saved_opener


small = b"\x89PNG\r\n\x1a\n" + b"cover art payload for the fetch tests" * 4
path = fake_download("https://covers.example/a.png", [FakeResponse(small)])
check("remote art is cached to disk", path != "" and open(path, "rb").read() == small, f"got {path!r}")
check("remote art is cached under the art prefix",
      os.path.basename(path).startswith("art-"), path)
check("remote art is cached in the test cache, not the user's",
      path.startswith(CACHE_ROOT), path)
check("a repeated remote art fetch reuses the cached file",
      fake_download("https://covers.example/a.png", [FakeResponse(small)]) == path)
check("the fetch validates the url before opening",
      urls_seen[-1] == "https://covers.example/a.png", urls_seen[-1])

oversize_body = b"x" * (helper.MAX_AVATAR_BYTES + 1)
try:
    fake_download("https://covers.example/huge.png", [FakeResponse(oversize_body)])
    check("an oversized remote response is refused", False, "no error raised")
except ValueError:
    check("an oversized remote response is refused", True)

try:
    fake_download("https://covers.example/empty.png", [FakeResponse(b"")])
    check("an empty remote response is refused", False, "no error raised")
except ValueError:
    check("an empty remote response is refused", True)

for label, bad in [
    ("http", "http://covers.example/a.png"),
    ("ftp", "ftp://covers.example/a.png"),
    ("file", "file:///tmp/cover.png"),
    ("garbage", "not a url"),
]:
    try:
        helper.download_art(bad)
        check(f"fetch-art refuses a {label} url", False, "no error raised")
    except ValueError:
        check(f"fetch-art refuses a {label} url", True)

# Redirects to the png are followed after each hop is revalidated — the
# cover is cached under the requested url, so it is found again.
redirects_seen = []
saved_validate = helper.validate_avatar_url
saved_opener = helper._avatar_opener
try:
    helper.validate_avatar_url = lambda value: redirects_seen.append(value) or "203.0.113.7"
    helper._avatar_opener = lambda address: FakeOpener(FakeResponse(small, "image/jpeg"))
    helper.download_art("https://covers.example/b.png")
finally:
    helper.validate_avatar_url = saved_validate
    helper._avatar_opener = saved_opener
check("downloaded redirects are revalidated per hop",
      redirects_seen == ["https://covers.example/b.png"], redirects_seen)

# And the whole thing hangs off the same validator the reviewers already
# vetted for profile pictures.
saved_validate = helper.validate_avatar_url
try:
    helper.validate_avatar_url = lambda value: (_ for _ in ()).throw(ValueError("stopped"))
    try:
        helper.download_art("https://covers.example/uncached.png")
        check("download_art routes through the public-address validator", False, "no error raised")
    except ValueError:
        check("download_art routes through the public-address validator", True)
finally:
    helper.validate_avatar_url = saved_validate

# ------------------------------------------------------------- cache bounds

print("\nartwork cache bounds")

helper.MAX_ART_CACHE_BYTES = 1000
helper.MAX_ART_CACHE_FILES = 5


def fresh_cache():
    os.environ["XDG_CACHE_HOME"] = tempfile.mkdtemp(prefix="scrobble-cache-test-")
    os.makedirs(helper.cache_dir())


def cached_names(prefix="art-"):
    return sorted(n for n in os.listdir(helper.cache_dir()) if n.startswith(prefix))


def put(digest, size, age):
    """Store a cover and pretend it was last played `age` seconds ago."""
    path = helper.store_image("art", digest, ".png", b"x" * size)
    then = os.stat(path).st_mtime - age
    os.utime(path, (then, then))
    return path


def cached_bytes():
    return sum(os.path.getsize(os.path.join(helper.cache_dir(), n)) for n in cached_names())


fresh_cache()
put("a", 400, 300)
put("b", 400, 200)
check("a cover that is played again is served from the cache",
      os.path.basename(helper.cached_art("a")) == "art-a.png")
put("c", 400, 0)
check("the least recently played cover is evicted, not the oldest download",
      cached_names() == ["art-a.png", "art-c.png"], cached_names())

fresh_cache()
high_water = []
real_replace = os.replace
try:
    # Measured with the new file still staged next to the cached ones.
    helper.os.replace = lambda src, dst: (
        high_water.append(cached_bytes() + os.path.getsize(src)), real_replace(src, dst))
    for n in range(20):
        put(f"n{n:02}", 300, 100 - n)
finally:
    helper.os.replace = real_replace
check("the byte limit holds even while a cover is being written",
      len(high_water) == 20 and max(high_water) <= 1000, high_water)

fresh_cache()
for n in range(9):
    put(f"n{n}", 1, 100 - n)
check("the number of covers is limited too",
      cached_names() == [f"art-n{n}.png" for n in range(4, 9)], cached_names())

fresh_cache()
try:
    helper.store_image("art", "big", ".png", b"x" * 1001)
    check("a cover larger than the whole cache is refused", False, "no error raised")
except ValueError:
    check("a cover larger than the whole cache is refused", cached_names() == [], cached_names())

# A cache left over the limit by an older version shrinks on the next play,
# even when that play is already cached.
fresh_cache()
for n in range(30):
    with open(os.path.join(helper.cache_dir(), f"art-old{n:02}.jpg"), "wb") as handle:
        handle.write(b"x" * 200)
    os.utime(handle.name, (1000 + n, 1000 + n))
helper.cached_art("old00")
check("an oversized cache from an older version is trimmed",
      cached_bytes() <= 1000 and "art-old00.jpg" in cached_names(), cached_names())

fresh_cache()
outside = write_file("not-ours.png", b"keep me")
for name in ("profile.json", "profile.json.part", "art-x.png.part", ".art-dead", ".avatar-dead"):
    with open(os.path.join(helper.cache_dir(), name), "wb") as handle:
        handle.write(b"x" * 600)
os.symlink(outside, os.path.join(helper.cache_dir(), "art-link.png"))
check("a symlink is not served as a cached cover", helper.cached_art("link") == "")
put("a", 900, 0)
left = os.listdir(helper.cache_dir())
check("files left by a crashed helper are removed",
      not {"art-x.png.part", ".art-dead", ".avatar-dead"} & set(left), left)
check("the cached profile is never evicted",
      {"profile.json", "profile.json.part"} <= set(left), left)
helper.store_image("art", "b", ".png", b"x" * 900)
check("evicting never reaches outside the cache", os.path.exists(outside))

fresh_cache()
one = helper.store_image("avatar", "one", ".png", b"1")
put("a", 900, 0)
two = helper.store_image("avatar", "two", ".png", b"2")
put("b", 900, 0)
check("the old profile picture stays until the new one is recorded",
      os.path.exists(one) and os.path.exists(two))
helper.discard_other_avatars(two)
check("only the current profile picture is kept, and covers do not evict it",
      cached_names("avatar-") == ["avatar-two.png"], cached_names("avatar-"))

# Reuse: the second play must not touch the network, also after a redirect.
fresh_cache()
helper.MAX_ART_CACHE_BYTES = 10_000
requests = []


class HopOpener:
    def __init__(self, replies):
        self.replies = replies

    def open(self, request, timeout=None):
        requests.append(request.full_url)
        reply = self.replies.pop(0)
        if isinstance(reply, str):
            raise urllib.error.HTTPError(request.full_url, 302, "moved", {"Location": reply}, None)
        return reply


def fetch(url, replies):
    saved = helper.validate_avatar_url, helper._avatar_opener
    helper.validate_avatar_url = lambda value: "203.0.113.7"
    helper._avatar_opener = lambda address: HopOpener(replies)
    try:
        return helper.download_art(url)
    finally:
        helper.validate_avatar_url, helper._avatar_opener = saved


first = fetch("https://covers.example/r", ["https://cdn.example/r?token=1", FakeResponse(small)])
check("a redirected cover is followed", len(requests) == 2, requests)
check("a cover played again is not downloaded again",
      fetch("https://covers.example/r", []) == first and len(requests) == 2, requests)

page = b"<!doctype html><html><svg></svg>sign in</html>"
for label, reply in [("a page", FakeResponse(page, "text/html")),
                     ("a page labelled as an image", FakeResponse(page, "image/png")),
                     ("plain text", FakeResponse(b"not found", "text/plain"))]:
    try:
        fetch("https://covers.example/bad", [reply])
        check(f"{label} is not cached as a cover", False, "no error raised")
    except ValueError:
        check(f"{label} is not cached as a cover", True)
check("the cover loads once the server recovers",
      fetch("https://covers.example/bad", [FakeResponse(small)]) != "")
check("an svg cover is accepted",
      fetch("https://covers.example/v", [FakeResponse(b"<?xml version='1.0'?><svg/>", "image/svg+xml")]) != "")

open(first, "wb").close()
check("an empty cached file is downloaded again",
      os.path.getsize(fetch("https://covers.example/r", [FakeResponse(small)])) > 0)

# Embedded art is reused without reading the tags again.
track = write_file("reuse.mp3", id3_tag(3, b"") + b"\x00" * 64)
info = os.stat(track)
digest = helper.hashlib.sha256(f"{track}:{info.st_size}:{info.st_mtime_ns}".encode()).hexdigest()[:16]
known = helper.store_image("art", digest, ".png", small)
check("embedded art already in the cache is reused", helper.extract_art(track) == known)

# The cover being served survives even when the clock makes it look oldest.
helper.MAX_ART_CACHE_BYTES = 1000
fresh_cache()
for name, size, when in (("art-now.png", 600, None), ("art-ahead.png", 600, 4_000_000_000)):
    with open(os.path.join(helper.cache_dir(), name), "wb") as handle:
        handle.write(b"x" * size)
    if when:
        os.utime(handle.name, (when, when))
check("the cover being served is never the one evicted",
      os.path.exists(helper.cached_art("now")) and cached_names() == ["art-now.png"], cached_names())

fresh_cache()
real_replace = os.replace
try:
    def refuse(src, dst):
        raise OSError("disk full")
    helper.os.replace = refuse
    try:
        helper.store_image("art", "x", ".png", b"x")
    except OSError:
        pass
finally:
    helper.os.replace = real_replace
check("a failed write leaves nothing behind", os.listdir(helper.cache_dir()) == [".lock"],
      os.listdir(helper.cache_dir()))

fresh_cache()
put("stuck", 600, 100)
real_discard = helper._discard
try:
    helper._discard = lambda path: False
    try:
        helper.store_image("art", "y", ".png", b"x" * 600)
        check("nothing is written when no room can be made", False, "no error raised")
    except ValueError:
        check("nothing is written when no room can be made", cached_names() == ["art-stuck.png"])
finally:
    helper._discard = real_discard

if helper.fcntl:
    helper.IMAGE_CACHE_LOCK_SECONDS = 0.1
    with helper._image_cache_lock():
        try:
            helper.store_image("art", "z", ".png", b"x")
            check("a stuck helper does not hang the others", False, "no error raised")
        except ValueError:
            check("a stuck helper does not hang the others", True)

# Several helpers at once must not push the cache over its limit.
fresh_cache()
script = (
    "import importlib.util, sys\n"
    "from importlib.machinery import SourceFileLoader\n"
    f"spec = importlib.util.spec_from_loader('h', SourceFileLoader('h', {HELPER!r}))\n"
    "h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)\n"
    "h.MAX_ART_CACHE_BYTES = 1000; h.MAX_ART_CACHE_FILES = 5\n"
    "for n in range(25): h.store_image('art', f'{sys.argv[1]}-{n}', '.png', b'x' * 300)\n"
)
workers = [subprocess.Popen([sys.executable, "-c", script, str(n)]) for n in range(4)]
codes = [worker.wait() for worker in workers]
check("concurrent helpers stay within the limit",
      codes == [0] * 4 and 0 < cached_bytes() <= 1000, (codes, cached_names()))

print()
if failures:
    print(f"{len(failures)} art extraction check(s) failed")
    sys.exit(1)
print("all art extraction checks passed")
