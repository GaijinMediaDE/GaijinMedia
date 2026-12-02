"""Holt die neuesten Videos und den Live-Status von YouTube und legt sie in data/ ab.
Läuft automatisch über GitHub Actions (siehe .github/workflows/website.yml).
Benötigt nur Python – keine Zusatzpakete, kein API-Schlüssel."""
import json, os, re, urllib.request
import xml.etree.ElementTree as ET

KANAL = "UCxvXrLeSjFL8C5HdDeytaYA"  # Alpha Planespotting
ZIEL = "data"
BILDER = os.path.join(ZIEL, "yt")
KOPF = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36",
        "Accept-Language": "de-DE,de;q=0.9,en;q=0.8"}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}


def laden(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=30).read()


def bild(video_id, name, varianten):
    pfad = os.path.join(BILDER, name)
    for v in varianten:
        try:
            daten = laden(f"https://i.ytimg.com/vi/{video_id}/{v}.jpg")
            if len(daten) > 2000:
                open(pfad, "wb").write(daten)
                return "yt/" + name
        except Exception:
            pass
    return None


os.makedirs(BILDER, exist_ok=True)
videos = []
feed = ET.fromstring(laden(f"https://www.youtube.com/feeds/videos.xml?channel_id={KANAL}"))
for e in feed.findall("a:entry", NS):
    vid = e.find("yt:videoId", NS).text
    stats = e.find("media:group/media:community/media:statistics", NS)
    videos.append({
        "id": vid,
        "title": e.find("a:title", NS).text,
        "published": e.find("a:published", NS).text,
        "views": int(stats.get("views", 0)) if stats is not None else 0,
    })

live = None
try:
    html = laden(f"https://www.youtube.com/channel/{KANAL}/live").decode("utf-8", "ignore")
    m = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', html)
    if m and '"isLiveNow":true' in html:
        t = re.search(r'<meta name="title" content="([^"]*)"', html)
        live = {"id": m.group(1), "title": t.group(1) if t else "Livestream"}
except Exception as fehler:
    print("Live-Status nicht abrufbar:", fehler)

neueste = videos[:6]
top = sorted(videos, key=lambda v: v["views"], reverse=True)[:3]
benutzt = set()
# neueste und top enthalten dieselben Objekte – das Bild wird je Video nur einmal geladen
for v in {x["id"]: x for x in neueste + top}.values():
    v["thumb"] = bild(v["id"], v["id"] + ".jpg", ["mqdefault", "hqdefault"]) or ""
    benutzt.add(v["id"] + ".jpg")
if live:
    live["thumb"] = bild(live["id"], "live.jpg", ["maxresdefault_live", "hqdefault_live", "hqdefault"]) or ""
    benutzt.add("live.jpg")

for datei in os.listdir(BILDER):
    if datei not in benutzt:
        os.remove(os.path.join(BILDER, datei))

json.dump({"live": live, "latest": neueste, "top": top}, open(os.path.join(ZIEL, "youtube.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(neueste)} neueste, {len(top)} top, live: {bool(live)}")
