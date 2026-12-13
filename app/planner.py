"""Pure domain logic, independent from Qt. Replace demo offers with a provider later."""
import math
import random
import hashlib
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from .catalog import PRODUCTS, RECIPES, STORES
from .recipe_rules import batch_pairs, eligible_for_slot

MEAL_NAMES = ["Завтрак", "Бранч", "Обед", "Ужин"]


def default_schedule():
    return [[True, False, True, True] for _ in range(7)]


def validate_schedule(schedule):
    if (not isinstance(schedule, list) or len(schedule) != 7
            or any(not isinstance(day, list) or len(day) != 4
                   or any(type(value) is not bool for value in day) for day in schedule)):
        raise ValueError("Расписание должно содержать 7 дней по 4 приёма пищи.")
    return [day[:] for day in schedule]


def candidates(meal, preferences, recipes=None, ratings=None):
    ratings = ratings or {}
    return [r for r in (RECIPES if recipes is None else recipes)
            if eligible_for_slot(r, meal) and ratings.get(r["id"]) != -1]


def assign_recipes(preferences, schedule, recipes, ratings=None, rng=None):
    """Match distinct recipes to slots, including overlapping brunch pools."""
    rng = rng or random.Random()
    ratings = ratings or {}
    pools = [candidates(m, preferences, recipes, ratings) for m in range(4)]
    for pool in pools:
        rng.shuffle(pool)
        pool.sort(key=lambda r: ratings.get(r["id"], 0), reverse=True)
    slots = [(day, meal) for day, flags in enumerate(schedule) for meal, active in enumerate(flags) if active]
    slots.sort(key=lambda slot: len(pools[slot[1]]))
    owners, assigned = {}, {}

    def match(slot, seen):
        for dish in pools[slot[1]]:
            key = dish["id"]
            if key in seen:
                continue
            seen.add(key)
            previous = owners.get(key)
            if previous is None or match(previous, seen):
                owners[key] = slot
                assigned[slot] = dish
                return True
        return False

    missing = Counter()
    for slot in slots:
        if not match(slot, set()):
            missing[slot[1]] += 1
    return assigned, missing


def recipe_shortage(preferences, schedule, recipes, ratings=None):
    return assign_recipes(preferences, schedule, recipes, ratings)[1]


def generate(preferences, rng=None, schedule=None, recipes=None, ratings=None):
    schedule = validate_schedule(default_schedule() if schedule is None else schedule)
    assigned, missing = assign_recipes(preferences, schedule, RECIPES if recipes is None else recipes, ratings, rng)
    if missing:
        raise ValueError("Не хватает разных рецептов для выбранных приёмов пищи.")
    return [[assigned.get((day, meal)) for meal in range(4)] for day in range(7)]


def money(value):
    return float(Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def offer(product, store):
    """Deterministic sample prices; package size is identical across sample stores."""
    i = list(PRODUCTS).index(product)
    s = STORES.index(store) if store in STORES else int.from_bytes(hashlib.sha256(store.encode("utf-8")).digest()[:2])
    regular = money(PRODUCTS[product][3] * (1 + ((i + s * 3) % 7 - 3) * .045))
    discount = 15 if (i + s) % 4 == 0 else 0
    return money(regular * (1 - discount / 100)), regular, discount


def basket(menu, people, stores):
    if not stores:
        raise ValueError("Выберите хотя бы один магазин.")
    quantities = Counter()
    unknown = Counter()
    unknown_names = {}
    continuations = batch_pairs(menu, allow_legacy=True)
    product_names = {(info[0].casefold(), "pcs" if info[2] == "шт." else "g"): key
                     for key, info in PRODUCTS.items() if info[2] in ("г", "шт.")}
    for day_index, day in enumerate(menu):
        for meal_index, dish in enumerate(day):
            if dish is None or (day_index, meal_index) in continuations:
                continue
            batch_days = 2 if dish.get("menuDays", 1) == 2 else 1
            # Ingredients are always for ONE person and ONE meal. A two-day
            # batch needs people * 2 portions; its continuation must not be
            # charged for another two-day batch on the following date.
            multiplier = people * batch_days
            if dish.get("ingredientItems"):
                for item in dish["ingredientItems"]:
                    name = item["name"].strip()
                    key = (name.casefold(), item["unit"])
                    if key in product_names:
                        quantities[product_names[key]] += item["amount"] * multiplier
                    else:
                        unknown_key = (name.casefold(), item["unit"])
                        unknown_names.setdefault(unknown_key, name)
                        unknown[unknown_key] += item["amount"] * multiplier
            else:
                for product, amount in dish["ingredients"].items():
                    quantities[product] += amount * multiplier
    rows = []
    for product, amount in quantities.items():
        name, size, unit, _ = PRODUCTS[product]
        count = math.ceil(amount / size)
        prices = [(offer(product, store), store) for store in stores]
        (price, regular, discount), store = min(prices, key=lambda x: x[0][0])
        rows.append(dict(id=product, name=name, quantity=f"{amount} {unit}",
                         packaging=f"{count} × {size} {unit}", store=store,
                         packages=count, price=money(price * count),
                         regular=money(regular * count), discount=discount, priceKnown=True))
    for unknown_key, amount in unknown.items():
        name, unit = unknown_names[unknown_key], unknown_key[1]
        key = "ingredient_" + hashlib.sha256((name.casefold() + "|" + unit).encode()).hexdigest()[:20]
        rows.append(dict(id=key, name=name, quantity=f"{amount} {'шт.' if unit == 'pcs' else 'г'}",
                         packaging="", store="", packages=0, price=0, regular=0, discount=0, priceKnown=False))
    totals = {s: money(sum(math.ceil(amount / PRODUCTS[p][1]) * offer(p, s)[0]
                           for p, amount in quantities.items())) for s in stores}
    total = money(sum(r["price"] for r in rows))
    # Savings relative to buying the same packages in the cheapest single store.
    savings = money(min(totals.values(), default=0) - total)
    return sorted(rows, key=lambda r: (r["store"], r["name"])), total, savings, totals
