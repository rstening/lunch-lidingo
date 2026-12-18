from datetime import date
from pathlib import Path

import pytest

from scraper.model import ParseError
from scraper.readers import firren

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 18)

DAY_CARD = """
<article><header><h3>{day}</h3><div>{date}</div></header>
<ul><li><div><div>{dish}</div></div><p>{desc}</p></li></ul></article>
"""


def _fixture() -> str:
    return (FIX / "firren.html").read_text(encoding="utf-8")


def test_parse_firren_fixture():
    weeks = firren.parse(_fixture(), TODAY)
    assert len(weeks) == 1
    w = weeks[0]
    assert (w.year, w.week, w.week_known) == (2026, 51, True)
    assert sorted(w.days) == ["1", "2", "3", "4", "5"]
    assert w.days["1"][0].name == "Coq au vin (tupp i vin) med syltlök, bacon och pilaffris"
    assert w.days["5"][0].name == "Boeuf bourguignon med potatismos"


def test_each_day_has_one_dish_although_the_page_lists_the_week_twice():
    # The page renders the week once for phones and once for wide screens.
    w = firren.parse(_fixture(), TODAY)[0]
    assert all(len(v) == 1 for v in w.days.values())


def test_lunch_price_is_set_on_every_dish():
    w = firren.parse(_fixture(), TODAY)[0]
    assert all(d.price == 160 for dishes in w.days.values() for d in dishes)


def test_only_the_weekly_lunch_is_read():
    w = firren.parse(_fixture(), TODAY)[0]
    names = [d.name for dishes in w.days.values() for d in dishes]
    assert not any("Gäddqueneller" in n for n in names)  # "Dagens lyx"
    assert not any("Toast Skagen" in n for n in names)   # "Klassikerna"
    assert not any("Idag" in n for n in names)


def test_description_is_appended_to_the_dish():
    html = DAY_CARD.format(day="Måndag", date="2026-12-14", dish="Fisksoppa",
                           desc="Med saffransaioli")
    w = firren.parse(html, TODAY)[0]
    assert w.days["1"][0].name == "Fisksoppa Med saffransaioli"
    assert w.days["1"][0].price is None


def test_a_dish_with_its_own_price_keeps_it():
    html = "<p>Dagens lunch: 160 kr</p>" + DAY_CARD.format(
        day="Onsdag", date="2026-12-16", dish="Hummer <span>395 kr</span>", desc="")
    dish = firren.parse(html, TODAY)[0].days["3"][0]
    assert (dish.name, dish.price) == ("Hummer", 395)


def test_week_comes_from_the_heading_when_cards_have_no_dates():
    html = "<h2>Vecka <!-- -->2<!-- --> · <!-- -->2027</h2>" + DAY_CARD.format(
        day="Tisdag", date="", dish="Stekt strömming", desc="")
    w = firren.parse(html, date(2027, 1, 12))[0]
    assert (w.year, w.week, w.week_known) == (2027, 2, True)


def test_week_is_a_guess_when_the_page_gives_none():
    html = DAY_CARD.format(day="Tisdag", date="", dish="Stekt strömming", desc="")
    w = firren.parse(html, TODAY)[0]
    assert (w.year, w.week, w.week_known) == (2026, 51, False)


def test_parse_firren_empty_raises():
    with pytest.raises(ParseError):
        firren.parse("<html><body>nothing</body></html>", TODAY)


def test_read_uses_get():
    weeks = firren.read(lambda url, headers=None: _fixture().encode("utf-8"),
                        "https://firren.org/bistro/", TODAY)
    assert weeks[0].week == 51
