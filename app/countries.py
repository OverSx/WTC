"""Country/store configuration. No network or Qt dependency."""
import re

from .catalog import STORES

GEORGIA = "Грузия"
DISCOUNTS_URL = "https://ekalata.gov.ge/en"


def clean_name(value):
    if not isinstance(value, str):
        raise ValueError("Название должно быть текстом.")
    return " ".join(value.split())


def make_country(name, stores):
    name = clean_name(name)
    if not name:
        raise ValueError("Введите название страны.")
    if not isinstance(stores, list):
        raise ValueError("Укажите названия магазинов.")
    result, seen = [], set()
    for store in stores:
        store = clean_name(store)
        if store and store.casefold() not in seen:
            seen.add(store.casefold())
            result.append(store)
    if not result:
        raise ValueError("Добавьте хотя бы один магазин.")
    return dict(name=name, stores=result)


def parse_country(name, stores_text, existing):
    country = make_country(name, re.split(r"[\n,;]+", stores_text))
    if any(c["name"].casefold() == country["name"].casefold() for c in existing):
        raise ValueError("Такая страна уже добавлена.")
    return country


def load_countries(saved):
    countries = [make_country(GEORGIA, STORES)]
    if not isinstance(saved, list):
        return countries
    for item in saved:
        try:
            country = make_country(item["name"], item["stores"])
            if not any(c["name"].casefold() == country["name"].casefold() for c in countries):
                countries.append(country)
        except (ValueError, TypeError, KeyError):
            continue
    return countries


def validate_preferences(data, countries):
    # Legacy filters are deliberately discarded, including previously saved ones.
    country = data.get("country", GEORGIA)
    if country not in [c["name"] for c in countries]:
        country = GEORGIA
    return dict(people=max(1, min(8, int(data.get("people", 2)))),
                budget=max(50, min(3000, int(data.get("budget", 300)))), country=country)
