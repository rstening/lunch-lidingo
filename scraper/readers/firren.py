"""Firren bistro: one card per weekday, each with the day's dish."""
import re
from collections import Counter
from datetime import date
from typing import Callable, List, Optional, Tuple

from bs4 import BeautifulSoup

from scraper.model import Dish, ParseError, WeekMenu, clean
from scraper.weeks import day_index, iso_week, year_for_week

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
WEEK_RE = re.compile(r"\bVecka\s+(\d{1,2})\b(?:\s*\W\s*(\d{4})\b)?", re.I)
LUNCH_PRICE_RE = re.compile(r"Dagens lunch:?\s*(\d+)\s*kr", re.I)
DISH_PRICE_RE = re.compile(r"\s*(\d+)\s*kr$", re.I)


def _dish(li, lunch_price: Optional[int]) -> Optional[Dish]:
    desc_el = li.find("p")
    desc = clean(desc_el.get_text(" ")) if desc_el else ""
    if desc_el:
        desc_el.extract()
    name = clean(li.get_text(" "))
    price = lunch_price
    own_price = DISH_PRICE_RE.search(name)
    if own_price:
        price = int(own_price.group(1))
        name = name[:own_price.start()]
    name = clean(f"{name} {desc}")
    return Dish(name=name, price=price) if name else None


def _week(text: str, dates: List[date], today: date) -> Tuple[int, int, bool]:
    if dates:
        (year, week), _ = Counter(iso_week(d) for d in dates).most_common(1)[0]
        return year, week, True
    m = WEEK_RE.search(text)
    if m and 1 <= int(m.group(1)) <= 53:
        week = int(m.group(1))
        year = int(m.group(2)) if m.group(2) else year_for_week(week, today)
        return year, week, True
    year, week = iso_week(today)
    return year, week, False


def parse(html: str, today: date) -> List[WeekMenu]:
    soup = BeautifulSoup(html, "html.parser")
    text = clean(soup.get_text(" "))
    price_match = LUNCH_PRICE_RE.search(text)
    lunch_price = int(price_match.group(1)) if price_match else None

    days = {}
    dates = []
    # The week is rendered twice (phones and wide screens); the second copy
    # of a day simply replaces the first.
    for heading in soup.find_all(["h2", "h3", "h4"]):
        idx = day_index(clean(heading.get_text(" ")))
        card = heading.find_parent("article")
        if not idx or card is None:
            continue
        m = DATE_RE.search(card.get_text(" "))
        if m:
            try:
                dates.append(date.fromisoformat(m.group(0)))
            except ValueError:
                pass
        dishes = [d for d in (_dish(li, lunch_price) for li in card.find_all("li")) if d]
        if dishes:
            days[str(idx)] = dishes
    if not days:
        raise ParseError("Firren: hittade inga rätter")
    year, week, known = _week(text, dates, today)
    return [WeekMenu(year=year, week=week, week_known=known, days=days)]


def read(get: Callable, url: str, today: date) -> List[WeekMenu]:
    return parse(get(url).decode("utf-8", errors="replace"), today)
