#!/usr/bin/env python3
"""FORK-ONLY (Apple Simulation). Writes a fake M3U playlist and XMLTV guide.

Usage: fake_tv.py OUTPUT_DIR BASE_URL
"""
# Made-up channels; programmes from 3 h ago to 14 h ahead of now.
import datetime, random, sys
from pathlib import Path
from xml.sax.saxutils import escape
out, base = Path(sys.argv[1]), sys.argv[2]
out.mkdir(parents=True, exist_ok=True)
CH = [("Prairie Public News","News"),("Harbour City TV","General"),("Metro Channel Nine","General"),
      ("World News Network","News"),("Weekend News Channel","News"),("Sports Arena One","Sports"),
      ("Sports Arena Two","Sports"),("Kids Corner","Kids"),("Movie Vault","Movies"),
      ("Cooking With Friends","General"),("Nature And Science","General"),("Classic Comedy Club","General"),
      ("Regional Weather Now","News"),("Late Night Live Network","General")]
TI = ["Morning Report","Land and Sea","Judy and Friends","Cash Trip","The Perspective","Question Hour",
      "Global Update","State of the Nation With Dana Lake and Jake Porter","Weekend Edition",
      "Newsroom Tonight","Garden Hour","Inside Politics","Kitchen Rescue","Wild Planet",
      "Backyard Builders","Evening Headlines","Comedy Half Hour","Big Game Replay"]
SUBS = ["The Long Weekend","Out of Season","Family Business","Second Chances","Final Cut","Open Road"]
now = datetime.datetime.now(datetime.timezone.utc).replace(second=0, microsecond=0)
start = (now - datetime.timedelta(hours=3)).replace(minute=(now.minute // 30) * 30)
end = now + datetime.timedelta(hours=14)
st = lambda t: t.strftime("%Y%m%d%H%M%S +0000")
m3u = ["#EXTM3U"]
xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<tv generator-info-name="aerio-ci-fixture">']
for n, (name, group) in enumerate(CH, 1):
    m3u += [f'#EXTINF:-1 tvg-id="ch{n}" tvg-chno="{n}" tvg-name="{escape(name)}" group-title="{group}",{escape(name)}',
            f"{base}/stream/{n}.m3u8"]
    xml.append(f'<channel id="ch{n}"><display-name>{escape(name)}</display-name></channel>')
for n, (name, group) in enumerate(CH, 1):
    rng = random.Random(n * 7919)
    t = start - datetime.timedelta(minutes=rng.choice([0, 30]))
    while t < end:
        stop = t + datetime.timedelta(minutes=rng.choice([30, 30, 60, 60, 60, 90, 120]))
        title = rng.choice(TI); extra = ""
        if rng.random() < 0.15: extra += "<new />"
        if rng.random() < 0.4:
            extra += f"<sub-title>{rng.choice(SUBS)}</sub-title>"
            extra += f'<episode-num system="onscreen">S{rng.randint(1,9)}E{rng.randint(1,24)}</episode-num>'
        xml.append(f'<programme start="{st(t)}" stop="{st(stop)}" channel="ch{n}"><title>{escape(title)}</title>'
                   f"{extra}<desc>{escape(title)} on {escape(name)}. Made-up test data.</desc>"
                   f"<category>{group}</category></programme>")
        t = stop
xml.append("</tv>")
(out / "test.m3u").write_text("\n".join(m3u) + "\n")
(out / "test.xml").write_text("\n".join(xml) + "\n")
print(f"wrote {len(CH)} channels")
