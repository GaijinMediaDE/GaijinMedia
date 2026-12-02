document.addEventListener("DOMContentLoaded", function () {
  var de = function () { return document.documentElement.getAttribute("data-lang") !== "en"; };

  // Kontaktformular: baut eine fertige E-Mail und öffnet das Mailprogramm
  document.querySelectorAll("form.mailform").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = f.elements.name.value.trim();
      var text = f.elements.nachricht.value.trim();
      var an = f.elements.an ? f.elements.an.value : f.getAttribute("data-to");
      var sel = f.elements.an || f.elements.thema;
      var thema = sel.options[sel.selectedIndex].text;
      window.location.href = "mailto:" + an +
        "?subject=" + encodeURIComponent(thema + " – " + name) +
        "&body=" + encodeURIComponent(text + "\n\n— " + name);
    });
  });

  // Auswahllisten in der gewählten Sprache anzeigen
  function optionen() {
    document.querySelectorAll("option[data-de]").forEach(function (o) {
      o.textContent = o.getAttribute(de() ? "data-de" : "data-en");
    });
  }
  optionen();
  // Kontaktseite: Marke vorauswählen, wenn man von einer Markenseite kommt (?an=alpha)
  var an = new URLSearchParams(location.search).get("an");
  if (an) {
    var o = document.querySelector('select[name="an"] option[data-key="' + an.replace(/[^a-z]/g, "") + '"]');
    if (o) o.selected = true;
  }
  new MutationObserver(optionen).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang"] });

  // YouTube: Daten und Vorschaubilder liegen auf dieser Seite (data/), nichts wird von YouTube geladen
  document.querySelectorAll("section.yt").forEach(function (sec) {
    var basis = sec.getAttribute("data-json").replace(/youtube\.json$/, "");
    fetch(sec.getAttribute("data-json") + "?t=" + Date.now()).then(function (r) {
      if (!r.ok) throw 0; return r.json();
    }).then(function (d) {
      function datum(iso) {
        try { return new Date(iso).toLocaleDateString(de() ? "de-DE" : "en-GB", { day: "numeric", month: "short", year: "numeric" }); } catch (e) { return ""; }
      }
      function kachel(v) {
        var a = document.createElement("a");
        a.className = "yt-kachel"; a.href = "https://www.youtube.com/watch?v=" + v.id;
        a.target = "_blank"; a.rel = "noopener";
        a.innerHTML = '<span class="yt-bild"><img loading="lazy" alt="" src="' + basis + v.thumb + '"><span class="yt-play">▶</span></span>' +
          '<span class="yt-name"></span><span class="yt-info"></span>';
        a.querySelector(".yt-name").textContent = v.title;
        a.querySelector(".yt-info").textContent = datum(v.published) + (v.views ? " · " + v.views.toLocaleString(de() ? "de-DE" : "en-GB") + (de() ? " Aufrufe" : " views") : "");
        return a;
      }
      if (d.live && d.live.id) {
        var l = sec.querySelector(".yt-live");
        var a = document.createElement("a");
        a.className = "yt-live-karte"; a.href = "https://www.youtube.com/watch?v=" + d.live.id; a.target = "_blank"; a.rel = "noopener";
        a.innerHTML = '<span class="yt-bild"><img alt="" src="' + basis + d.live.thumb + '"><span class="live-badge">● LIVE</span><span class="yt-play gross">▶</span></span>' +
          '<span class="yt-live-text"><span class="kicker">' + (de() ? "Gerade live auf YouTube" : "Live now on YouTube") + '</span><span class="yt-live-titel"></span><span class="knopf">' + (de() ? "Jetzt zuschauen ↗" : "Watch now ↗") + '</span></span>';
        a.querySelector(".yt-live-titel").textContent = d.live.title || "Livestream";
        l.appendChild(a); l.hidden = false;
      }
      [["yt-neu", d.latest], ["yt-top", d.top]].forEach(function (p) {
        if (!p[1] || !p[1].length) return;
        var b = sec.querySelector("." + p[0]);
        var g = b.querySelector(".yt-raster");
        p[1].forEach(function (v) { g.appendChild(kachel(v)); });
        b.hidden = false;
      });
    }).catch(function () { /* keine Daten: nur der YouTube-Button bleibt sichtbar */ });
  });

  // Instagram: Daten und Bilder liegen auf dieser Seite (data/), nichts wird von Instagram geladen
  document.querySelectorAll("section.ig").forEach(function (sec) {
    var basis = sec.getAttribute("data-json").replace(/instagram_\w+\.json$/, "");
    fetch(sec.getAttribute("data-json") + "?t=" + Date.now()).then(function (r) {
      if (!r.ok) throw 0; return r.json();
    }).then(function (d) {
      function kachel(b, gross) {
        var a = document.createElement("a");
        a.className = "ig-kachel"; a.href = b.link; a.target = "_blank"; a.rel = "noopener";
        var art = b.type === "VIDEO" ? '<span class="ig-art">▶ Reel</span>' : (b.type === "CAROUSEL_ALBUM" ? '<span class="ig-art">❐</span>' : "");
        a.innerHTML = '<img loading="lazy" alt="" src="' + basis + b.thumb + '">' + art +
          '<span class="ig-zahlen">♥ ' + (b.likes || 0).toLocaleString(de() ? "de-DE" : "en-GB") + ' · 💬 ' + (b.comments || 0) + '</span>';
        a.setAttribute("aria-label", b.text || "Instagram");
        return a;
      }
      var da = false;
      [["ig-neu", d.latest], ["ig-top", d.top]].forEach(function (p) {
        var liste = (p[1] || []).filter(function (b) { return b.thumb; });
        if (!liste.length) return;
        var b = sec.querySelector("." + p[0]);
        var g = b.querySelector(".ig-raster");
        liste.forEach(function (x) { g.appendChild(kachel(x)); });
        b.hidden = false; da = true;
      });
      if (da) sec.hidden = false;
    }).catch(function () { /* noch keine Daten: Bereich bleibt versteckt */ });
  });
});
