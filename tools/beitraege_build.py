"""Baut aus content/beitraege/<id>/beitrag.json die Seiten für gaijinmedia.de:
  /neu/            neueste Themen (aus Storys mit „Mehr in der Bio“), Filter nach Marke
  /archiv/         alle Beiträge, Filter nach Marke und Rubrik, Suche
  /b/<id>/         Detailseite je Beitrag
und setzt „Neu“-Bereiche in die Startseite und die Markenseiten ein (Platzhalter <!--BEITRAEGE:…-->).

Läuft in GitHub Actions vor dem Veröffentlichen. Ändert nur die Arbeitskopie des Laufs, nichts im Repository.
Nur Python-Standardbibliothek. Ungültige Beiträge werden übersprungen (mit Hinweis im Protokoll)."""
import datetime as dt, html, json, os, re, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content", "beitraege")
DOMAIN = "gaijinmedia.de"
SITE = "https://" + DOMAIN
E = lambda s: html.escape(str(s or ""), quote=True)

MARKEN = {
    "alpha":    {"name": "Alpha Planespotting", "pfad": "/alphaplanespotting/", "theme": "t-alpha",  "farbe": "#f7934a", "icon": "/assets/alpha-icon.png"},
    "prime":    {"name": "GaijinPrime",         "pfad": "/gaijinprime/",        "theme": "t-prime",  "farbe": "#ff2a2a", "icon": "/assets/gaijinprime-icon.jpg"},
    "suzuki":   {"name": "Suzuki Maniac",       "pfad": "/suzukimaniac/",       "theme": "t-suzuki", "farbe": "#f2c200", "icon": "/assets/suzuki-icon.svg"},
    "gm":       {"name": "GaijinMedia",         "pfad": "/",                    "theme": "t-gm",     "farbe": "#e1242a", "icon": "/assets/gaijinmedia-icon.png"},
    "spotdeck": {"name": "Spotdeck",            "pfad": "https://spotdeck.de",  "theme": "t-gm",     "farbe": "#f26b1c", "icon": "/assets/gaijinmedia-icon.png"},
}
RUBRIKEN = {
    "flugzeug": ("Flugzeug", "Aircraft"), "airline": ("Airline", "Airline"), "flughafen": ("Flughafen", "Airport"),
    "militaer": ("Militär", "Military"), "event": ("Event", "Event"), "video": ("Video", "Video"),
    "gaming": ("Gaming", "Gaming"), "auto": ("Auto", "Car"), "app": ("App", "App"), "allgemein": ("Allgemein", "General"),
}
PLATTFORMEN = [("instagram", "Instagram"), ("facebook", "Facebook"), ("youtube", "YouTube"), ("tiktok", "TikTok")]
MON_DE = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."]
MON_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def both(de, en=None):
    en = en if en else de
    if de == en:
        return E(de)
    return f'<span lang="de">{E(de)}</span><span lang="en">{E(en)}</span>'


def txt(feld, sprache):
    if isinstance(feld, dict):
        return (feld.get(sprache) or feld.get("de") or "").strip()
    return str(feld or "").strip()


def zeit(s):
    if not s:
        return None
    try:
        s = str(s).replace("Z", "+00:00")
        d = dt.datetime.fromisoformat(s) if "T" in s else dt.datetime.fromisoformat(s + "T12:00:00+00:00")
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except ValueError:
        return None


def datum(d):
    if not d:
        return ""
    return both(f"{d.day}. {MON_DE[d.month - 1]} {d.year}", f"{MON_EN[d.month - 1]} {d.day}, {d.year}")


def absaetze(text):
    teile = [t.strip() for t in re.split(r"\n\s*\n", text or "") if t.strip()]
    return "".join("<p>" + E(t).replace("\n", "<br>") + "</p>" for t in teile)


def jpeg_ohne_metadaten(pfad):
    """Entfernt EXIF/XMP (APP1) und andere Zusatzblöcke aus einer JPEG-Datei – zur Sicherheit, falls GPS-Daten drin sind."""
    try:
        d = open(pfad, "rb").read()
        if d[:2] != b"\xff\xd8":
            return False
        out = bytearray(b"\xff\xd8"); i = 2
        while i + 4 <= len(d):
            if d[i] != 0xFF:
                return False
            m = d[i + 1]
            if m == 0xDA:  # Bilddaten beginnen – Rest unverändert übernehmen
                out += d[i:]; break
            ln = int.from_bytes(d[i + 2:i + 4], "big")
            seg = d[i:i + 2 + ln]
            if m in (0xE1, 0xED, 0xFE) or (0xE3 <= m <= 0xEF):  # EXIF/XMP, IPTC, Kommentar, sonstige APPn
                pass
            else:
                out += seg
            i += 2 + ln
        open(pfad, "wb").write(bytes(out))
        return True
    except Exception:
        return False


def link_ok(u):
    return isinstance(u, str) and u.startswith("https://") and len(u) < 500 and not re.search(r"[\s\"'<>]", u)


# ---------- Beiträge einlesen ----------
def laden():
    beitraege, versteckt = [], []
    if not os.path.isdir(CONTENT):
        return beitraege, versteckt
    for ordner in sorted(os.listdir(CONTENT)):
        p = os.path.join(CONTENT, ordner, "beitrag.json")
        if not os.path.isfile(p):
            continue
        try:
            b = json.load(open(p, encoding="utf-8"))
        except Exception as fehler:
            print("Übersprungen (Datei nicht lesbar):", ordner, type(fehler).__name__); continue
        bid = b.get("id")
        if not isinstance(bid, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,80}", bid) or bid != ordner:
            print("Übersprungen (id ungültig oder passt nicht zum Ordnernamen):", ordner); continue
        if b.get("marke") not in MARKEN:
            print("Übersprungen (unbekannte Marke):", bid); continue
        if not txt(b.get("titel"), "de"):
            print("Übersprungen (Titel fehlt):", bid); continue
        if b.get("sichtbar") is False:
            versteckt.append(bid); continue
        b["_rubriken"] = [r for r in (b.get("rubriken") or []) if r in RUBRIKEN]
        b["_erst"] = zeit(b.get("veroeffentlicht"))
        b["_zuletzt"] = zeit(b.get("zuletzt_gezeigt")) or b["_erst"]
        b["_aufgenommen"] = zeit(b.get("aufgenommen"))
        bilder = []
        for bild in b.get("bilder") or []:
            name = (bild or {}).get("datei", "")
            if re.fullmatch(r"[a-z0-9._-]+\.jpe?g", name or "") and os.path.isfile(os.path.join(CONTENT, bid, name)):
                bilder.append(bild)
        b["_bilder"] = bilder
        vorschau = os.path.join(CONTENT, bid, "vorschau-1.jpg")
        b["_vorschau"] = f"/content/beitraege/{bid}/vorschau-1.jpg" if os.path.isfile(vorschau) else (
            f"/content/beitraege/{bid}/{bilder[0]['datei']}" if bilder else "")
        b["_links"] = [(k, n, b["links"][k]) for k, n in PLATTFORMEN if link_ok((b.get("links") or {}).get(k))]
        beitraege.append(b)
    alt = dt.datetime(2000, 1, 1, tzinfo=dt.timezone.utc)
    beitraege.sort(key=lambda x: (x["_zuletzt"] or alt, x["id"]), reverse=True)
    return beitraege, versteckt


# ---------- Bausteine ----------
def marke_badge(b):
    m = MARKEN[b["marke"]]
    return f'<span class="bk-marke" style="--mf:{m["farbe"]}">{E(m["name"])}</span>'


def rubrik_chips(b, klasse="bk-rubrik"):
    return "".join(f'<span class="{klasse}">{both(*RUBRIKEN[r])}</span>' for r in b["_rubriken"])


def karte(b):
    url = f"/b/{b['id']}/"
    bild = (f'<img loading="lazy" src="{E(b["_vorschau"])}" alt="{E(txt((b["_bilder"] or [{}])[0].get("alt"), "de"))}">'
            if b["_vorschau"] else '<span class="bk-ohnebild"></span>')
    plattform = "".join(f'<a class="bk-pf" href="{E(u)}" target="_blank" rel="noopener">{E(n)} ↗</a>' for _, n, u in b["_links"][:2])
    such = " ".join([txt(b.get("titel"), "de"), txt(b.get("titel"), "en"), txt(b.get("kurztext"), "de"),
                     json.dumps(b.get("flug") or {}, ensure_ascii=False)]).lower()
    return f'''<article class="bk" data-marke="{E(b['marke'])}" data-rubriken="{E(' '.join(b['_rubriken']))}" data-suche="{E(such)}">
<a class="bk-bild" href="{url}">{bild}{marke_badge(b)}</a>
<div class="bk-inhalt"><p class="bk-meta">{rubrik_chips(b)}<span class="bk-datum">{datum(b["_zuletzt"])}</span></p>
<h3><a href="{url}">{both(txt(b.get("titel"), "de"), txt(b.get("titel"), "en"))}</a></h3>
<p class="bk-kurz">{both(txt(b.get("kurztext"), "de"), txt(b.get("kurztext"), "en"))}</p>
<p class="bk-aktion"><a class="bk-mehr" href="{url}">{both("Mehr Infos", "More info")} →</a>{plattform}</p>
<p class="bk-domain">{DOMAIN}</p></div></article>'''


def neu_bereich(liste, titel, alle_link, marke_name=None):
    if not liste:
        return ""
    karten = "\n".join(karte(b) for b in liste)
    return f'''<section class="bk-neu">
<div class="bk-kopf"><p class="kicker">{both("Neu", "New")}</p><h2>{titel}</h2></div>
<div class="bk-raster">{karten}</div>
<p class="bk-alle"><a class="knopf" href="{alle_link}">{both("Alle neuen Beiträge", "All new posts")} →</a> <span class="bk-adresse">{DOMAIN}/neu</span></p>
</section>'''


def seite(titel, beschreibung, inhalt, theme="t-gm", aktiv="", og_bild="", url="/"):
    nav = [("/", "Start", "Home", ""), ("/neu/", "Neu", "New", "neu"), ("/archiv/", "Archiv", "Archive", "archiv"),
           ("/kontakt.html", "Kontakt", "Contact", "kontakt")]
    navhtml = "".join(f'<a href="{h}"{" class=aktiv" if k == aktiv and k else ""}>{both(d, e)}</a>' for h, d, e, k in nav)
    og = f'<meta property="og:image" content="{SITE}{E(og_bild)}"><meta name="twitter:card" content="summary_large_image">' if og_bild else ""
    return f'''<!doctype html>
<html lang="de" data-lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(titel)}</title>
<meta name="description" content="{E(beschreibung)}">
<link rel="canonical" href="{SITE}{E(url)}">
<meta property="og:title" content="{E(titel)}"><meta property="og:description" content="{E(beschreibung)}"><meta property="og:url" content="{SITE}{E(url)}"><meta property="og:type" content="article">{og}
<link rel="icon" href="/assets/gaijinmedia-icon.png">
<link rel="stylesheet" href="/style.css"><link rel="stylesheet" href="/assets/beitraege.css"><script>
(function(){{var d=document.documentElement,k="gaijinmedia-lang",l=null;
try{{l=localStorage.getItem(k)}}catch(e){{}}
if(!l){{l=(navigator.language||"de").toLowerCase().indexOf("de")===0?"de":"en"}}
function set(x){{d.setAttribute("data-lang",x);d.lang=x;var b=document.getElementById("sprache");if(b)b.textContent=x==="de"?"EN":"DE";try{{localStorage.setItem(k,x)}}catch(e){{}}}}
set(l);
document.addEventListener("DOMContentLoaded",function(){{var b=document.getElementById("sprache");set(d.getAttribute("data-lang")||l);if(b)b.addEventListener("click",function(){{set(d.getAttribute("data-lang")==="de"?"en":"de")}})}});
}})();
</script></head><body class="{theme}">
<header><div class="wrap kopf"><a class="marke" href="/"><img src="/assets/gaijinmedia-icon.png" alt="" width="37" height="32"><span>GAIJIN<b>MEDIA</b></span></a>
<nav>{navhtml}<button class="sprache" id="sprache" type="button" aria-label="Sprache / Language">EN</button></nav></div></header>
<main><div class="wrap">
{inhalt}
</div></main>
<footer><div class="wrap"><span>© 2026 GaijinMedia · {DOMAIN}</span><span><a href="/datenschutz.html">{both("Datenschutz", "Privacy")}</a> · <a href="/impressum.html">{both("Impressum", "Legal notice")}</a></span></div></footer>
<script src="/site.js" defer></script><script src="/assets/beitraege.js" defer></script>
</body></html>
'''


def filter_leiste(beitraege, mit_rubriken):
    marken = [k for k in MARKEN if any(b["marke"] == k for b in beitraege)]
    knoepfe = f'<button type="button" class="bf-chip aktiv" data-marke="">{both("Alle", "All")}</button>' + "".join(
        f'<button type="button" class="bf-chip" data-marke="{k}" style="--mf:{MARKEN[k]["farbe"]}">{E(MARKEN[k]["name"])}</button>' for k in marken)
    zeile2 = ""
    if mit_rubriken:
        rub = [r for r in RUBRIKEN if any(r in b["_rubriken"] for b in beitraege)]
        zeile2 = (f'<div class="bf-zeile"><button type="button" class="bf-chip bf-r aktiv" data-rubrik="">{both("Alle Rubriken", "All topics")}</button>' +
                  "".join(f'<button type="button" class="bf-chip bf-r" data-rubrik="{r}">{both(*RUBRIKEN[r])}</button>' for r in rub) + "</div>"
                  f'<input class="bf-suche" type="search" placeholder="Suchen: Typ, Kennzeichen, Airline …" aria-label="Suchen">')
    return f'<div class="bk-filter"><div class="bf-zeile">{knoepfe}</div>{zeile2}</div>'


def detail(b, alle):
    m = MARKEN[b["marke"]]
    tde, ten = txt(b.get("titel"), "de"), txt(b.get("titel"), "en")
    bilder = "".join(
        f'<figure><img src="/content/beitraege/{b["id"]}/{E(x["datei"])}" alt="{E(txt(x.get("alt"), "de"))}" {"" if i == 0 else "loading=lazy"}></figure>'
        for i, x in enumerate(b["_bilder"]))
    galerie = (f'<div class="bd-galerie{" mehrere" if len(b["_bilder"]) > 1 else ""}">{bilder}</div>'
               + (f'<p class="bd-wisch">{both("← Wischen für weitere Fotos →", "← Swipe for more photos →")} · {len(b["_bilder"])}</p>' if len(b["_bilder"]) > 1 else "")) if bilder else ""
    f = b.get("flug") or {}
    zeilen = []
    typ = " ".join(x for x in [f.get("typ_name"), f"({f['typ_icao']})" if f.get("typ_icao") else ""] if x).strip()
    if typ: zeilen.append((("Flugzeugtyp", "Aircraft type"), typ))
    if f.get("kennzeichen"): zeilen.append((("Kennzeichen", "Registration"), f["kennzeichen"]))
    if f.get("airline"): zeilen.append((("Airline", "Airline"), f["airline"] + (f" ({f['airline_icao']})" if f.get("airline_icao") else "")))
    fh = " ".join(x for x in [f.get("flughafen_name"), " / ".join(y for y in [f.get("flughafen_icao"), f.get("flughafen_iata")] if y)] if x)
    if fh: zeilen.append((("Flughafen", "Airport"), fh))
    if f.get("piste"): zeilen.append((("Piste", "Runway"), f["piste"]))
    for fa in b.get("fakten") or []:
        if isinstance(fa, dict) and fa.get("wert") and fa.get("de"):
            zeilen.append(((fa["de"], fa.get("en") or fa["de"]), fa["wert"]))
    if b["_aufgenommen"]: zeilen.append((("Aufgenommen", "Captured"), None))
    steck = "".join(f'<div><dt>{both(*k)}</dt><dd>{datum(b["_aufgenommen"]) if v is None else E(v)}</dd></div>' for k, v in zeilen)
    steckbrief = f'<dl class="bd-steckbrief">{steck}</dl>' if steck else ""
    links = "".join(f'<a class="knopf{"" if i == 0 else " aus"}" href="{E(u)}" target="_blank" rel="noopener">{both("Zum Beitrag auf " + n, "View on " + n)} ↗</a> '
                    for i, (_, n, u) in enumerate(b["_links"]))
    mehr = [x for x in alle if x["marke"] == b["marke"] and x["id"] != b["id"]][:3]
    mehr_html = (f'<section class="bk-neu"><div class="bk-kopf"><h2>{both("Mehr von " + m["name"], "More from " + m["name"])}</h2></div>'
                 f'<div class="bk-raster">{"".join(karte(x) for x in mehr)}</div></section>') if mehr else ""
    markenlink = m["pfad"]
    inhalt = f'''<article class="bd">
<p class="bd-zurueck"><a href="/neu/">← {both("Alle neuen Beiträge", "All new posts")}</a></p>
<p class="bk-meta">{marke_badge(b)}{rubrik_chips(b)}<span class="bk-datum">{datum(b["_erst"])}</span></p>
<h1>{both(tde, ten)}</h1>
<p class="lead">{both(txt(b.get("kurztext"), "de"), txt(b.get("kurztext"), "en"))}</p>
{galerie}
{steckbrief}
<div class="bd-text"><div lang="de">{absaetze(txt(b.get("text"), "de"))}</div><div lang="en">{absaetze(txt(b.get("text"), "en"))}</div></div>
{f'<p class="knoepfe bd-links">{links}</p>' if links else ""}
<p class="bd-adresse"><span>{DOMAIN}/b/{E(b["id"])}</span> · <a href="{markenlink}">{both("Zur Seite von " + m["name"], "Visit " + m["name"])} →</a></p>
</article>
{mehr_html}'''
    beschreibung = txt(b.get("kurztext"), "de") or tde
    og = f"/content/beitraege/{b['id']}/{b['_bilder'][0]['datei']}" if b["_bilder"] else ""
    return seite(f"{tde} – {m['name']}", beschreibung, inhalt, theme=m["theme"], og_bild=og, url=f"/b/{b['id']}/")


def schreiben(pfad, text):
    voll = os.path.join(ROOT, pfad)
    os.makedirs(os.path.dirname(voll), exist_ok=True)
    open(voll, "w", encoding="utf-8").write(text)


def einsetzen(pfad, marker, html_block):
    voll = os.path.join(ROOT, pfad)
    if not os.path.isfile(voll):
        return
    s = open(voll, encoding="utf-8").read()
    tag = f"<!--BEITRAEGE:{marker}-->"
    if tag in s:
        open(voll, "w", encoding="utf-8").write(s.replace(tag, html_block))


def main():
    beitraege, versteckt = laden()
    print(f"{len(beitraege)} Beiträge, {len(versteckt)} ausgeblendet")
    # Ausgeblendete Beiträge auch als Dateien aus dem Veröffentlichungsstand entfernen
    for bid in versteckt:
        shutil.rmtree(os.path.join(CONTENT, bid), ignore_errors=True)
    # Sicherheitsnetz: Metadaten (z. B. GPS) aus allen veröffentlichten Bildern entfernen
    for b in beitraege:
        ordner = os.path.join(CONTENT, b["id"])
        for name in os.listdir(ordner):
            if name.lower().endswith((".jpg", ".jpeg")):
                jpeg_ohne_metadaten(os.path.join(ordner, name))

    # /neu/
    neu_inhalt = f'''<section class="bk-seitenkopf"><p class="kicker">{both("Neu", "New")}</p>
<h1>{both("Mehr Infos zu meinen Storys", "More about my stories")}</h1>
<p class="lead">{both("Hier findest du die Themen aus meinen Storys ausführlich – mit Fotos, Details und Links.", "Here you'll find the topics from my stories in detail – with photos, facts and links.")}</p></section>
{filter_leiste(beitraege, False) if beitraege else ""}
<div class="bk-raster bk-liste">{"".join(karte(b) for b in beitraege[:24]) or f'<p class="bk-leer">{both("Bald gibt es hier die ersten Beiträge.", "The first posts are coming soon.")}</p>'}</div>
<p class="bk-keine" hidden>{both("Dazu gibt es gerade keine neuen Beiträge.", "No new posts for this right now.")}</p>
{f'<p class="bk-alle"><a class="knopf aus" href="/archiv/">{both("Ältere Beiträge im Archiv", "Older posts in the archive")} →</a></p>' if beitraege else ""}'''
    schreiben("neu/index.html", seite("Neu – GaijinMedia", "Die Themen aus meinen Storys ausführlich: Fotos, Details und Links.", neu_inhalt, aktiv="neu", url="/neu/"))

    # /archiv/
    archiv_inhalt = f'''<section class="bk-seitenkopf"><p class="kicker">{both("Archiv", "Archive")}</p>
<h1>{both("Alle Beiträge", "All posts")}</h1>
<p class="lead">{both("Alles, was schon in meinen Storys war – nach Marke und Rubrik sortierbar.", "Everything that has been in my stories – filter by brand and topic.")}</p></section>
{filter_leiste(beitraege, True) if beitraege else ""}
<div class="bk-raster bk-liste">{"".join(karte(b) for b in beitraege) or f'<p class="bk-leer">{both("Noch keine Beiträge.", "No posts yet.")}</p>'}</div>
<p class="bk-keine" hidden>{both("Keine Treffer.", "No results.")}</p>'''
    schreiben("archiv/index.html", seite("Archiv – GaijinMedia", "Alle Beiträge von GaijinMedia, Alpha Planespotting, GaijinPrime und Suzuki Maniac.", archiv_inhalt, aktiv="archiv", url="/archiv/"))

    # Detailseiten
    for b in beitraege:
        schreiben(f"b/{b['id']}/index.html", detail(b, beitraege))

    # Neu-Bereiche in bestehende Seiten
    einsetzen("index.html", "start", neu_bereich(beitraege[:3], both("Mehr Infos zu meinen Storys", "More about my stories"), "/neu/"))
    for k, pfad in (("alpha", "alphaplanespotting/index.html"), ("prime", "gaijinprime/index.html"), ("suzuki", "suzukimaniac/index.html")):
        liste = [b for b in beitraege if b["marke"] == k][:3]
        einsetzen(pfad, k, neu_bereich(liste, both("Neu bei " + MARKEN[k]["name"], "New at " + MARKEN[k]["name"]), f"/neu/?marke={k}"))
    print("fertig")


if __name__ == "__main__":
    main()
