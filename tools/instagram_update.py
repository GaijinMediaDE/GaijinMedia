"""Holt die neuesten und die beliebtesten Instagram-Beiträge (Fotos, Karussells, Reels)
und legt sie mit Vorschaubildern in data/ ab. Läuft automatisch über GitHub Actions.
Pro Konto wird ein Zugangsschlüssel als GitHub-Secret gebraucht (siehe KONTEN).
Fehlt ein Schlüssel, wird das Konto einfach übersprungen."""
import datetime, json, os, subprocess, urllib.parse, urllib.request

KONTEN = {  # Seite: Name des GitHub-Secrets
    "alpha": "IG_TOKEN_ALPHA",
    "prime": "IG_TOKEN_PRIME",
    "suzuki": "IG_TOKEN_SUZUKI",
    "gm": "IG_TOKEN_GM",
}
API = "https://graph.instagram.com"
FELDER = "id,caption,media_type,media_url,thumbnail_url,permalink,timestamp,like_count,comments_count"


def json_laden(url):
    return json.load(urllib.request.urlopen(url, timeout=30))


def verlaengern(name, token):
    """Schlüssel einmal am Tag verlängern (gilt sonst nur 60 Tage)."""
    jetzt = datetime.datetime.utcnow()
    if not (jetzt.hour == 3 and jetzt.minute < 20) and os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch":
        return token
    try:
        neu = json_laden(f"{API}/refresh_access_token?" + urllib.parse.urlencode(
            {"grant_type": "ig_refresh_token", "access_token": token})).get("access_token")
        if neu and neu != token:
            if os.environ.get("GH_TOKEN"):
                subprocess.run(["gh", "secret", "set", name], input=neu.encode(), check=True)
                print(name, "verlängert und gespeichert")
            else:
                print(name, "verlängert – neuer Schlüssel konnte nicht gespeichert werden (GH_SECRET_PAT fehlt)")
            return neu
        print(name, "verlängert")
    except Exception as fehler:
        print(name, "Verlängerung nicht möglich:", type(fehler).__name__)
    return token


FB = "https://graph.facebook.com/v26.0"


def medien_laden(name, token):
    """Neuer Weg (Unified Login, graph.facebook.com); sonst alter Weg (Instagram Login)."""
    try:
        konten = json_laden(f"{FB}/me/assigned_instagram_accounts?" + urllib.parse.urlencode({"access_token": token})).get("data", [])
        if konten:
            k = konten[0]
            ig_id = k.get("id") or (k.get("instagram_account") or {}).get("id")
            return json_laden(f"{FB}/{ig_id}/media?" + urllib.parse.urlencode(
                {"fields": FELDER, "limit": 50, "access_token": token})).get("data", [])
    except Exception as fehler:
        print(name, "Unified Login nicht nutzbar, versuche Instagram Login:", type(fehler).__name__)
    token = verlaengern(name, token)
    return json_laden(f"{API}/me/media?" + urllib.parse.urlencode(
        {"fields": FELDER, "limit": 50, "access_token": token})).get("data", [])


for seite, name in KONTEN.items():
    token = os.environ.get(name)
    if not token:
        continue
    try:
        daten = medien_laden(name, token)
    except Exception as fehler:
        print(seite, "Instagram nicht abrufbar:", type(fehler).__name__)
        continue

    ordner = os.path.join("data", "ig", seite)
    os.makedirs(ordner, exist_ok=True)
    beitraege = []
    for b in daten:
        quelle = b.get("thumbnail_url") if b.get("media_type") == "VIDEO" else b.get("media_url")
        if not quelle:
            continue
        beitraege.append({
            "id": b["id"],
            "type": b.get("media_type"),
            "link": b.get("permalink"),
            "time": b.get("timestamp"),
            "likes": b.get("like_count", 0),
            "comments": b.get("comments_count", 0),
            "text": (b.get("caption") or "").split("\n")[0][:120],
            "_quelle": quelle,
        })

    neueste = beitraege[:6]
    top = sorted(beitraege, key=lambda x: x["likes"], reverse=True)[:3]
    benutzt = set()
    for b in {x["id"]: x for x in neueste + top}.values():
        datei = b["id"] + ".jpg"
        pfad = os.path.join(ordner, datei)
        try:
            if not os.path.exists(pfad):
                open(pfad, "wb").write(urllib.request.urlopen(b["_quelle"], timeout=30).read())
            b["thumb"] = f"ig/{seite}/{datei}"
            benutzt.add(datei)
        except Exception:
            b["thumb"] = ""
    for b in beitraege:
        b.pop("_quelle", None)
    for datei in os.listdir(ordner):
        if datei not in benutzt:
            os.remove(os.path.join(ordner, datei))

    json.dump({"latest": neueste, "top": top}, open(os.path.join("data", f"instagram_{seite}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(seite, f"{len(neueste)} neueste, {len(top)} top")
