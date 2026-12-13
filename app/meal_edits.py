"""Per-cell replacement history, one Food.ru refill, and manual fallback."""
import json
import random

from PySide6.QtCore import QObject, Property, Signal, Slot

from .food_discovery import FoodDiscovery
from .planner import candidates
from .recipe_rules import batch_pairs, continuation_target, meal_placement_allowed


class MealEdits(QObject):
    mealEditChanged = Signal()
    manualMealRecipeRequested = Signal(int)

    def initMealEdits(self):
        try:
            value = json.loads(str(self.settings.value("mealReplacementHistory", "{}")))
            self._meal_history = value if isinstance(value, dict) else {}
        except (ValueError, TypeError):
            self._meal_history = {}
        self._meal_request = None
        self._manual_meal = None
        self._meal_discovery = FoodDiscovery(self)
        self._meal_discovery.changed.connect(self.mealEditChanged.emit)
        self._meal_discovery.completed.connect(self.mealSearchCompleted)

    def saveMealHistory(self):
        self.settings.setValue("mealReplacementHistory", json.dumps(self._meal_history))
        self.settings.sync()

    def mealHistory(self, key, day, slot):
        week = self._meal_history.get(key)
        if not isinstance(week, dict):
            week = {}
            self._meal_history[key] = week
        cell = f"{day}:{slot}"
        state = week.get(cell)
        if not isinstance(state, dict):
            state = dict(rejected=[], searched=False)
            week[cell] = state
        if not isinstance(state.get("rejected"), list):
            state["rejected"] = []
        state.setdefault("searched", False)
        return state

    def resetMealHistory(self, key):
        if self._meal_request and self._meal_request["week"] == key:
            self._meal_request = None
            self._meal_discovery.cancel()
        if self._manual_meal and self._manual_meal["week"] == key:
            self._manual_meal = None
        self._meal_history.pop(key, None)
        self.saveMealHistory()
        self.mealEditChanged.emit()

    @Property(bool, notify=mealEditChanged)
    def mealEditBusy(self):
        return self._meal_request is not None or self._manual_meal is not None

    @Property(bool, notify=mealEditChanged)
    def mealSearchBusy(self):
        return self._meal_request is not None

    @Property(bool, notify=mealEditChanged)
    def manualMealPending(self):
        return self._manual_meal is not None

    @Property(str, notify=mealEditChanged)
    def mealEditStatus(self):
        return self._meal_discovery.status if self._meal_request else ""

    def commitMealEdit(self, key, menu):
        self._plans[key] = menu
        if key == self._week.isoformat():
            self._menu = menu
            self._schedule = [[dish is not None for dish in row] for row in menu]
            self.refresh(mark_composed=True)
        else:
            self._confirmed_menus.pop(key, None)
            self._shopping_reports.pop(key, None)
            self.cancelShopping(key)
            self._shopping_notices.pop(key, None)
            self.saveConfirmations()
            self.savePlans()
            self.saveShopping()
            self.changed.emit()
            self.shoppingChanged.emit()
            self.shoppingCalcChanged.emit()

    def placementCells(self, key, day, slot, recipe):
        menu = self._plans[key]
        cells = [(day, slot)]
        if recipe.get("menuDays", 1) == 2:
            schedule = [[dish is not None for dish in row] for row in menu]
            schedule[day][slot] = True
            target = continuation_target(schedule, day)
            if target is None:
                return None
            pairs = batch_pairs(menu, allow_legacy=True)
            # Do not overwrite another cooking batch or somebody else's leftovers.
            if target in pairs and pairs[target] != (day, slot):
                return None
            if target in pairs.values():
                return None
            cells.append(target)
        for d, m in cells:
            if recipe["id"] in self.mealHistory(key, d, m)["rejected"]:
                return None
        return cells if meal_placement_allowed(menu, cells, recipe) else None

    def placeMealRecipe(self, key, day, slot, recipe):
        cells = self.placementCells(key, day, slot, recipe)
        if cells is None:
            return False
        menu = self._plans[key]
        for d, m in cells:
            previous = menu[d][m]
            if previous and previous["id"] != recipe["id"]:
                state = self.mealHistory(key, d, m)
                if previous["id"] not in state["rejected"]:
                    state["rejected"].append(previous["id"])
            menu[d][m] = recipe
        self.saveMealHistory()
        self.commitMealEdit(key, menu)
        return True

    def chooseMealRecipe(self, key, day, slot):
        menu = self._plans[key]
        current = menu[day][slot]
        state = self.mealHistory(key, day, slot)
        choices = [r for r in candidates(slot, self._plan_preferences[key], self.recipes, self._ratings)
                   if r["id"] not in state["rejected"] and (not current or r["id"] != current["id"])
                   and self.placementCells(key, day, slot, r) is not None]
        if not choices:
            return False
        used = {r["id"] for row in menu for r in row if r}
        random.shuffle(choices)
        choices.sort(key=lambda r: (r["id"] in used, self._ratings.get(r["id"]) != 1))
        return self.placeMealRecipe(key, day, slot, choices[0])

    @Slot(int, int)
    def requestMealRecipe(self, day, slot):
        if self.mealEditBusy or not self.currentWeekHasMenu or not (0 <= day < 7 and 0 <= slot < 4):
            return
        key = self._week.isoformat()
        state = self.mealHistory(key, day, slot)
        current = self._menu[day][slot]
        if not current and state["searched"]:
            self.offerManualMeal(key, day, slot)
            return
        if current and current["id"] not in state["rejected"]:
            state["rejected"].append(current["id"])
            self.saveMealHistory()
        if self.chooseMealRecipe(key, day, slot):
            return
        if state["searched"]:
            self.offerManualMeal(key, day, slot)
            return
        state["searched"] = True
        self.saveMealHistory()
        self._meal_request = dict(week=key, day=day, slot=slot,
                                  expected=current["id"] if current else None)
        self.mealEditChanged.emit()
        self.message.emit("Варианты закончились. Ищу три новых рецепта на Food.ru…")
        self._meal_discovery.startForMeal([0, 3, 1, 2][slot], 3)

    def mealSearchCompleted(self, status):
        request = self._meal_request
        self._meal_request = None
        self.mealEditChanged.emit()
        if not request:
            return
        key, day, slot = request["week"], request["day"], request["slot"]
        if key not in self._composed_weeks:
            return
        current = self._plans[key][day][slot]
        if (current["id"] if current else None) != request["expected"]:
            return
        if not self.chooseMealRecipe(key, day, slot):
            self.message.emit(status)
            self.offerManualMeal(key, day, slot)

    @Slot()
    def cancelMealSearch(self):
        if self._meal_request:
            self._meal_discovery.cancel()
            self.mealSearchCompleted("Поиск остановлен. Можно добавить свой рецепт.")

    def offerManualMeal(self, key, day, slot):
        self._manual_meal = dict(week=key, day=day, slot=slot)
        self.mealEditChanged.emit()
        self.message.emit("Подходящие варианты закончились. Добавьте свой рецепт для этого приёма пищи.")
        self.manualMealRecipeRequested.emit(slot)

    @Slot()
    def cancelManualMeal(self):
        request = self._manual_meal
        self._manual_meal = None
        if request and request["week"] in self._composed_weeks:
            menu = self._plans[request["week"]]
            menu[request["day"]][request["slot"]] = None
            self.commitMealEdit(request["week"], menu)
        self.mealEditChanged.emit()

    @Slot(int, int)
    def removeMeal(self, day, slot):
        if not self.currentWeekHasMenu or not (0 <= day < 7 and 0 <= slot < 4):
            return
        key = self._week.isoformat()
        if self._meal_request and (key, day, slot) == (self._meal_request["week"], self._meal_request["day"], self._meal_request["slot"]):
            self._meal_request = None
            self._meal_discovery.cancel()
            self.mealEditChanged.emit()
        self._menu[day][slot] = None
        self.commitMealEdit(key, self._menu)
