"""Render data/menus.json into docs/index.html (static, no JavaScript)."""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

from scraper.tags import guess_tags
from scraper.weeks import (DAY_NAMES, DAY_SHORT, display_date, format_date,
                           iso_week, week_dates)

DATA_PATH = Path("data/menus.json")
OUT_PATH = Path("docs/index.html")
TZ = ZoneInfo("Europe/Stockholm")
STALE_AFTER = timedelta(days=7)

CSS = """
@font-face { font-family: "Geist"; src: url("fonts/Geist-Variable.woff2") format("woff2");
             font-weight: 100 900; font-style: normal; font-display: swap; }
:root { color-scheme: light; --bg: #fafafa; --text: #121212; --text-2: rgba(18, 18, 18, 0.595);
        --disabled: rgba(18, 18, 18, 0.185); --line: rgba(18, 18, 18, 0.068); --accent: #24cc5c; }
* { box-sizing: border-box; }
html { font-size: 16px; }
body { margin: 0; padding: 48px 16px 32px; font: 16px/1.5 "Geist", -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
       color: var(--text); background: var(--bg); }
main { max-width: 640px; margin: 0 auto; }
@media (min-width: 640px) { body { padding: 96px 24px 48px; } }
header h1 { font-size: 1rem; font-weight: 500; margin: 0; }
header p { margin: 0; color: var(--text-2); }
.datumrad { display: none; }
.dagval { position: absolute; opacity: 0; pointer-events: none; }
.flikar { position: relative; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0;
          margin: 32px 0 48px; padding: 4px; border-radius: 999px;
          background: var(--line); box-shadow: inset 0 1px 2px rgba(18, 18, 18, 0.06);
          -webkit-user-select: none; user-select: none; -webkit-tap-highlight-color: transparent; }
.flikar label { position: relative; z-index: 1; display: flex; flex-direction: column; align-items: center;
                justify-content: center; min-height: 48px; padding: 0 2px; border-radius: 999px;
                cursor: pointer; font-weight: 500; line-height: 1.2; text-align: center;
                color: var(--text-2); transition: color 160ms ease; }
.flikar label.idag::after { content: ""; position: absolute; left: 50%; bottom: 6px; width: 5px; height: 5px;
                            margin-left: -2.5px; border-radius: 50%; background: var(--accent); }
.indikator { position: absolute; z-index: 0; top: 4px; bottom: 4px; left: 4px; width: calc((100% - 8px) / 5);
             border-radius: 999px; transition: transform 280ms cubic-bezier(0.32, 0.72, 0, 1); }
.indikator::before { content: ""; position: absolute; inset: 0; border-radius: inherit;
                     background: rgba(250, 250, 250, 0.72);
                     -webkit-backdrop-filter: blur(12px) saturate(180%); backdrop-filter: blur(12px) saturate(180%);
                     border: 1px solid rgba(250, 250, 250, 0.9);
                     box-shadow: 0 1px 1px rgba(18, 18, 18, 0.04), 0 4px 14px rgba(18, 18, 18, 0.1),
                                 inset 0 1px 0 rgba(250, 250, 250, 1), inset 0 -1px 1px rgba(18, 18, 18, 0.05);
                     transition: transform 160ms ease-out; }
.flikar:has(label:active) .indikator::before { transform: scale(0.96); }
.flikar { touch-action: pan-y; }
.flikar.drar { cursor: grabbing; }
.flikar.drar .indikator { transition: transform 60ms ease-out; }
.flikar.drar .indikator::before { transform: scale(1.06); }
@media (prefers-reduced-motion: reduce) { .indikator, .indikator::before { transition: none; } }
.dag { display: none; }
.dagrubrik { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0);
             white-space: nowrap; margin: 0; font-size: 1rem; }
.lista { display: grid; grid-template-columns: 1fr; gap: 48px; }
@media (min-width: 640px) { .lista { gap: 64px; } }
.rubrik { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline;
          column-gap: 16px; }
}
.restaurang h3 { font-size: 1rem; font-weight: 500; margin: 0; }
.restaurang h3 a { color: var(--text); text-decoration: none; }
@media (hover: hover) and (pointer: fine) { .restaurang h3 a:hover { text-decoration: underline; } }
.tider { color: var(--text-2); font-size: 1rem; }
.restaurang ul { list-style: none; margin: 16px 0 0; padding: 0; display: grid; gap: 12px; }
/* Dish row: the dish always starts at the left edge; badge and price sit together on the right. */
.restaurang li { display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: 12px;
                 align-items: baseline; }
.ratt { min-width: 0; }
.hoger { display: flex; gap: 12px; align-items: baseline; justify-self: end; }
.taggar { display: flex; gap: 6px; }
.tagg { display: inline-flex; align-items: center; justify-content: center; height: 22px; padding: 0 9px;
        border-radius: 999px; background: var(--line); color: var(--text-2);
        font-size: 14px; font-weight: 500; line-height: 1; text-transform: capitalize; white-space: nowrap; }
.pris { color: var(--text-2); white-space: nowrap; font-variant-numeric: tabular-nums; }
/* The dish column ends 8px before the lunch hours begin: header and dish rows share the same two
   columns through subgrid, so the right column is as wide as the widest of the hours, badge and price. */
@supports (grid-template-columns: subgrid) {
  .restaurang { display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: 8px; }
  .restaurang > * { grid-column: 1 / -1; }
  .rubrik { display: grid; grid-template-columns: subgrid; column-gap: 8px; }
  .rubrik h3 { grid-column: 1; }
  .tider { grid-column: 2; justify-self: end; white-space: nowrap; }
  .restaurang ul { grid-template-columns: subgrid; }
  .restaurang li { grid-column: 1 / -1; grid-template-columns: subgrid; column-gap: 8px; }
}
.notis, .info, .tom { margin: 16px 0 0; font-size: 1rem; color: var(--text-2); }
.tom a { color: var(--text); text-decoration: underline; text-underline-offset: 3px; }
footer { margin: 96px 0 0; font-size: 14px; color: var(--text-2); }
footer p { margin: 0 0 4px; }
.upphov { color: var(--disabled); }
"""


DRAG_JS = """
(function () {
  var nav = document.querySelector(".flikar");
  var pill = nav && nav.querySelector(".indikator");
  if (!nav || !pill || !window.PointerEvent) return;
  var radios = [1, 2, 3, 4, 5].map(function (n) { return document.getElementById("dag-" + n); });
  var start = null, moved = false, samples = [], pos = 0;

  function seg() { return (nav.clientWidth - 8) / 5; }
  function current() { for (var i = 0; i < 5; i++) { if (radios[i].checked) return i; } return 0; }
  function damp(d) { return d * 0.25; }

  nav.addEventListener("pointerdown", function (e) {
    if (e.button !== 0) return;
    start = { x: e.clientX, y: e.clientY, id: e.pointerId };
    moved = false;
    samples = [];
  });

  nav.addEventListener("pointermove", function (e) {
    if (!start || e.pointerId !== start.id) return;
    var dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (!moved) {
      if (Math.abs(dx) < 6 || Math.abs(dx) < Math.abs(dy)) return;
      moved = true;
      try { nav.setPointerCapture(e.pointerId); } catch (err) { /* pointer already gone */ }
      nav.classList.add("drar");
    }
    var w = seg(), max = 4 * w;
    var x = e.clientX - nav.getBoundingClientRect().left - 4 - w / 2;
    if (x < 0) x = -damp(-x);
    if (x > max) x = max + damp(x - max);
    pos = x;
    pill.style.transform = "translateX(" + x + "px)";
    var now = performance.now();
    samples.push([now, e.clientX]);
    while (samples.length > 2 && now - samples[0][0] > 100) samples.shift();
  });

  function finish(e) {
    if (!start || e.pointerId !== start.id) return;
    var wasDrag = moved;
    start = null;
    if (!wasDrag) return;
    var w = seg(), target = Math.round(pos / w);
    var fresh = samples.length > 1 && performance.now() - samples[samples.length - 1][0] < 80;
    if (fresh) {  // only a movement that is still going on at release counts as a flick
      var a = samples[0], b = samples[samples.length - 1];
      var v = (b[1] - a[1]) / Math.max(1, b[0] - a[0]);
      if (Math.abs(v) > 0.4) target = v > 0 ? Math.floor(pos / w) + 1 : Math.ceil(pos / w) - 1;
    }
    target = Math.max(0, Math.min(4, target));
    nav.classList.remove("drar");
    pill.style.transform = "";
    radios[target].checked = true;
    radios[target].dispatchEvent(new Event("change", { bubbles: true }));
  }
  nav.addEventListener("pointerup", finish);
  nav.addEventListener("pointercancel", finish);

  // A drag must not also count as a tap on the label under the finger.
  nav.addEventListener("click", function (e) {
    if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; }
  }, true);
})();
"""


def _tab_css() -> str:
    rules = []
    for n in range(1, 6):
        rules.append(f"#dag-{n}:checked ~ #d-{n} {{ display: block; }}")
        rules.append(f"#dag-{n}:checked ~ header #h-{n} {{ display: block; }}")
        rules.append(f"#dag-{n}:checked ~ .flikar .indikator "
                     f"{{ transform: translateX({(n - 1) * 100}%); }}")
        rules.append(f'#dag-{n}:checked ~ .flikar label[for="dag-{n}"] '
                     "{ font-weight: 600; color: var(--text); }")
        rules.append(f"#dag-{n}:focus-visible ~ .flikar .indikator::before "
                     "{ outline: 2px solid var(--text); outline-offset: 2px; }")
    return "\n".join(rules)


def pick_week(restaurant: dict, year: int, week: int) -> Tuple[Optional[dict], Optional[str]]:
    weeks = restaurant.get("weeks") or []
    if not weeks:
        return None, None
    for w in weeks:
        if (w.get("year"), w.get("week")) == (year, week):
            return w, None
    latest = max(weeks, key=lambda w: (w.get("year", 0), w.get("week", 0)))
    latest_key = (latest["year"], latest["week"])
    this_key = (year, week)
    if latest_key > this_key:
        # Only weeks newer than today's exist: never show a future week as
        # today's lunch.
        return None, "Veckans meny saknas."
    # Only older weeks exist: the restaurant has not put this week's menu up yet.
    # Never show an old week's dishes as this week's.
    return None, "Veckans meny är inte upplagd än."


def _is_stale(restaurant: dict, now: datetime) -> bool:
    if not restaurant.get("error"):
        return False
    last = restaurant.get("last_success")
    if not last:
        return True
    dt = datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return now - dt > STALE_AFTER


def _last_success_text(restaurant: dict) -> Optional[str]:
    last = restaurant.get("last_success")
    if not restaurant.get("error") or not last:
        return None
    dt = datetime.strptime(last, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).astimezone(TZ)
    return f"Senast hämtad {format_date(dt.date())}."


# Words and one-letter codes restaurants use to mark allergens (and, at Pocket, meat type).
_ALLERGEN_WORDS = ("gluten|laktos|mjölk|ägg|fisk|skaldjur|kräftdjur|blötdjur|soja|sesam|senap|selleri"
                   "|nötter|jordnötter|mandel|lupin|svaveldioxid|sulfit|fågel|fläsk|nötkött|lamm|vilt")
_ALLERGEN_PARENS = re.compile(
    r"\s*\((?:\s*(?:" + _ALLERGEN_WORDS + r"|[glän])\s*(?:[,/]|\boch\b)?)+\s*\)", re.IGNORECASE)
_ALLERGEN_TAIL = re.compile(r"\s+[GLÄN](?:\s*,\s*[GLÄN])*\s*$")
_INCLUDED = re.compile(r"\b(?:ingår|ink|inkl|inklusive)\b", re.IGNORECASE)


def without_allergens(name: str) -> str:
    """Drop allergen markings like "(Gluten, Laktos)", "(G/L)" or a trailing "G,L,Ä"."""
    text = _ALLERGEN_PARENS.sub("", name)
    text = _ALLERGEN_TAIL.sub("", text)
    return text.strip()


def included_text(notes: str) -> str:
    """Keep only the sentence(s) saying what the lunch includes, ending with a period."""
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(notes.split()))
    kept = [x for x in sentences if _INCLUDED.search(x)]
    if not kept:
        return ""
    text = " ".join(kept)
    return text if text.endswith((".", "!", "?")) else text + "."


def _dish_html(d: dict) -> str:
    name = without_allergens(d.get("name", ""))
    # Restaurants that mark their dishes win; otherwise guess from the words.
    tags = d.get("tags") or guess_tags(name)
    right = []
    if tags:
        badges = "".join(f'<span class="tagg">{escape(t)}</span>' for t in tags)
        right.append(f'<span class="taggar">{badges}</span>')
    if d.get("price") is not None:
        price = str(int(d["price"]))
        if d.get("price_to"):
            price += f"-{int(d['price_to'])}"
        right.append(f'<span class="pris">{price} kr</span>')
    parts = ["<li>", f'<span class="ratt">{escape(name)}</span>']
    if right:
        parts.append(f'<span class="hoger">{"".join(right)}</span>')
    parts.append("</li>")
    return "".join(parts)


def _fetch_failed_html(r: dict) -> str:
    """The notice shown when there is no menu to show, linking to the source."""
    url = escape(r["url"], quote=True)
    return f'Kunde inte hämta menyn, <a href="{url}">se restaurangens sida</a>.'


def _card_html(r: dict, week: Optional[dict], notice: Optional[str],
               day: int, now: datetime) -> str:
    out = ['<article class="restaurang">']
    out.append('<div class="rubrik">')
    out.append(f'<h3><a href="{escape(r["url"], quote=True)}">{escape(r["name"])}</a></h3>')
    if r.get("lunch_hours"):
        out.append(f'<span class="tider">Lunch {escape(r["lunch_hours"])}</span>')
    out.append("</div>")
    if _is_stale(r, now):
        out.append(f'<p class="tom">{_fetch_failed_html(r)}</p>')
        out.append("</article>")
        return "\n".join(out)
    if week is None:
        text = escape(notice) if notice else _fetch_failed_html(r)
        out.append(f'<p class="tom">{text}</p>')
        out.append("</article>")
        return "\n".join(out)
    dishes = (week.get("days") or {}).get(str(day)) or []
    if dishes:
        out.append("<ul>" + "".join(_dish_html(d) for d in dishes) + "</ul>")
    else:
        out.append('<p class="tom">Ingen meny är upplagd för den här dagen än.</p>')
    notices = [n for n in (notice, _last_success_text(r)) if n]
    if notices:
        out.append(f'<p class="notis">{escape(" ".join(notices))}</p>')
    # What the lunch includes comes first, then our own short extra facts.
    lines = [included_text(week.get("notes") or "")] + list(week.get("extras") or [])
    lines = [escape(x) for x in lines if x]
    if lines:
        out.append(f'<p class="info">{"<br>".join(lines)}</p>')
    out.append("</article>")
    return "\n".join(out)


def load_order(path: str = "restaurants.yaml") -> List[str]:
    """Restaurant ids in the order they should appear on the page."""
    import yaml
    with open(path, encoding="utf-8") as f:
        return [entry["id"] for entry in yaml.safe_load(f)]


def render(data: dict, today: date, order: Optional[List[str]] = None) -> str:
    shown = display_date(today)
    year, week = iso_week(shown)
    dates = week_dates(year, week)
    now = datetime.strptime(data["generated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    updated = now.astimezone(TZ)
    restaurants = data.get("restaurants", [])
    if order:
        rank = {rid: i for i, rid in enumerate(order)}
        restaurants = sorted(restaurants, key=lambda r: rank.get(r.get("id"), len(rank)))
    restaurant_weeks = [(r,) + pick_week(r, year, week) for r in restaurants]

    parts: List[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="sv"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    # Keep the page out of search engines. Do not add a robots.txt that blocks crawling:
    # crawlers must be able to fetch the page to see this tag.
    parts.append('<meta name="robots" content="noindex, nofollow, noarchive">')
    parts.append("<title>Dagens lunch. Lidingö.</title>")
    parts.append('<link rel="icon" href="favicon.svg" type="image/svg+xml">')
    parts.append('<link rel="icon" href="favicon-32.png" type="image/png" sizes="32x32">')
    parts.append('<link rel="icon" href="icon-192.png" type="image/png" sizes="192x192">')
    parts.append('<link rel="apple-touch-icon" href="apple-touch-icon.png">')
    parts.append(f"<style>{CSS}\n{_tab_css()}</style></head><body><main>")
    for n in range(1, 6):
        checked = " checked" if n == shown.isoweekday() else ""
        parts.append(f'<input type="radio" name="dag" class="dagval" id="dag-{n}"{checked}>')
    parts.append("<header><h1>Dagens lunch. Lidingö.</h1>")
    # One date line per weekday; CSS shows the one for the selected day.
    for n in range(1, 6):
        parts.append(f'<p class="datumrad" id="h-{n}">{DAY_NAMES[n - 1].capitalize()} '
                     f'{format_date(dates[n - 1])}.</p>')
    # The week is the same for every day, so it gets its own line and never moves.
    parts.append(f'<p class="vecka">Vecka {week}.</p>')
    parts.append("</header>")
    parts.append('<nav class="flikar" aria-label="Välj dag">')
    parts.append('<span class="indikator" aria-hidden="true"></span>')
    for n in range(1, 6):
        today_cls = ' class="idag"' if dates[n - 1] == today else ""
        today_label = ' aria-label="' + DAY_SHORT[n - 1] + ', idag"' if dates[n - 1] == today else ""
        parts.append(f'<label for="dag-{n}"{today_cls}{today_label}>{DAY_SHORT[n - 1]}</label>')
    parts.append("</nav>")
    for n in range(1, 6):
        parts.append(f'<section class="dag" id="d-{n}">')
        parts.append(f'<h2 class="dagrubrik">{DAY_NAMES[n - 1].capitalize()} {format_date(dates[n - 1])}</h2>')
        parts.append('<div class="lista">')
        for r, w, notice in restaurant_weeks:
            parts.append(_card_html(r, w, notice, n, now))
        parts.append("</div></section>")
    # Footer lines are labels, not sentences, so they have no final period.
    parts.append(f"<footer><p>Uppdaterad {format_date(updated.date())} {updated:%H:%M}</p>"
                 f'<p class="upphov">© {updated.year} Richard Stening</p></footer>')
    parts.append(f"</main><script>{DRAG_JS}</script></body></html>")
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    today = datetime.now(TZ).date()
    if argv and len(argv) > 0:
        today = date.fromisoformat(argv[0])
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(render(data, today, order=load_order()), encoding="utf-8")
    print(f"Skrev {OUT_PATH}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
