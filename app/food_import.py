"""Read Food.ru recipe metadata without executing page scripts.

The parser returns an editable draft, never writes the recipe collection.
Food.ru nutrition is normally per 100 g, not per serving.
"""
import html
import json
import math
import re
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit


def recipe_url(value):
    value = value.strip()
    if not value.startswith(("https://", "http://")):
        value = "https://" + value
    try:
        parts = urlsplit(value)
        if (parts.scheme != "https" or parts.hostname not in ("food.ru", "www.food.ru")
                or parts.username or parts.password or parts.port not in (None, 443)
                or not re.fullmatch(r"/recipes/\d+[\w-]*/?", parts.path)):
            raise ValueError
    except ValueError:
        raise ValueError("Вставьте HTTPS-ссылку на рецепт Food.ru вида food.ru/recipes/123-название.") from None
    return urlunsplit(("https", parts.hostname, parts.path, "", ""))


class PageData(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.attrs = None
        self.buffer = []
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.attrs = dict(attrs)
            self.buffer = []

    def handle_data(self, value):
        if self.attrs is not None:
            self.buffer.append(value)
        else:
            self.text.append(value)

    def handle_endtag(self, tag):
        if tag == "script" and self.attrs is not None:
            if self.attrs.get("type") in ("application/json", "application/ld+json"):
                try:
                    self.scripts.append(json.loads("".join(self.buffer)))
                except ValueError:
                    pass
            self.attrs = None


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def text(value):
    if isinstance(value, str):
        return html.unescape(re.sub(r"<[^>]+>", " ", value)).strip()
    if isinstance(value, list):
        return "\n".join(filter(None, (text(item) for item in value)))
    if isinstance(value, dict):
        if value.get("type") == "text":
            return str(value.get("content", ""))
        if "children" in value:
            children = value["children"]
            separator = "\n" if value.get("type") == "document" else ""
            return separator.join(text(child) for child in children).strip()
        return text(value.get("text", value.get("description", "")))
    return ""


def number(value):
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) else None
    found = re.search(r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?", str(value or ""))
    if not found:
        return None
    parts = found.group().replace(",", ".").split("/")
    result = float(parts[0]) / float(parts[1]) if len(parts) == 2 and float(parts[1]) else float(parts[0])
    return result if math.isfinite(result) else None


def duration(value):
    if isinstance(value, (int, float)):
        return math.ceil(value)
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", str(value or ""))
    if not match:
        return 0
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 1440 + hours * 60 + minutes + math.ceil(seconds / 60)


def whole_quantity(value):
    """Nearest whole unit, with .5 rounded up; never drop a positive ingredient."""
    return max(1, math.floor(value + .5))


def is_whole_egg(name):
    value = name.casefold().replace("ё", "е")
    return bool(re.search(r"\bяйц\w*|\beggs?\b", value)) and not re.search(
        r"белок|белки|желток|желтки|порош|меланж|white|yolk|powder", value)


def egg_pieces(grams, servings=1):
    """User rule: 15 g per egg, fractional part >= .55 rounds upward."""
    value = Decimal(str(grams)) / Decimal(str(servings)) / Decimal(15)
    whole = int(value)
    return whole + int(value - whole >= Decimal("0.55"))


def instructions(value):
    if isinstance(value, str):
        return [text(value)] if text(value) else []
    if isinstance(value, dict):
        if "itemListElement" in value:
            return instructions(value["itemListElement"])
        return instructions(value.get("text", ""))
    if isinstance(value, list):
        return [step for item in value for step in instructions(item)]
    return []


def schema_ingredient(line):
    line = text(line).replace("\xa0", " ")
    measurement = re.search(r"\d+(?:[.,]\d+)?\s*(?:г\b|кг\b|шт\.?|ст\.?\s*л|ч\.?\s*л|мл\b|л\b|веточ|пуч|стак)", line, re.I)
    if not measurement:
        return dict(name=line, amount=None, weight=None, unit="g")
    name = line[:measurement.start()].strip()
    pieces = re.search(r"(\d+(?:[.,]\d+)?)\s*шт", line[measurement.start():], re.I)
    grams = list(re.finditer(r"(\d+(?:[.,]\d+)?)\s*(кг|г)\b", line[measurement.start():], re.I))
    if grams:
        match = grams[-1]
        weight = number(match[1]) * (1000 if match[2].lower() == "кг" else 1)
        if pieces and is_whole_egg(name):
            return dict(name=name, amount=number(pieces[1]), weight=weight, unit="pcs")
        return dict(name=name, amount=weight, weight=weight, unit="g")
    return dict(name=name, amount=number(pieces[1]) if pieces else None, weight=None, unit="pcs" if pieces else "g")


def parse_food_page(document, url):
    page = PageData()
    page.feed(document)
    nodes = [node for script in page.scripts for node in walk(script)]
    schema = next((node for node in nodes if node.get("@type") == "Recipe" or "Recipe" in (node.get("@type") or []) and node.get("name")), {})
    match_id = re.search(r"/recipes/(\d+)", url)
    source_id = int(match_id[1]) if match_id else None
    native = next((node for node in nodes if "main_ingredients_block" in node and node.get("id") == source_id), {})
    if not native and not schema:
        raise ValueError("Не удалось найти рецепт на странице. Возможно, сайт изменил разметку или ограничил доступ.")
    title = text(native.get("title") or schema.get("name"))
    servings = number(native.get("measure_count") or schema.get("recipeYield"))
    servings_known = bool(servings and servings > 0)
    warnings = []
    if not servings or servings <= 0:
        servings = 1
        warnings.append("Количество порций не найдено: проверьте количества ингредиентов.")
    products = []
    if native:
        blocks = [native.get("main_ingredients_block") or {}] + (native.get("optional_ingredients_blocks") or [])
        for block in blocks:
            for item in block.get("products", []):
                weight = number(item.get("weight"))
                measure = str(item.get("custom_measure") or "").lower()
                amount = number(item.get("custom_measure_count"))
                if is_whole_egg(text(item.get("title"))) and measure.startswith("шт") and amount and amount > 0:
                    unit = "pcs"
                elif weight and weight > 0:
                    amount, unit = weight, "g"
                elif measure.startswith("шт") and amount and amount > 0:
                    unit = "pcs"
                else:
                    amount, unit = None, "g"
                products.append(dict(name=text(item.get("title")), weight=weight if weight and weight > 0 else None, amount=amount, unit=unit))
    if not products:
        products = [schema_ingredient(line) for line in schema.get("recipeIngredient", [])]
    ingredients = []
    missing = []
    eggs_converted = False
    for item in products:
        if not item["name"]:
            continue
        amount = item["amount"]
        if amount and amount > 0 and item["unit"] == "g" and is_whole_egg(item["name"]):
            pieces = egg_pieces(amount, servings)
            eggs_converted = True
            if pieces:
                ingredients.append(dict(ingredientName=item["name"], grams=str(pieces), unit="pcs"))
            else:
                warnings.append(f"{item['name']}: количество на порцию округлено до 0 шт., ингредиент пропущен.")
            continue
        if amount is None or amount <= 0:
            missing.append(item["name"])
        ingredients.append(dict(ingredientName=item["name"], grams=str(whole_quantity(amount / servings)) if amount and amount > 0 else "", unit=item["unit"]))
    if eggs_converted:
        warnings.append("Яйца переведены из граммов в штуки: 1 яйцо = 15 г; дробная часть от 0,55 округляется вверх, ниже — вниз.")
    if any(item["amount"] and item["amount"] > 0 and item["amount"] / servings % 1
           and not (item["unit"] == "g" and is_whole_egg(item["name"])) for item in products):
        warnings.append("Количества округлены до целых граммов или штук; положительные значения меньше 1 округлены до 1. Проверьте специи и небольшие количества.")
    if missing:
        warnings.append("Уточните количество: " + ", ".join(missing) + ". На сайте оно не задано в граммах или штуках.")
    minutes = duration(native.get("total_cooking_time") or schema.get("totalTime") or schema.get("cookTime"))
    if native:
        steps = []
        for block in ("preparation", "cooking", "impression"):
            entries = native.get(block) or []
            if isinstance(entries, dict):
                entries = [entries]
            for entry in entries:
                body = text(entry.get("description"))
                advice = text(entry.get("advice"))
                if body:
                    steps.append(body + ("\n" + advice if advice else ""))
    else:
        steps = instructions(schema.get("recipeInstructions"))
    calories_100 = number(native.get("calories") if native else (schema.get("nutrition") or {}).get("calories"))
    total_weight = sum(item["weight"] or 0 for item in products)
    per_100 = bool(native) or bool(re.search(r"на\s*100\s*г", " ".join(page.text), re.I))
    kcal = 0
    if calories_100 is not None:
        if per_100 and total_weight > 0:
            kcal = int(calories_100 * total_weight / servings / 100 + .5)
            warnings.append("Калорийность на порцию оценена из значения на 100 г и веса ингредиентов; проверьте её после редактирования.")
        elif not per_100:
            serving_size = text((schema.get("nutrition") or {}).get("servingSize"))
            if re.search(r"порц|serving", serving_size, re.I):
                kcal = int(calories_100 + .5)
    if not 1 <= minutes <= 1440:
        minutes = 0
        warnings.append("Укажите время приготовления вручную.")
    if not 1 <= kcal <= 10000:
        kcal = 0
        warnings.append("Не удалось определить калорийность на порцию — укажите её вручную.")
    if not title or not ingredients or not steps:
        raise ValueError("Не удалось извлечь название, ингредиенты и приготовление. Исходная форма не изменена.")
    categories = str(schema.get("recipeCategory") or "") + " " + " ".join(text(t.get("title")) for t in native.get("tags", []) if isinstance(t, dict))
    meal = 0 if "завтрак" in categories.lower() else 3 if "бранч" in categories.lower() else 2 if "ужин" in categories.lower() else 1
    aggregate = schema.get("aggregateRating") or {}
    rating = number(aggregate.get("ratingValue")) or 0
    rating_count = number(aggregate.get("ratingCount") or aggregate.get("reviewCount")) or 0
    best_rating = number(aggregate.get("bestRating")) or 5
    if best_rating != 5 or not 0 < rating <= 5 or rating_count < 1:
        rating, rating_count = 0, 0
    return dict(title=title, minutes=minutes, kcal=kcal, meal=meal, ingredients=ingredients,
                steps=steps, sourceUrl=url, sourceServings=servings,
                sourceServingsKnown=servings_known, sourceRating=rating, sourceRatingCount=int(rating_count),
                sourceAllergens=text(native.get("allergens", "")),
                notice="Импортировано с Food.ru. Количества пересчитаны на 1 порцию. " + " ".join(warnings))
