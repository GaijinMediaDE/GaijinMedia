// Beiträge: Filter nach Marke/Rubrik und Suche (Neu- und Archivseite)
document.addEventListener("DOMContentLoaded", function () {
  var f = document.querySelector(".bk-filter");
  if (!f) return;
  var karten = [].slice.call(document.querySelectorAll(".bk-liste .bk"));
  var keine = document.querySelector(".bk-keine");
  var marke = new URLSearchParams(location.search).get("marke") || "";
  var rubrik = "", suche = "";
  function anwenden() {
    var n = 0;
    karten.forEach(function (k) {
      var ok = (!marke || k.getAttribute("data-marke") === marke) &&
        (!rubrik || (" " + k.getAttribute("data-rubriken") + " ").indexOf(" " + rubrik + " ") >= 0) &&
        (!suche || (k.getAttribute("data-suche") || "").indexOf(suche) >= 0);
      k.hidden = !ok; if (ok) n++;
    });
    if (keine) keine.hidden = n > 0;
    f.querySelectorAll(".bf-chip[data-marke]").forEach(function (c) { c.classList.toggle("aktiv", c.getAttribute("data-marke") === marke); });
    f.querySelectorAll(".bf-chip[data-rubrik]").forEach(function (c) { c.classList.toggle("aktiv", c.getAttribute("data-rubrik") === rubrik); });
  }
  f.addEventListener("click", function (e) {
    var c = e.target.closest(".bf-chip"); if (!c) return;
    if (c.hasAttribute("data-marke")) {
      marke = c.getAttribute("data-marke");
      try { history.replaceState(null, "", marke ? "?marke=" + marke : location.pathname); } catch (x) {}
    }
    if (c.hasAttribute("data-rubrik")) rubrik = c.getAttribute("data-rubrik");
    anwenden();
  });
  var s = f.querySelector(".bf-suche");
  if (s) s.addEventListener("input", function () { suche = s.value.trim().toLowerCase(); anwenden(); });
  anwenden();
});
