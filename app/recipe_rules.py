"""Shared meal eligibility rules for collection recipes and Food.ru drafts."""
import re


def meal_run_allowed(menu, day, slot, recipe):
    """An unplanned meal breaks the run; replacements check both neighbours."""
    length = 1
    for direction in (-1, 1):
        next_day = day + direction
        while 0 <= next_day < len(menu):
            meal = menu[next_day][slot]
            if not meal or meal["id"] != recipe["id"]:
                break
            length += 1
            next_day += direction
    return length <= 2


def meal_placement_allowed(menu, cells, recipe):
    """Check both cooking and leftover cells as one atomic placement."""
    preview = [row[:] for row in menu]
    for day, slot in cells:
        preview[day][slot] = recipe
    return all(meal_run_allowed(preview, day, slot, recipe) for day, slot in cells)


def breakfast_run_allowed(menu, day, recipe):
    return meal_run_allowed(menu, day, 0, recipe)


def continuation_target(schedule, day):
    """Leftovers go to tomorrow's lunch, or dinner when lunch is disabled."""
    if day + 1 >= len(schedule):
        return None
    for slot in (2, 3):
        if schedule[day + 1][slot]:
            return day + 1, slot
    return None


def batch_pairs(menu, allow_legacy=False):
    """Map continuation cells to their cooking cell without changing recipes."""
    schedule = [[dish is not None for dish in row] for row in menu]
    pairs = {}
    for day, row in enumerate(menu):
        for slot, recipe in enumerate(row):
            cell = (day, slot)
            if not recipe or cell in pairs or recipe.get("menuDays", 1) != 2:
                continue
            target = continuation_target(schedule, day)
            targets = [target] if target else []
            if allow_legacy and day + 1 < len(menu):
                targets.append((day + 1, slot))
            for target in targets:
                if target in pairs:
                    continue
                following = menu[target[0]][target[1]]
                if following and following["id"] == recipe["id"]:
                    pairs[target] = cell
                    break
    return pairs


def normalized(value):
    return str(value).casefold().replace("ё", "е")


def ingredient_names(recipe):
    items = recipe.get("ingredientItems") or recipe.get("ingredients") or []
    if isinstance(items, dict):
        return list(items)
    return [item if isinstance(item, str) else item.get("name", item.get("ingredientName", ""))
            for item in items]


def is_light_dinner(recipe):
    """A conservative app preference, not a nutritional/medical classification.

    Prefer salads, plain cottage cheese/yogurt combinations, vegetable plates
    and vegetable soups. Avoid rich dressings and substantial main dishes.
    """
    title = normalized(recipe.get("title", ""))
    ingredients = normalized(" ".join(ingredient_names(recipe)))
    try:
        kcal = float(recipe.get("kcal") or 0)
    except (TypeError, ValueError):
        return False
    if kcal > 450:
        return False
    if re.search(r"\b(?:оливье|мимоз\w*|шуб\w*|пицц\w*|бургер\w*|шаурм\w*|"
                 r"плов\w*|паст[аыуе]|макарон\w*|пельмен\w*|вареник\w*|"
                 r"торт\w*|пирог\w*|кекс\w*|сырник\w*|чизкейк\w*|печенье)\b", title):
        return False
    if re.search(r"\b(?:майонез\w*|бекон\w*|сал[оа]|колбас\w*|сервелат\w*|"
                 r"сгущен\w*|шоколад\w*)\b", ingredients):
        return False
    light_title = re.search(r"\b(?:салат\w*|творог\w*|творожн\w*|йогурт\w*|"
                            r"овощн\w*\s+(?:суп\w*|тарелк\w*|ассорти|рагу)|"
                            r"(?:тушен\w*|запечен\w*)\s+овощ\w*)\b", title)
    # A personal recipe can have an arbitrary title such as "Our evening bowl".
    plain_dairy = re.search(r"\b(?:творог\w*|йогурт\w*)\b", ingredients)
    return bool(light_title or plain_dairy)


def eligible_for_slot(recipe, slot):
    categories = ((0,), (3, 0), (1,), (2,))[slot]
    return recipe.get("meal") in categories and (slot != 3 or is_light_dinner(recipe))
