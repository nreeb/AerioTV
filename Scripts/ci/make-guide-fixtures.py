#!/usr/bin/env python3
"""Writes a small fake M3U playlist and XMLTV guide for the CI guide screenshots.

Channel names are made up. Programmes cover about 3 hours back to 14 hours ahead
of "now" so the guide always has data on screen, with a mix of episodes, NEW and
LIVE flags, long titles and the superscript title tags some providers append.

Usage: make-guide-fixtures.py OUTPUT_DIR [BASE_URL]
"""
import datetime
import random
import sys
from pathlib import Path
from xml.sax.saxutils import escape

out = Path(sys.argv[1])
base = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8080"
out.mkdir(parents=True, exist_ok=True)

CHANNELS = [
    ("Prairie Public News", "News"), ("Harbour City TV", "General"), ("Metro Channel Nine", "General"),
    ("World News Network", "News"), ("Weekend News Channel", "News"), ("Sports Arena One", "Sports"),
    ("Sports Arena Two", "Sports"), ("Kids Corner", "Kids"), ("Movie Vault", "Movies"),
    ("Cooking With Friends", "General"), ("Nature And Science", "General"), ("Classic Comedy Club", "General"),
    ("Regional Weather Now", "News"), ("Late Night Live Network", "General"),
]
TITLES = [
    "Morning Report", "Land and Sea", "Judy and Friends", "Cash Trip", "The Perspective", "Question Hour",
    "Global Update", "State of the Nation With Dana Lake and Jake Porter", "Weekend Edition", "Newsroom Tonight",
    "Garden Hour", "Paid Programming", "Scented Candles", "Inside Politics", "Kitchen Rescue", "Wild Planet",
    "Backyard Builders", "Evening Headlines", "Comedy Half Hour", "Big Game Replay",
]
SUBS = ["The Long Weekend", "Out of Season", "Family Business", "Second Chances", "Final Cut", "Open Road"]
SUPERSCRIPT_NEW = "ᴺᵉʷ"   # superscript "New"
SUPERSCRIPT_LIVE = "ᴸᶦᵛᵉ"  # superscript "Live"

now = datetime.datetime.now(datetime.timezone.utc).replace(second=0, microsecond=0)
start = (now - datetime.timedelta(hours=3)).replace(minute=(now.minute // 30) * 30)
end = now + datetime.timedelta(hours=14)


def stamp(t):
    return t.strftime("%Y%m%d%H%M%S +0000")


m3u = ["#EXTM3U"]
xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<tv generator-info-name="aerio-ci-fixture">']
for n, (name, group) in enumerate(CHANNELS, start=1):
    cid = f"ch{n}"
    m3u.append(f'#EXTINF:-1 tvg-id="{cid}" tvg-chno="{n}" tvg-name="{escape(name)}" group-title="{group}",{escape(name)}')
    m3u.append(f"{base}/stream/{n}.m3u8")
    xml.append(f'<channel id="{cid}"><display-name>{escape(name)}</display-name></channel>')

for n, (name, group) in enumerate(CHANNELS, start=1):
    rng = random.Random(n * 7919)
    t = start - datetime.timedelta(minutes=rng.choice([0, 30]))
    while t < end:
        minutes = rng.choice([30, 30, 60, 60, 60, 90, 120])
        stop = t + datetime.timedelta(minutes=minutes)
        title = rng.choice(TITLES)
        flags = ""
        if rng.random() < 0.18:
            title += " " + SUPERSCRIPT_NEW
        elif rng.random() < 0.08:
            title += " " + SUPERSCRIPT_LIVE
        elif rng.random() < 0.15:
            flags += "<new />"
        elif rng.random() < 0.06:
            flags += "<live />"
        sub = ""
        if rng.random() < 0.4:
            sub = f"<sub-title>{rng.choice(SUBS)}</sub-title>"
            flags += f'<episode-num system="onscreen">S{rng.randint(1, 9)}E{rng.randint(1, 24)}</episode-num>'
        desc = f"{title.split(' ' + SUPERSCRIPT_NEW)[0]} on {name}. A made up description used only for guide screenshots."
        xml.append(
            f'<programme start="{stamp(t)}" stop="{stamp(stop)}" channel="ch{n}">'
            f"<title>{escape(title)}</title>{sub}<desc>{escape(desc)}</desc>"
            f"<category>{group}</category>{flags}</programme>"
        )
        t = stop
xml.append("</tv>")

(out / "test.m3u").write_text("\n".join(m3u) + "\n", encoding="utf-8")
(out / "test.xml").write_text("\n".join(xml) + "\n", encoding="utf-8")
print(f"wrote {len(CHANNELS)} channels to {out}")
