"""Food.ru search metadata and conservative recipe selection, without an LLM."""
import re
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from .food_import import PageData, number, recipe_url, text, walk


MIN_RATING = 4.5
DEFAULT_QUERIES = ("завтрак", "курица", "овощи", "мясо")


def source_key(url):
    """Deduplicate by Food.ru recipe ID, independent of slug or URL parameters."""
    try:
        return re.search(r"/recipes/(\d+)", recipe_url(url))[1]
    except (ValueError, TypeError, AttributeError):
        return ""


def search_url(query, page=1, meal=None):
    params = dict(material="recipe", query=query.strip())
    if meal is not None:
        params["type_meal_ids"] = {0: 195, 3: 195, 1: 196, 2: 198}[meal]
    if page > 1:
        params["page"] = page
    return "https://food.ru/search?" + urlencode(params)


def validate_search_url(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in ("food.ru", "www.food.ru")
            or parts.username or parts.password or parts.port not in (None, 443)
            or parts.path.rstrip("/") != "/search"):
        raise ValueError("Поиск доступен только на Food.ru.")
    query = parse_qs(parts.query)
    page = int(query.get("page", ["1"])[0])
    if not 1 <= page <= 3:
        raise ValueError("Некорректный номер страницы поиска.")
    # Preserve the site's canonical query on redirects (it may remove page=1).
    return urlunsplit(("https", parts.hostname, parts.path, parts.query, ""))


def rating_values(rating, count):
    value, votes = number(rating), number(count)
    if value is None or votes is None or not 0 < value <= 5 or votes < 1:
        return 0.0, 0
    return value, int(votes)


def parse_search_page(document, url):
    page = PageData()
    page.feed(document)
    nodes = [node for script in page.scripts for node in walk(script)]
    # Search results include stats; unrelated recommendation carousels do not.
    result = next((node for node in nodes if isinstance(node.get("materials"), list)
                   and "total_count" in node and "page" in node), None)
    if result is None:
        raise ValueError("Не удалось прочитать выдачу Food.ru. Возможно, сайт изменил формат поиска.")
    recipes = []
    for item in result["materials"]:
        if not isinstance(item, dict) or item.get("material_type") != "recipe":
            continue
        try:
            link = recipe_url(f"https://food.ru/recipes/{int(item['id'])}-{item['url_part']}")
        except (KeyError, ValueError, TypeError):
            continue
        stats = item.get("stats") or {}
        rating, votes = rating_values(stats.get("total_rating"), stats.get("rating_count"))
        recipes.append(dict(url=link, title=text(item.get("main_title")), rating=rating,
                            votes=votes, ingredients=[text(v) for v in item.get("ingredients", [])]))
    return dict(recipes=recipes, page=int(result["page"]),
                hasMore=int(result["page"]) * int(result.get("max_per_page", 40)) < int(result["total_count"]))


# Species are checked within each ingredient. One allowed fish never masks another.
OTHER_FISH = re.compile(
    r"\b(?:анчоус\w*|кильк\w*|сельд\w*|селед\w*|сала[кг]\w*|сардин\w*|сарган\w*|"
    r"скумбр\w*|макрел\w*|треск\w*|минта[йя]\w*|хек\w*|мерлуз\w*|пикш\w*|"
    r"камбал\w*|палтус\w*|форел\w*|горбуш\w*|кет[аыуе]\w*|кижуч\w*|нерк\w*|"
    r"голец\w*|гольц\w*|сиг\w*|муксун\w*|нельм\w*|омул\w*|корюш\w*|мойв\w*|"
    r"сайр\w*|судак\w*|окун\w*|щук\w*|карп\w*|сазан\w*|кара[сз]\w*|лещ\w*|"
    r"сом\w*|осетр\w*|стерляд\w*|белуг\w*|пангасиус\w*|тилап\w*|дорад\w*|"
    r"сибас\w*|лаврак\w*|путассу|зубат\w*|шпрот\w*|вобл\w*|таран\w*|"
    r"угор\w*|угр[яе]\w*|хариус\w*|лин[ьяю]\w*|наваг\w*|сайд\w*|"
    r"иваси|хоки|макрурус\w*|маслян\w*\s+рыб\w*|акул\w*|"
    r"сурими|крабов\w*\s+палоч\w*)\b", re.I)
GENERIC_FISH = re.compile(r"\b(?:рыб\w*|икр\w*|морск\w*\s+(?:язык|черт)\w*)\b", re.I)
SALMON = re.compile(r"\b(?:лосос\w*|семг\w*)\b", re.I)
TUNA = re.compile(r"\bтун(?:ец|ц\w*)\b", re.I)
CANNED = re.compile(r"консерв|в\s+собственном\s+соку|в\s+масле", re.I)


def fish_rejection(ingredients):
    for ingredient in ingredients:
        name = ingredient.casefold().replace("ё", "е")
        name = re.sub(r"\bкарпаччо\b", "", name)
        if OTHER_FISH.search(name):
            return f"Рыба исключена: {ingredient}"
        tuna = bool(TUNA.search(name))
        if tuna and not CANNED.search(name):
            return f"Тунец не указан как консервированный: {ingredient}"
        if GENERIC_FISH.search(name) and not SALMON.search(name) and not tuna:
            return f"Рыба исключена или её вид не указан: {ingredient}"
    return ""


def draft_rejection(draft):
    """Only complete recipes may enter the collection automatically."""
    if draft.get("sourceRating", 0) < MIN_RATING or not draft.get("sourceRatingCount", 0):
        return "Рейтинг ниже 4,5 или отсутствуют оценки"
    ingredients = draft.get("ingredients", [])
    reason = fish_rejection([row["ingredientName"] for row in ingredients])
    if reason:
        return reason
    if re.search(r"\bрыб\w*", draft.get("sourceAllergens", ""), re.I):
        allowed_fish = any(SALMON.search(row["ingredientName"].replace("ё", "е").casefold())
                           or TUNA.search(row["ingredientName"].casefold())
                           for row in ingredients)
        if not allowed_fish:
            return "Указан рыбный аллерген, но разрешённый вид рыбы не подтверждён"
    if not draft.get("minutes") or not draft.get("kcal") or not draft.get("sourceServingsKnown", False):
        return "Нужно вручную уточнить время, калорийность или число порций"
    missing = [row["ingredientName"] for row in ingredients if not row.get("grams")]
    if missing:
        return "Не указано количество: " + ", ".join(missing)
    if not ingredients or not draft.get("steps"):
        return "Неполные ингредиенты или способ приготовления"
    return ""
