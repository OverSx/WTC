"""Explicit ingredient vocabulary and conservative retail package interpretation."""
import json
import math
import re
from pathlib import Path

PROFILES = json.loads(Path(__file__).with_name("product_dictionary.json").read_text(encoding="utf-8"))
NON_FOOD = ("პირსახოც", "საპონ", "შამპუნ", "კბილის", "სველი", "toothpaste", "shampoo",
            "шампун", "салфетк", "дезодоран", "космет", "мыло", "чехол", "зубн", "кондиционер", "кондин", "краска", "лак для")


def normalized(value):
    return re.sub(r"\s+", " ", str(value).casefold().replace("ё", "е").strip())


def profile_for(name):
    text = normalized(name)
    matches = [(len(alias), p) for p in PROFILES for alias in p["aliases"] + [p["name"]]
               if re.search(r"(?<!\w)" + re.escape(normalized(alias)) + r"(?!\w)", text)]
    return max(matches, key=lambda pair: pair[0])[1] if matches else None


def identity(name):
    text = normalized(name)
    for profile in PROFILES:
        if text in map(normalized, profile["aliases"] + [profile["name"]]):
            return profile["name"]
    return str(name).strip()  # Preserve brand, fat percentage and preparation qualifiers.


def is_ham(name):
    text = normalized(name)
    return bool(re.search(r"\bветчин\w*|\bham\b", text)) and not re.search(r"\bсыр\b|cheese", text)


def sold_by_weight(name):
    """User-approved loose goods, bought in 100 g increments instead of packs."""
    text = normalized(name)
    if re.search(r"консерв|маринов|соус|паста|пюре|сок|варень|джем|масло|напиток|суп|готов|салат", text):
        return False
    roots = (
        r"сыр(?:а|ы|ов|ом|у|е)?\b|моцарелл|пармезан|сулугун|брынз|фет[ауы]\b|чеддер|гауд[аы]|рикотт|cheese\b|"
        r"ветчин|колбас|сосиск|сардель|сервелат|салями|бекон|ham\b|sausage|salami|bacon|"
        r"помидор|томат|огур|перец\b|лук(?:а|ом|у|е)?\b|морков|картоф|свекл|капуст|баклажан|кабач|цукини|тыкв|"
        r"броккол|шпинат|сельдер|редис|реп[аыу]\b|чеснок|шампиньон|гриб|tomato|cucumber|bell pepper|onion|carrot|potato|"
        r"яблок|груш|банан|апельсин|мандарин|лимон|лайм|грейпфрут|помело|виноград|киви|авокадо|персик|нектарин|"
        r"абрикос|слив[аыуе]\b|манго|ананас|гранат|хурм|дын[яию]|арбуз|ягод|клубник|малин|черник|голубик|вишн|черешн|"
        r"apple|pear|banana|orange|lemon|lime|grape|avocado|peach|plum|mango|berry|berries|"
        r"овощ|фрукт|орех|арахис|миндал|фундук|фисташ|кешью|пекан|макадам|кедров|walnut|peanut|almond|hazelnut|pistachio|cashew|"
        r"изюм|кураг|чернослив|финик|инжир|цукат|сухофрукт|raisin|dried fruit|dates\b"
    )
    return bool(re.search(r"\b(?:" + roots + ")", text))


def search_queries(name):
    profile = profile_for(name)
    queries = [name] + (profile.get("queries", []) if profile else [])
    result, seen = [], set()
    for query in queries:
        if query and normalized(query) not in seen:
            result.append(query)
            seen.add(normalized(query))
    return result[:3]


def product_type_matches(ingredient, title, category=""):
    """An ingredient inside a prepared food is not that ingredient for shopping."""
    requested, text = normalized(ingredient), normalized(title + " " + category)
    profile = profile_for(ingredient)
    kind = profile["name"] if profile else requested
    processed = r"консерв|маринов|солен|сушен|вялен|пюре|паст[аы]|кетчуп|соус|сок\b|салат|готов|томат.*очищенн|canned|pickled|sauce|juice|dried|დაკონსერვ|მარინად"
    fresh_vegetable = kind in ("Помидоры", "Огурцы", "Морковь", "Картофель", "Сладкий перец",
                              "Репчатый лук", "Красный лук", "Зелёный лук", "Шпинат", "Салат Айсберг")
    if fresh_vegetable and not re.search(processed, requested) and re.search(processed, text):
        return False
    if kind in ("Сыр", "Лабне", "Моцарелла", "Пармезан"):
        prepared = r"сосиск|сардель|колбас|ветчин|котлет|пельмен|пицц|круассан|чипс|крекер|печень|соус|суп\b|салат|начинк|sausage|salami|pizza|snack|სოსის|ძეხვ"
        if not re.search(prepared, requested) and re.search(prepared, text):
            return False
    if re.search(r"чернослив|кураг|изюм|финик|инжир|prunes?|raisins?", requested):
        sweets = r"конфет|шоколад|сладост|кондитер|батончик|десерт|пирог|кекс|печень|йогурт|мюсли|глазур|начинк|chocolate|candy|candies|sweets|cake|შოკოლად|კანფეტ"
        if not re.search(sweets, requested) and re.search(sweets, text):
            return False
    return True


def product_score(ingredient, title):
    text, requested = normalized(title), normalized(ingredient)
    if not product_type_matches(ingredient, title):
        return 0
    if any(word in text for word in NON_FOOD):
        return 0
    profile = profile_for(ingredient)
    if not profile:
        words = re.findall(r"[а-яa-z]{3,}", requested)
        return 10 if words and all(word in text for word in words) else 0
    if any(word in text for word in profile.get("exclude", [])):
        return 0
    roots = profile["matchAny"] + [normalized(alias) for alias in profile["aliases"]]
    if not any(root in text for root in roots):
        return 0
    name = profile["name"]
    required = {"Лосось слабосолёный": ("მარილ", "слабосол"), "Куриное филе": ("ფილე", "филе", "грудк"),
                "Зелёный лук": ("მწვან", "зелен"), "Красный лук": ("წითელ", "красн")}
    if name in required and not any(root in text for root in required[name]):
        return 0
    fat = re.search(r"(\d+(?:[.,]\d+)?)\s*%", requested)
    if fat:
        available = re.findall(r"(\d+(?:[.,]\d+)?)\s*%", text)
        if not any(float(value.replace(",", ".")) == float(fat[1].replace(",", ".")) for value in available):
            return 0
    if ("безлактоз" in requested or "лактозы" in requested) and not any(x in text for x in ("ულაქტოზ", "ლაქტოზის გარეშე", "lactose free", "безлактоз")):
        return 0
    # Generic milk excludes plant milk, desserts and dairy drinks.
    if name == "Молоко" and any(x in text for x in ("ბატონჩიკ", "ვაფლ", "იოგურტ", "შვრ", "ნუშ", "სოიო", "დესერტ", "კაკაო",
                                                  "сгущ", "сухое", "сухого", "порош", "кокос", "миндал", "овсян", "соев", "батончик", "вафл", "йогурт", "десерт", "какао")):
        return 0
    if name == "Морковь" and any(x in text for x in ("პაშტეტ", "რულეტ", "მაიონეზ", "კექს", "კიტრი", "паштет", "рулет", "майонез", "кекс", "огур", "сок", "корейск", "маринов")):
        return 0
    score = 20 + sum(3 for root in profile.get("prefer", []) if root in text)
    if name == "Белый хлеб" and not any(x in text for x in ("თეთრ", "ტოსტ", "бел", "тост")):
        score -= 5
    return score


UNIT_PATTERN = r"კგ|кг|kg|მლ|мл|ml|გრ|гр|grams?|gr|გ|г|g|ლ|л|liters?|l|ცალი|ც|шт\.?|штук[аи]?|pcs?"


def pack_size(text):
    text = normalized(text)
    matches = list(re.finditer(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(" + UNIT_PATTERN + r")(?!\w)", text))
    if not matches:
        return None
    # Weight/volume in a title is more useful than a generic 'one piece' badge.
    values = []
    for match in matches:
        amount = float(match[1].replace(",", "."))
        unit = match[2].rstrip(".")
        if unit in ("კგ", "кг", "kg"):
            amount, unit = amount * 1000, "g"
        elif unit in ("გრ", "гр", "gram", "grams", "gr", "გ", "г", "g"):
            unit = "g"
        elif unit in ("ლ", "л", "liter", "liters", "l"):
            amount, unit = amount * 1000, "ml"
        elif unit in ("მლ", "мл", "ml"):
            unit = "ml"
        else:
            unit = "pcs"
        if not math.isfinite(amount) or amount <= 0:
            continue
        # Catalog titles like '0,300 გრ.' are ambiguous, NOT 0.3 g packs.
        if unit in ("g", "ml") and amount < 1:
            return None
        values.append((amount, unit))
    physical = [value for value in values if value[1] != "pcs"]
    return (physical or values)[-1] if values else None


def product_pack(product, preference=None):
    if preference and preference.get("url") == product.get("url") and preference.get("amount", 0) > 0:
        return float(preference["amount"]), preference["unit"]
    title = product.get("title", "")
    metadata = pack_size(product.get("packText", ""))
    # A multiplier in the wholesale title does not establish whether the
    # displayed retail price is per carton or per item. Use explicit metadata.
    if re.search(r"\d+\s*[*×]\s*\d", title):
        return metadata if metadata and metadata[1] != "pcs" else None
    title_pack = pack_size(title)
    if title_pack and title_pack[1] != "pcs":
        if metadata and metadata[1] == title_pack[1] and metadata[0] != title_pack[0]:
            return None
        return title_pack
    if title_pack and title_pack[1] == "pcs":
        if metadata and metadata[1] == "pcs" and metadata[0] != 1 and metadata[0] != title_pack[0]:
            return None
        return title_pack
    # Russian auto-translation calls a two-fruit avocado pack '2 pieces'.
    # Explicit fruit count takes precedence over a generic 'one retail item'.
    if re.search(r"авокадо|ავოკადო", title, re.I):
        count = re.search(r"(?<!\d)(\d+)\s+(?:(?:кусоч\w*|красн\w*|зел[её]н\w*|спел\w*)\s+){0,2}авокадо", title, re.I)
        if count and int(count[1]) > 0:
            return float(count[1]), "pcs"
    # A suspicious fractional weight in a title cannot be rescued by '1 pcs'.
    if re.search(r"0[.,]\d+\s*(?:გრ|гр|გ|г|g)(?!\w)", title):
        return metadata if metadata and metadata[1] != "pcs" else None
    return metadata or title_pack


def piece_weight(name):
    """User-requested approximate grams per ordinary, fresh, whole item."""
    text = normalized(name).replace("ё", "е")
    if re.search(r"сушен|вялен|порош|маринов|солен|консерв|паста|пюре|сок|черри|мини|без кост|филе", text):
        return None
    if re.search(r"куриц|курин|цыпл|chicken", text):
        if re.search(r"окороч|whole leg|leg quarter", text):
            return None
        if re.search(r"голен|ножк|drumstick", text):
            return 120
        if re.search(r"бедр|бедер|thigh", text):
            return 180
        return None
    if re.search(r"\bпомидор\w*|\bтомат\w*|\btomato(?:es)?\b", text):
        return 150
    if re.search(r"\bогур\w*|\bcucumbers?\b", text):
        return 150
    if re.search(r"\bперец\b|\bpepper\b", text) and re.search(r"болгар|сладк|bell|sweet", text):
        return 150
    if re.search(r"\bяблок\w*|\bapples?\b", text):
        return 180
    if re.search(r"\bлимон\w*|\blemons?\b", text):
        return 100
    return None


def amount_for_pack(row, unit):
    requirements = row["requirements"]
    if set(requirements) == {unit}:
        return requirements[unit], ""
    weight = piece_weight(row["name"])
    if weight and set(requirements) <= {"g", "pcs"}:
        if unit == "g":
            amount = requirements.get("g", 0) + requirements.get("pcs", 0) * weight
            return amount, f"Примерный вес: 1 шт. ≈ {weight} г"
        if unit == "pcs":
            amount = requirements.get("pcs", 0) + requirements.get("g", 0) / weight
            return amount, f"Примерный вес: 1 шт. ≈ {weight} г"
    profile = profile_for(row["name"])
    # A conservative shopping-volume approximation for ordinary liquid milk.
    # It is explicit in the row, and never used for powders or condensed milk.
    if profile and profile["name"] == "Молоко" and unit == "ml" and set(requirements) == {"g"}:
        return requirements["g"], "Объём молока приблизительно: 1 г ≈ 1 мл"
    return None, ""
