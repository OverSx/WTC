"""Weekly composition with per-meal liked/unrated quotas and paired leftovers."""
import hashlib
from collections import Counter

from .recipe_rules import continuation_target, eligible_for_slot, meal_placement_allowed


SLOT_CATEGORIES = (0, 3, 1, 2)
MEAL_LABELS = ("завтрака", "бранча", "обеда", "ужина")


def validate_quotas(schedule, values=None):
    counts = [sum(day[slot] for day in schedule) for slot in range(4)]
    values = [0] * 4 if values is None else values
    if (not isinstance(values, (list, tuple)) or len(values) != 4
            or any(type(value) is not int or not 0 <= value <= counts[slot]
                   for slot, value in enumerate(values))):
        raise ValueError("Проверьте количество блюд без оценки для каждого приёма пищи.")
    return tuple(values)


def compose_week(schedule, recipes, unrated_counts=None, ratings=None, seed=0):
    """Use existing unrated recipes before requesting additional search results.

    Slider values are preferences for occupied meal cells. Extra unrated meals
    are allowed when necessary; all meal runs and leftover pairing stay hard.
    """
    ratings = ratings or {}
    quota = validate_quotas(schedule, unrated_counts)
    pools = [[r for r in recipes if eligible_for_slot(r, slot) and ratings.get(r["id"]) != -1]
             for slot in range(4)]
    slots = [(day, slot) for day in range(7) for slot in range(4) if schedule[day][slot]]
    menu = [[None] * 4 for _ in range(7)]
    usage = Counter()
    failed = set()
    possible = {}
    for day, slot in slots:
        choices = [r for r in pools[slot]
                   if r.get("menuDays", 1) != 2 or continuation_target(schedule, day) is not None]
        if day > 0 and continuation_target(schedule, day - 1) == (day, slot):
            choices += [r for source in range(4) if schedule[day - 1][source]
                        for r in pools[source] if r.get("menuDays", 1) == 2]
        possible[day, slot] = ({r["id"] for r in choices if ratings.get(r["id"]) == 1},
                              any(ratings.get(r["id"], 0) == 0 for r in choices))

    def minimum_extra(remaining, allow_missing, budget):
        """Cheap lower bound prevents exploring other meals for a forced run."""
        extra = 0
        for slot in range(4):
            liked_ids = set().union(*(possible[d, slot][0] for d in range(7) if schedule[d][slot]))
            if len(liked_ids) > 1:
                needed = sum(menu[d][slot] is None and not possible[d, slot][0]
                             for d in range(7) if schedule[d][slot])
            else:
                only = next(iter(liked_ids), None)
                costs = {0: 0}
                for day in range(7):
                    next_costs = {}
                    def keep(run, cost):
                        if run <= 2:
                            next_costs[run] = min(next_costs.get(run, 100), cost)
                    for run, cost in costs.items():
                        if not schedule[day][slot]:
                            keep(0, cost)
                        elif menu[day][slot] is not None:
                            keep(run + 1 if menu[day][slot]["id"] == only else 0, cost)
                        else:
                            liked, neutral = possible[day, slot]
                            if liked:
                                keep(run + 1, cost)
                            if neutral or (allow_missing and (remaining[slot] > 0 or budget > 0)):
                                keep(0, cost + 1)
                    costs = next_costs
                    if not costs:
                        return budget + 1
                needed = min(costs.values())
            extra += max(0, needed - remaining[slot])
        return extra

    def tie(value):
        return hashlib.sha256(f"{seed}:{value}".encode()).digest()

    def covers(recipe, day, slot):
        cells = [(day, slot)]
        if recipe.get("menuDays", 1) == 2:
            target = continuation_target(schedule, day)
            if target is None or menu[target[0]][target[1]] is not None:
                return None
            cells.append(target)
        return cells if meal_placement_allowed(menu, cells, recipe) else None

    def search(index, remaining, allow_missing, extra_budget=0):
        while index < len(slots) and menu[slots[index][0]][slots[index][1]] is not None:
            index += 1
        if index == len(slots):
            return not any(remaining)
        unfilled = tuple(sum(m == meal and menu[d][m] is None for d, m in slots[index:])
                         for meal in range(4))
        if any(value < 0 or value > unfilled[m] for m, value in enumerate(remaining)):
            return False
        if minimum_extra(remaining, allow_missing, extra_budget) > extra_budget:
            return False
        reservations = tuple((i, menu[slots[i][0]][slots[i][1]]["id"]) for i in range(index, len(slots))
                             if menu[slots[i][0]][slots[i][1]] is not None)
        day, slot = slots[index]
        meal_history = tuple(tuple(dish["id"] if dish else None for dish in menu[d])
                             for d in range(max(0, day - 2), day + 1))
        state = index, remaining, reservations, meal_history, extra_budget
        if state in failed:
            return False
        options = []
        for recipe in pools[slot]:
            liked = ratings.get(recipe["id"]) == 1
            cells = covers(recipe, day, slot)
            if cells is not None:
                options.append((recipe, cells, liked, False))
        if allow_missing and (remaining[slot] > 0 or extra_budget > 0):
            missing = dict(id=f"missing_{day}_{slot}", meal=SLOT_CATEGORIES[slot], menuDays=1)
            options.append((missing, [(day, slot)], False, True))

        def priority(option):
            recipe, cells, liked, missing = option
            return missing, int(not liked and remaining[slot] == 0), usage[recipe["id"]], tie(f"class:{index}:{liked}"), tie(recipe["id"])

        options.sort(key=priority)
        groups = set()
        for recipe, cells, liked, missing in options:
            # Identity matters for every meal's consecutive-day limit.
            group = recipe["id"], len(cells), liked, missing
            if group in groups:
                continue
            groups.add(group)
            filled = tuple(sum(m == meal for _, m in cells) for meal in range(4))
            cost = tuple(0 if liked else filled[m] for m in range(4))
            extra = sum(max(0, cost[m] - remaining[m]) for m in range(4))
            following = tuple(max(0, remaining[m] - cost[m]) for m in range(4))
            if extra > extra_budget or any(following[m] > unfilled[m] - filled[m] for m in range(4)):
                continue
            for d, m in cells:
                menu[d][m] = recipe
            usage[recipe["id"]] += 1
            if search(index + 1, following, allow_missing, extra_budget - extra):
                return True
            usage[recipe["id"]] -= 1
            for d, m in cells:
                menu[d][m] = None
        failed.add(state)
        return False

    # Prefer the requested mix, then the smallest necessary departure from it.
    # Existing collection recipes are exhausted before requesting web searches.
    solved = False
    max_extra = len(slots) - sum(quota)
    for allow_missing in (False, True):
        for extra_budget in range(max_extra + 1):
            failed.clear()
            if search(0, quota, allow_missing, extra_budget):
                solved = True
                break
        if solved:
            break
    if not solved:
        raise ValueError(
            "Не удалось подобрать допустимое меню даже с дополнительными блюдами без оценки. "
            "Одинаковое блюдо в одном приёме пищи допустимо максимум два дня подряд; "
            "для двухдневной готовки нужен обед или ужин следующего дня внутри недели.")

    missing = Counter()
    details = dict(liked=[0] * 4, unrated=[0] * 4)
    for day, slot in slots:
        recipe = menu[day][slot]
        details["liked" if ratings.get(recipe["id"]) == 1 else "unrated"][slot] += 1
        if recipe["id"].startswith("missing_"):
            missing[slot] += 1
    return menu, missing, details
