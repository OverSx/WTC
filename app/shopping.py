"""Ingredient consolidation and real-offer costing, independent of transport."""
import hashlib
import json
import math
import re
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from .catalog import PRODUCTS
from .recipe_rules import batch_pairs

from .product_matching import identity, normalized, product_score, pack_size, product_pack, amount_for_pack
from .product_matching import is_ham, sold_by_weight


def is_fixed_egg(name):
    return bool(re.fullmatch(r"(?:куриные\s+)?яйц[ао](?:\s+куриные)?|eggs?", normalized(name)))


def clear_promotion(row):
    baseline = row.get("tergiOffer") or row
    row["referenceProductName"] = baseline.get("productName") or row.get("referenceProductName", "")
    row["referenceSourceUrl"] = baseline.get("sourceUrl") or row.get("referenceSourceUrl", "")
    if baseline.get("sourceUrl") and baseline.get("productName") and baseline.get("priceProvider") != "Yarmarka":
        row["referenceProductUrl"] = baseline["sourceUrl"]
    for key in ("tergiOffer", "priceProvider", "priceSourceUrl", "promotionUntil", "promotionTitle",
                "tergiSearchFailed", "yarmarkaCheck"):
        row.pop(key, None)


def apply_fixed_eggs(row):
    """User's stall price; Spar is the requested shopping-list assignment."""
    if not is_fixed_egg(row["name"]):
        return False
    requirements = row["requirements"]
    if not set(requirements) <= {"pcs", "g"}:
        row.update(priceKnown=False, status="Для яиц укажите количество в штуках.")
        return True
    grams_count = requirements.get("g", 0) / 15
    count = math.ceil(requirements.get("pcs", 0)) + math.floor(grams_count) + int(grams_count % 1 >= .55)
    count = max(1, count)
    price = float((Decimal(count) * Decimal("0.40")).quantize(Decimal("0.01")))
    for key in ("tergiOffer", "priceSourceUrl", "promotionUntil", "promotionTitle", "tergiSearchFailed"):
        row.pop(key, None)
    quote = dict(store="Spar", price=price, regular=price, packages=count,
                 packaging=f"{count} шт.", packAmount=1, packUnit="pcs", packSource="fixed",
                 productName="Яйца", sourceUrl="", priceProvider="Fixed", unitPrice=.4)
    row.update(quote, priceKnown=True, discount=0, status="", conversionNote="", offers=[quote])
    return True


def signature(menu, preferences):
    data = json.dumps([menu, preferences], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(data.encode()).hexdigest()


def ignored_ingredient(name):
    """Pantry staples omitted from shopping, without changing recipe ingredients."""
    text = normalized(identity(name)).replace("ё", "е")
    if re.search(r"\bмасл\w*\b", text) and re.search(r"оливков|подсолнеч|растительн", text):
        return True
    if re.search(r"\b(?:olive|sunflower|vegetable)\s+oil\b", text):
        return True
    if re.search(r"\bсода\b|\bbaking\s+soda\b|\bsodium\s+bicarbonate\b", text):
        return True
    if re.search(r"\bсоль\b|\bsalt\b|\bсахар\b|\bсахарный песок\b|\bsugar\b", text):
        return True
    if re.search(r"чеснок|garlic", text) and re.search(r"сушен|сух|гранул|порош|dried|dry|powder|granulat", text):
        return True
    if re.search(r"\bперец\b|\bpepper\b", text):
        # Fresh vegetable peppers remain ingredients to buy.
        if re.search(r"сладк|болгар|чили|халапень|паприк|bell|sweet|chili|chilli|jalape", text):
            return False
        return text in ("перец", "pepper") or bool(re.search(
            r"черн|белый|белого|душист|молот|горош|смесь|black|white|ground|peppercorn", text))
    return False


def remove_ignored_products(report):
    rows = report.get("rows", [])
    kept = [row for row in rows if not ignored_ingredient(row.get("name", ""))]
    if len(kept) == len(rows):
        return False
    report["rows"] = kept
    removed = {row["id"] for row in rows if row not in kept}
    report["checked"] = [key for key in report.get("checked", []) if key not in removed]
    report["total"] = round(sum(row.get("price", 0) for row in kept if row.get("priceKnown")), 2)
    report["savings"] = round(sum(row.get("regular", 0) - row.get("price", 0)
                                  for row in kept if row.get("priceKnown")), 2)
    return True


def merge_chicken_fillet_rows(report):
    """Consolidate the newly recognized breast-fillet aliases in saved lists."""
    rows = report.get("rows", [])
    matches = [row for row in rows if identity(row.get("name", "")) == "Куриное филе"]
    if not matches or (len(matches) == 1 and matches[0]["name"] == "Куриное филе"):
        return False
    merged = dict(matches[0])
    requirements = defaultdict(float)
    for row in matches:
        for unit, amount in row["requirements"].items():
            requirements[unit] += amount
    merged.update(name="Куриное филе", requirements=dict(requirements),
                  id="ingredient_" + hashlib.sha256(normalized("Куриное филе").encode()).hexdigest()[:20],
                  quantity=" + ".join(f"{amount:g} " + {"g": "г", "ml": "мл", "pcs": "шт."}.get(unit, unit)
                                      for unit, amount in requirements.items()),
                  sourceNames=list(dict.fromkeys(name for row in matches
                                   for name in row.get("sourceNames", [row["name"]]))))
    if len(matches) > 1:
        # Retain the already priced purchases if they are all from one store.
        known = all(row.get("priceKnown") for row in matches) and len({row.get("store") for row in matches}) == 1
        merged.update(priceKnown=known, price=round(sum(row.get("price", 0) for row in matches), 2) if known else 0,
                      regular=round(sum(row.get("regular", 0) for row in matches), 2) if known else 0,
                      packages=sum(row.get("packages", 0) for row in matches) if known else 0,
                      packaging=" + ".join(row.get("packaging", "") for row in matches if row.get("packaging")) if known else "",
                      offers=[], status="" if known else "Пересчитайте стоимость объединённого продукта.")
        if known:
            merged["discount"] = round(100 * (1 - merged["price"] / merged["regular"])) if merged["regular"] else 0
            merged["offers"] = [{k: v for k, v in merged.items() if k in (
                "store", "price", "regular", "packages", "packaging", "productName", "sourceUrl", "checkedAt", "packAmount", "packUnit", "conversionNote")}]
        else:
            merged.update(store="", productName="", sourceUrl="", discount=0)
    ids = {row["id"] for row in matches}
    checked = set(report.get("checked", []))
    report["checked"] = [key for key in checked if key not in ids]
    if ids <= checked:
        report["checked"].append(merged["id"])
    report["rows"] = sorted([row for row in rows if row["id"] not in ids] + [merged], key=lambda row: row["name"].casefold())
    report["total"] = round(sum(row.get("price", 0) for row in report["rows"] if row.get("priceKnown")), 2)
    report["savings"] = round(sum(row.get("regular", 0) - row.get("price", 0)
                                  for row in report["rows"] if row.get("priceKnown")), 2)
    return True


def collect_ingredients(menu, people):
    groups = {}
    pairs = batch_pairs(menu, allow_legacy=True)
    cooking_cells = set(pairs.values())
    for day, meals in enumerate(menu):
        for slot, dish in enumerate(meals):
            if not dish or (day, slot) in pairs:
                continue
            multiplier = people * (2 if (day, slot) in cooking_cells else 1)
            items = dish.get("ingredientItems") or [dict(name=PRODUCTS[k][0], amount=v,
                     unit="pcs" if PRODUCTS[k][2] == "шт." else "g")
                     for k, v in dish.get("ingredients", {}).items() if k in PRODUCTS]
            for item in items:
                if ignored_ingredient(item["name"]):
                    continue
                name = identity(item["name"])
                key = normalized(name)
                group = groups.setdefault(key, dict(name=name, requirements=defaultdict(float), sourceNames=[]))
                if item["name"] not in group["sourceNames"]:
                    group["sourceNames"].append(item["name"])
                group["requirements"][item["unit"]] += float(item["amount"]) * multiplier
    rows = []
    for key, group in groups.items():
        requirements = {u: math.ceil(v) for u, v in group["requirements"].items()}
        rows.append(dict(group, requirements=requirements, id="ingredient_" + hashlib.sha256(key.encode()).hexdigest()[:20],
                         quantity=" + ".join(f"{v} " + {"g": "г", "pcs": "шт.", "ml": "мл"}.get(u, u) for u, v in requirements.items()),
                         packaging="", packages=0, store="", price=0, regular=0, discount=0,
                         priceKnown=False, productName="", sourceUrl="", offers=[], status="Не найден подходящий товар"))
    return sorted(rows, key=lambda r: r["name"].casefold())


def apply_products(row, products, stores, preference=None):
    choices = {}
    rejected = []
    for product in products:
        pinned = preference and preference.get("url") == product.get("url")
        if not pinned and not product_score(row["name"], product["title"]):
            continue
        pack = product_pack(product, preference)
        if not pack or pack[0] <= 0:
            rejected.append("Неоднозначный размер упаковки")
            continue
        amount, conversion_note = amount_for_pack(row, pack[1])
        if amount is None:
            rejected.append("Единицы рецепта и упаковки не совпадают")
            continue
        loose = pack[1] == "g" and sold_by_weight(row["name"])
        purchase_size = 100 if loose else pack[0]
        count = math.ceil(amount / purchase_size)
        if count > 100 and amount <= 10_000:
            rejected.append("Подозрительно много упаковок — проверьте единицы")
            continue
        offers = product.get("offers", [])
        ham = is_ham(row["name"])
        if ham:
            available = [o for o in offers if o.get("available", True) and o.get("price", 0) > 0]
            nikora = [o for o in available if normalized(o["store"]) == "nikora"]
            # The user buys ham at Nikora, using the selected page as a price reference.
            offers = nikora or ([min(available, key=lambda o: o["price"])] if available else [])
        for offer in offers:
            store = (next((s for s in stores if normalized(s) == "nikora"), None) if ham else
                     next((s for s in stores if normalized(s) == normalized(offer["store"]) or
                           (s == "Ori Nabiji" and offer["store"] == "2 Nabiji")), None))
            if not store or not offer.get("available", True) or offer["price"] <= 0:
                continue
            factor = Decimal(str(count * purchase_size)) / Decimal(str(pack[0]))
            price = float((Decimal(str(offer["price"])) * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            regular = float((Decimal(str(max(offer["price"], offer.get("regular", 0)))) * factor)
                            .quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            choice = dict(store=store, price=price, regular=regular,
                          packages=count, packaging=f"{count * purchase_size:g} г" if loose else
                          f"{count} × {pack[0]:g} " + {"g":"г", "ml":"мл", "pcs":"шт."}[pack[1]],
                          productName=product["title"], sourceUrl=product["url"], checkedAt=product.get("checkedAt", ""),
                          packAmount=purchase_size, packUnit=pack[1], conversionNote=conversion_note)
            manual_pack = bool(pinned and preference.get("amount", 0) > 0)
            choice.update(packSource="manual" if manual_pack else "catalog",
                          manualPackAmount=pack[0] if manual_pack else 0,
                          manualPackUnit=pack[1] if manual_pack else "")
            if loose:
                choice.update(purchaseStepGrams=100, purchaseGrams=count * 100,
                              sourcePackAmount=pack[0], sourcePackPrice=offer["price"],
                              pricePerKg=offer["price"] * 1000 / pack[0])
            if ham:
                choice.update(sourceStore=offer["store"], assignedStore="Nikora")
            if store not in choices or price < choices[store]["price"]:
                choices[store] = choice
    if choices:
        best = min(choices.values(), key=lambda v: v["price"])
        # A fresh catalog price replaces the baseline of a previous promo pass.
        for key in ("tergiOffer", "yarmarkaCheck", "priceProvider", "priceSourceUrl", "promotionUntil", "promotionTitle"):
            row.pop(key, None)
        row.update(best, priceKnown=True, status="", discount=round(100 * (1 - best["price"] / best["regular"])) if best["regular"] else 0)
        row.pop("rejectedOffer", None)
    elif products:
        row["status"] = "; ".join(dict.fromkeys(rejected)) or "Нет предложения в выбранных магазинах"
    else:
        row["status"] = "Не найдено совпадение в словаре. Можно указать конкретный товар."
    row["matchDiagnostics"] = list(dict.fromkeys(rejected))
    row["offers"] = list(choices.values())
    return row


def has_recorded_pack(row):
    """A calculated or explicitly corrected package size overrides catalog prose."""
    try:
        amount = float(row.get("packAmount", 0))
    except (ValueError, TypeError):
        return False
    return math.isfinite(amount) and amount >= 1 and row.get("packUnit") in ("g", "ml", "pcs")


def sanitize_report(report, preferences=None):
    """Remove pantry staples and ambiguous old gram packs, retaining other marks."""
    staples_removed = remove_ignored_products(report)
    aliases_merged = merge_chicken_fillet_rows(report)
    changed = False
    for row in report.get("rows", []):
        if not row.get("priceKnown"):
            continue
        preference = (preferences or {}).get(normalized(row.get("name", "")), {})
        if (preference.get("url") == row.get("sourceUrl") and preference.get("amount", 0) > 0
                and preference.get("unit") in ("g", "ml", "pcs")):
            continue
        # Do not repeatedly invalidate corrected prices just because the site's
        # title still contains a misleading fractional gram measurement.
        if has_recorded_pack(row):
            continue
        title = row.get("productName", "")
        packaging = row.get("packaging", "")
        suspicious = re.search(r"(?:×|x)\s*0[.,]\d+\s*(?:г|мл)(?!\w)", packaging)
        suspicious = suspicious or re.search(r"(?<![\d.,])0[.,]\d+\s*(?:გრ|гр|გ|г|g)(?!\w)", title)
        if not suspicious:
            continue
        row["rejectedOffer"] = dict(productName=title, packaging=packaging, price=row.get("price", 0))
        row.update(price=0, regular=0, discount=0, priceKnown=False, offers=[],
                   store="", packages=0, packaging="", status="Старая цена исключена: неоднозначный вес упаковки. Укажите товар или пересчитайте.", productName="")
        changed = True
    if changed:
        report["total"] = round(sum(row.get("price", 0) for row in report["rows"] if row.get("priceKnown")), 2)
        report["savings"] = round(sum(row.get("regular", 0) - row.get("price", 0) for row in report["rows"] if row.get("priceKnown")), 2)
        report["error"] = "Цена с неоднозначным весом исключена. Остальные товары и отметки купленного сохранены; нужен повторный расчёт."
    return changed or staples_removed or aliases_merged
