import json
import random
import re
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date, timedelta
from uuid import uuid4

from PySide6.QtCore import QObject, Property, QSettings, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from .catalog import PRODUCTS
from .countries import DISCOUNTS_URL, GEORGIA, load_countries, parse_country, validate_preferences
from .planner import MEAL_NAMES, candidates, default_schedule, money, validate_schedule
from .shopping import collect_ingredients, signature, sanitize_report, remove_ignored_products, has_recorded_pack, clear_promotion
from .product_matching import normalized, is_ham
from .tergi import TergiCatalog
from .noste import chicken_cut, is_product_url
from .food_loader import FoodRecipeLoader
from .food_discovery import FoodDiscovery
from .menu_builder import compose_week, validate_quotas
from .meal_edits import MealEdits
from .recipe_rules import batch_pairs, continuation_target, meal_placement_allowed, meal_run_allowed


def week_start(day):
    """All app weeks start on Saturday (Python weekday 5)."""
    return day - timedelta(days=(day.weekday() - 5) % 7)


def week_label(start):
    return f"{start:%d.%m.%Y} — {start + timedelta(days=6):%d.%m.%Y}"


class Backend(MealEdits):
    changed = Signal()
    preferencesChanged = Signal()
    countriesChanged = Signal()
    ratingsChanged = Signal()
    recipesChanged = Signal()
    shoppingChanged = Signal()
    shoppingCalcChanged = Signal()
    message = Signal(str)
    menuBuildChanged = Signal()
    menuBuilt = Signal()
    recipeFiltersChanged = Signal()
    recipeCollectionChanged = Signal()

    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings()
        self.recipesChanged.connect(self.recipeCollectionChanged.emit)
        self.recipeFiltersChanged.connect(self.recipeCollectionChanged.emit)
        try:
            filters = json.loads(str(self.settings.value("recipeMealFilters", "[true,true,true,true]")))
            self._recipe_filters = filters if isinstance(filters, list) and len(filters) == 4 and all(type(v) is bool for v in filters) else [True] * 4
        except (ValueError, TypeError):
            self._recipe_filters = [True] * 4
        self._recipe_importer = FoodRecipeLoader(self)
        self._recipe_discovery = FoodDiscovery(self)
        self._recipe_discovery.changed.connect(self.menuBuildChanged.emit)
        self._recipe_discovery.completed.connect(self.discoveryCompleted)
        self._pending_build = None
        self._build_error = ""
        self._legacy_recipe_ids = {}
        self._custom_recipes = []
        try:
            saved_recipes = json.loads(str(self.settings.value("customRecipes", "[]")))
        except (ValueError, TypeError):
            saved_recipes = []
        if isinstance(saved_recipes, list):
            seen = set()
            for item in saved_recipes:
                try:
                    key = item["id"]
                    if not isinstance(key, str) or not key.startswith("user_") or key in seen:
                        continue
                    custom = self.customRecipe(item, key)
                except (ValueError, TypeError, KeyError):
                    continue
                self._custom_recipes.append(custom)
                seen.add(key)
        # Preserve user edits to former demo dishes as ordinary user recipes.
        try:
            edits = json.loads(str(self.settings.value("recipeEdits", "{}")))
        except (ValueError, TypeError):
            edits = {}
        if isinstance(edits, dict):
            for old_key, data in edits.items():
                try:
                    key = "user_legacy_" + old_key
                    custom = next((r for r in self._custom_recipes if r["id"] == key), None)
                    if custom is None:
                        custom = self.customRecipe(data, key)
                        self._custom_recipes.append(custom)
                    self._legacy_recipe_ids[old_key] = custom
                except (ValueError, TypeError, KeyError):
                    continue
            self.settings.setValue("customRecipes", json.dumps(self._custom_recipes, ensure_ascii=False))
        try:
            ratings = json.loads(str(self.settings.value("recipeRatings", "{}")))
            if isinstance(ratings, dict):
                ratings = {self._legacy_recipe_ids[key]["id"] if key in self._legacy_recipe_ids else key: value
                           for key, value in ratings.items()}
            self._ratings = {key: value for key, value in ratings.items()
                             if key in {r["id"] for r in self.recipes} and type(value) is int and value in (-1, 1)} if isinstance(ratings, dict) else {}
        except (ValueError, TypeError):
            self._ratings = {}
        try:
            self._countries = load_countries(json.loads(str(self.settings.value("countries", "[]"))))
        except (ValueError, TypeError):
            self._countries = load_countries([])
        defaults = dict(people=2, budget=300, country=GEORGIA)
        try:
            saved = json.loads(str(self.settings.value("preferences", "{}")))
            if isinstance(saved, dict):
                defaults.update({k: saved[k] for k in defaults if k in saved})
            self._prefs = validate_preferences(defaults, self._countries)
        except (ValueError, TypeError, KeyError):
            self._prefs = validate_preferences({}, self._countries)
        # Persist the migration so old hidden restrictions do not survive.
        self.settings.setValue("preferences", json.dumps(self._prefs, ensure_ascii=False))
        # Viewing starts with the current week; the creation calendar defaults to next week.
        self._week = week_start(date.today())
        try:
            self._schedule = validate_schedule(json.loads(str(self.settings.value("schedule", "null"))))
        except (ValueError, TypeError):
            self._schedule = default_schedule()
        if str(self.settings.value("scheduleWeekStart", "0")) != "5":
            # Keep saved selections attached to their original weekdays.
            self._schedule = self._schedule[5:] + self._schedule[:5]
            self.settings.setValue("schedule", json.dumps(self._schedule))
            self.settings.setValue("scheduleWeekStart", "5")
            self.settings.sync()
        self._menu = []
        self._plans = {}
        self._plan_preferences = {}
        self._composed_weeks = set()
        try:
            cleared = json.loads(str(self.settings.value("clearedWeeks", "[]")))
            self._cleared_weeks = {key for key in cleared if isinstance(key, str) and week_start(date.fromisoformat(key)).isoformat() == key} if isinstance(cleared, list) else set()
        except (ValueError, TypeError):
            self._cleared_weeks = set()
        self.loadPlans()
        self._today = date.today()
        self._rows, self._total, self._savings, self._totals = [], 0, 0, {}
        self._checked = set()
        try:
            reports = json.loads(str(self.settings.value("weeklyShopping", "{}")))
            self._shopping_reports = reports if isinstance(reports, dict) else {}
        except (ValueError, TypeError):
            self._shopping_reports = {}
        try:
            preferences = json.loads(str(self.settings.value("productPreferences", "{}")))
            self._product_preferences = preferences if isinstance(preferences, dict) else {}
        except (ValueError, TypeError):
            self._product_preferences = {}
        repaired = False
        for report in self._shopping_reports.values():
            if isinstance(report, dict):
                repaired = sanitize_report(report, self._product_preferences) or repaired
        if repaired:
            self.saveShopping()
        try:
            confirmed = json.loads(str(self.settings.value("confirmedMenus", "{}")))
            self._confirmed_menus = confirmed if isinstance(confirmed, dict) else {}
        except (ValueError, TypeError):
            self._confirmed_menus = {}
        if not self.settings.contains("confirmedMenus"):
            # Keep existing calculated baskets and purchase marks available.
            for key, report in self._shopping_reports.items():
                if (key in self._composed_weeks and isinstance(report, dict) and report.get("rows")
                        and report.get("signature") == signature(self._plans[key], self._plan_preferences[key])):
                    self._confirmed_menus[key] = report["signature"]
            self.saveConfirmations()
        self._shopping_ready = False
        self._shopping_error = ""
        self._shopping_jobs = {}
        self._product_price_jobs = {}
        self._shopping_notices = {}
        self.initMealEdits()
        self.selectWeek(self._week.isoformat(), False)
        self._date_timer = QTimer(self)
        self._date_timer.setInterval(60_000)
        self._date_timer.timeout.connect(self.updateDate)
        self._date_timer.start()

    def loadPlans(self):
        recipes = {recipe["id"]: recipe for recipe in self.recipes}
        recipes.update(self._legacy_recipe_ids)
        try:
            saved = json.loads(str(self.settings.value("weeklyMenus", "{}")))
        except (ValueError, TypeError):
            return
        if not isinstance(saved, dict):
            return
        for key, rows in saved.items():
            try:
                if key in self._cleared_weeks:
                    continue
                saved_preferences = rows.get("preferences", self._prefs) if isinstance(rows, dict) else self._prefs
                rows = rows.get("menu") if isinstance(rows, dict) else rows
                if week_start(date.fromisoformat(key)).isoformat() != key:
                    continue
                if not isinstance(rows, list) or len(rows) != 7:
                    continue
                if any(not isinstance(row, list) or len(row) != 4 for row in rows):
                    continue
                menu = [[recipes[item] if item is not None else None for item in row] for row in rows]
            except (ValueError, TypeError, KeyError):
                continue
            self._plans[key] = menu
            try:
                self._plan_preferences[key] = validate_preferences(saved_preferences, self._countries)
            except (ValueError, TypeError, AttributeError):
                self._plan_preferences[key] = self._prefs.copy()
            self._composed_weeks.add(key)

    def savePlans(self):
        saved = {key: dict(menu=[[dish["id"] if dish else None for dish in day] for day in self._plans[key]],
                           preferences=self._plan_preferences.get(key, self._prefs).copy())
                 for key in sorted(self._composed_weeks)}
        self.settings.setValue("weeklyMenus", json.dumps(saved))
        self.settings.setValue("clearedWeeks", json.dumps(sorted(self._cleared_weeks)))
        self.settings.sync()

    @Property("QStringList", notify=changed)
    def plannedWeeks(self):
        return sorted(self._composed_weeks)

    def updateDate(self):
        if date.today() != self._today:
            self._today = date.today()
            self.changed.emit()

    @Property("QVariantList", notify=changed)
    def homeDays(self):
        names = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
        result = []
        for offset, label in [(-1, "Вчера"), (0, "Сегодня"), (1, "Завтра")]:
            day = date.today() + timedelta(days=offset)
            start = week_start(day)
            key = start.isoformat()
            meals = self._plans[key][(day - start).days] if key in self._composed_weeks and key in self._plans else [None] * 4
            result.append(dict(label=label, weekday=names[day.weekday()], today=offset == 0,
                               meals=[dict(label=MEAL_NAMES[m], title=dish["title"], kcal=dish["kcal"], dish=dict(dish))
                                      for m, dish in enumerate(meals) if dish]))
        return result

    @Property(str, notify=changed)
    def homeWeekLabel(self):
        return week_label(week_start(self._today))

    @Property("QStringList", notify=countriesChanged)
    def countryNames(self):
        return [country["name"] for country in self._countries]

    @Slot(str, result="QStringList")
    def storesForCountry(self, country):
        return next((c["stores"][:] for c in self._countries if c["name"] == country), [])

    @Slot(str, result=str)
    def discountsSource(self, country):
        return DISCOUNTS_URL if country == GEORGIA else ""

    @Slot(str, str, result=bool)
    def addCountry(self, name, stores_text):
        try:
            country = parse_country(name, stores_text, self._countries)
        except ValueError as error:
            self.message.emit(str(error))
            return False
        self._countries.append(country)
        self.settings.setValue("countries", json.dumps(self._countries, ensure_ascii=False))
        self.settings.sync()
        self.countriesChanged.emit()
        self.message.emit("Страна и магазины добавлены.")
        return True

    @Property("QVariantMap", notify=preferencesChanged)
    def preferences(self):
        return self._prefs.copy()

    @Property("QVariantMap", notify=changed)
    def planPreferences(self):
        return self._plan_preferences.get(self._week.isoformat(), self._prefs).copy()

    @Property("QVariantList", notify=changed)
    def days(self):
        continuations = batch_pairs(self._menu, allow_legacy=True)
        names = ["Суббота", "Воскресенье", "Понедельник", "Вторник", "Среда", "Четверг", "Пятница"]
        return [dict(name=names[i], date=(self._week + timedelta(days=i)).strftime("%d.%m"),
                     meals=[dict(label=MEAL_NAMES[m], enabled=self._schedule[i][m],
                                 dish=(dict(dish, menuDays=1) if dish and dish.get("menuDays") == 2
                                       and (i, m) not in continuations and (i, m) not in continuations.values() else dish or {}),
                                 leftover=(i, m) in continuations)
                            for m, dish in enumerate(day)],
                     count=sum(self._schedule[i]), kcal=sum(r["kcal"] for r in day if r))
                for i, day in enumerate(self._menu)]

    @Property(str, notify=changed)
    def weekLabel(self):
        return week_label(self._week)

    @Property(str, notify=changed)
    def currentWeekStart(self):
        return self._week.isoformat()

    @Property(bool, notify=changed)
    def currentWeekHasMenu(self):
        return self._week.isoformat() in self._composed_weeks

    @Property("QVariantList", notify=shoppingChanged)
    def shopping(self):
        rows = sorted(self._rows, key=lambda row: (
            self._shopping_ready and bool(row.get("priceKnown")), row["id"] in self._checked))
        return [dict(row, checked=row["id"] in self._checked,
                     userVerified=bool(self._product_preferences.get(normalized(row["name"]), {}).get("url")
                         or self._product_preferences.get(normalized(row["name"]), {}).get("amount", 0) > 0)) for row in rows]

    @Property("QVariantList", notify=changed)
    def storeTotals(self):
        result = []
        for store in self.storesForCountry(self.planPreferences["country"]):
            selected = [r for r in self._rows if r["store"] == store and r["priceKnown"]]
            offers = [o for r in self._rows for o in r.get("offers", []) if o["store"] == store]
            if selected:
                result.append(dict(name=store, total=money(sum(o["price"] for o in offers)),
                                   selected=money(sum(r["price"] for r in selected)), count=len(selected), coverage=len(offers)))
        return sorted(result, key=lambda s: s["selected"], reverse=True)

    @Property(bool, notify=changed)
    def shoppingReady(self):
        return self._shopping_ready

    @Property(bool, notify=shoppingChanged)
    def shoppingCanExport(self):
        key = self._week.isoformat()
        return (self.menuConfirmed and self._shopping_ready and bool(self._rows)
                and all(row.get("priceKnown", False) for row in self._rows)
                and not self.shoppingBusy and not any(k[0] == key for k in self._product_price_jobs))

    def shoppingExportText(self):
        if not self.shoppingCanExport:
            return ""
        groups = {}
        for row in self._rows:
            groups.setdefault(row.get("store") or "Другие товары", []).append(row)
        end = self._week + timedelta(days=6)
        lines = [f"{self._week:%d.%m}-{end:%d.%m}"]
        for store, rows in sorted(groups.items(), key=lambda item: (-sum(r["price"] for r in item[1]), item[0])):
            lines.append(store)
            for row in sorted(rows, key=lambda r: r["name"].casefold()):
                lines.append(f"{row['name']} - {row['quantity']}")
            lines.append("")
        return "\n".join(lines).rstrip()

    @Slot(result=bool)
    def copyShoppingList(self):
        text = self.shoppingExportText()
        if not text:
            self.message.emit("Выгрузка доступна, когда рассчитаны цены всех продуктов.")
            return False
        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            self.message.emit("Не удалось открыть буфер обмена.")
            return False
        clipboard.setText(text)
        self.message.emit("Список продуктов скопирован.")
        return True

    @Property(bool, notify=shoppingCalcChanged)
    def shoppingBusy(self):
        return self._week.isoformat() in self._shopping_jobs

    @Slot(str, result="QVariantMap")
    def preferredProduct(self, ingredient):
        return self._product_preferences.get(normalized(ingredient), {}).copy()

    @Slot(str, result=bool)
    def isNosteIngredient(self, ingredient):
        return self.planPreferences["country"] == GEORGIA and chicken_cut(ingredient) is not None and not is_ham(ingredient)

    @Slot(str, str, int, str, result=bool)
    def savePreferredProduct(self, ingredient, url, amount, unit):
        url = url.strip()
        noste = self.isNosteIngredient(ingredient)
        match = re.fullmatch(r"https://tergi\.app/product/(\d+)(?:[?#].*)?/?", url)
        valid_url = is_product_url(url) if noste else bool(match)
        if not ingredient.strip() or not valid_url or not 0 <= amount <= 1_000_000 or unit not in ("g", "ml", "pcs"):
            if noste:
                self.message.emit("Для курицы вставьте ссылку на товар https://nostecompany.ge/en/products/…/")
                return False
            self.message.emit("Вставьте ссылку https://tergi.app/product/… и проверьте размер упаковки.")
            return False
        previous = self._product_preferences.get(normalized(ingredient), {})
        self._product_preferences[normalized(ingredient)] = dict(
            url=url if noste else "https://tergi.app/product/" + match[1],
            amount=1000 if noste else amount, unit="g" if noste else unit)
        if previous.get("url") == self._product_preferences[normalized(ingredient)]["url"] and previous.get("title"):
            self._product_preferences[normalized(ingredient)]["title"] = previous["title"]
        self.settings.setValue("productPreferences", json.dumps(self._product_preferences, ensure_ascii=False))
        self.settings.sync()
        self.shoppingChanged.emit()
        updating = self.recalculateProduct(ingredient)
        self.message.emit("Товар закреплён. Обновляем его стоимость…" if updating else "Товар закреплён для этого продукта в любой неделе.")
        return True

    def recalculateProduct(self, ingredient):
        key = self._week.isoformat()
        report = self._shopping_reports.get(key)
        if not report or not self.menuConfirmed:
            return False
        active = self._shopping_jobs.get(key)
        rows = active["rows"] if active else report["rows"]
        source = next((r for r in rows if normalized(r["name"]) == normalized(ingredient)), None)
        if source is None:
            return False
        job_key = (key, source["id"])
        previous = self._product_price_jobs.pop(job_key, None)
        if previous:
            previous["catalog"].cancel()
            previous["catalog"].deleteLater()
        row = deepcopy(source)
        clear_promotion(row)
        row.update(packaging="", packages=0, store="", price=0, regular=0, discount=0,
                   priceKnown=False, productName="", sourceUrl="", offers=[], conversionNote="", status="")
        catalog = TergiCatalog(self)
        fingerprint = signature(self._menu, self.planPreferences)
        self._product_price_jobs[job_key] = dict(catalog=catalog, fingerprint=fingerprint)
        if active:
            active.setdefault("rowOverrides", {}).pop(row["id"], None)
        catalog.completed.connect(lambda result, error: self.productPriceCompleted(job_key, catalog, result, error))
        catalog.start([row], self.storesForCountry(self.planPreferences["country"]), deepcopy(self._product_preferences))
        self.shoppingChanged.emit()
        return True

    def restoreRejectedProductPrices(self, key):
        if key != self._week.isoformat() or not self.menuConfirmed or self.shoppingBusy:
            return
        for row in list(self._rows):
            if (row.get("priceKnown") or not row.get("rejectedOffer")
                    or not row.get("status", "").startswith("Старая цена исключена:")
                    or (key, row["id"]) in self._product_price_jobs):
                continue
            preference = self._product_preferences.get(normalized(row["name"]), {})
            if preference.get("url") and (has_recorded_pack(row) or preference.get("amount", 0) >= 1):
                self.recalculateProduct(row["name"])

    def productPriceCompleted(self, job_key, catalog, rows, error):
        job = self._product_price_jobs.get(job_key)
        if not job or job["catalog"] is not catalog:
            return
        del self._product_price_jobs[job_key]
        self.shoppingChanged.emit()
        catalog.deleteLater()
        key, row_id = job_key
        report = self._shopping_reports.get(key)
        plan, prefs = self._plans.get(key), self._plan_preferences.get(key)
        if (not rows or not report or plan is None or prefs is None
                or key not in self._composed_weeks or report.get("signature") != job["fingerprint"]
                or signature(plan, prefs) != job["fingerprint"]):
            return
        result = deepcopy(rows[0])
        self.rememberProductTitles([result])
        index = next((i for i, row in enumerate(report["rows"]) if row["id"] == row_id), None)
        if index is None:
            return
        report["rows"][index] = result
        report["total"] = money(sum(r["price"] for r in report["rows"] if r["priceKnown"]))
        report["savings"] = money(sum(r["regular"] - r["price"] for r in report["rows"] if r["priceKnown"]))
        report["priced"] = report.get("priced", False) or any(r["priceKnown"] for r in report["rows"])
        unknown = sum(not r["priceKnown"] for r in report["rows"])
        report["error"] = error or (f"Без цены: {unknown} продуктов." if unknown else "")
        self._shopping_notices.pop(key, None)
        active = self._shopping_jobs.get(key)
        if active:
            active.setdefault("rowOverrides", {})[row_id] = deepcopy(result)
            self.applyProductOverrides(active, active["rows"])
        self.saveShopping()
        if key == self._week.isoformat():
            self._rows = active["rows"] if active else report["rows"]
            self._total = money(sum(r["price"] for r in self._rows if r["priceKnown"]))
            self._savings = money(sum(r["regular"] - r["price"] for r in self._rows if r["priceKnown"]))
            self._shopping_ready = not active and report["priced"]
            self._shopping_error = report["error"]
            self.changed.emit()
            self.shoppingChanged.emit()
            self.shoppingCalcChanged.emit()
            self.message.emit(f"Стоимость «{result['name']}» обновлена." if result["priceKnown"] else
                              error or result.get("status") or "Не удалось определить цену выбранного товара.")

    @staticmethod
    def applyProductOverrides(job, rows):
        overrides = job.get("rowOverrides", {})
        for row in rows:
            if row["id"] in overrides:
                row.update(deepcopy(overrides[row["id"]]))

    @Slot(str)
    def clearPreferredProduct(self, ingredient):
        self._product_preferences.pop(normalized(ingredient), None)
        self.settings.setValue("productPreferences", json.dumps(self._product_preferences, ensure_ascii=False))
        self.settings.sync()
        self.shoppingChanged.emit()
        self.message.emit("Для этого ингредиента снова используется автоматический подбор.")

    @Property(bool, notify=changed)
    def menuConfirmed(self):
        return self.currentWeekHasMenu and self._confirmed_menus.get(self._week.isoformat()) == signature(self._menu, self.planPreferences)

    def saveConfirmations(self):
        self.settings.setValue("confirmedMenus", json.dumps(self._confirmed_menus))

    @Slot()
    def confirmMenu(self):
        if not self.currentWeekHasMenu or self.shoppingBusy or self.menuConfirmed:
            return
        key = self._week.isoformat()
        prefs = self.planPreferences
        rows = collect_ingredients(self._menu, prefs["people"])
        for row in rows:
            row["status"] = "Стоимость ещё не рассчитана"
        fingerprint = signature(self._menu, prefs)
        self._confirmed_menus[key] = fingerprint
        self._shopping_reports[key] = dict(signature=fingerprint, rows=rows, total=0,
                                           savings=0, checked=[], error="", priced=False)
        self._shopping_notices.pop(key, None)
        self.saveConfirmations()
        self.saveShopping()
        self.refresh()
        self.message.emit("Меню подтверждено. Список продуктов собран — теперь можно рассчитать стоимость.")

    @Property(bool, notify=shoppingCalcChanged)
    def shoppingCanCalculate(self):
        return self.menuConfirmed and not self.shoppingBusy and len(self._shopping_jobs) < 2

    @Property("QVariantList", notify=shoppingCalcChanged)
    def shoppingCalculations(self):
        result = []
        for key, job in self._shopping_jobs.items():
            catalog = job["catalog"]
            total = len(job["rows"])
            processed = min(total, round(catalog.progress * total))
            result.append(dict(week=key, weekLabel=week_label(date.fromisoformat(key)),
                               progress=catalog.progress, total=total, processed=processed,
                               remaining=total - processed, status=catalog.status))
        return result

    @Property(float, notify=shoppingCalcChanged)
    def shoppingProgress(self):
        job = self._shopping_jobs.get(self._week.isoformat())
        return job["catalog"].progress if job else 0

    @Property(int, notify=shoppingCalcChanged)
    def shoppingTotalProducts(self):
        job = self._shopping_jobs.get(self._week.isoformat())
        return len(job["rows"]) if job else 0

    @Property(int, notify=shoppingCalcChanged)
    def shoppingProcessedProducts(self):
        return min(self.shoppingTotalProducts, round(self.shoppingProgress * self.shoppingTotalProducts))

    @Property(str, notify=shoppingCalcChanged)
    def shoppingCalculationWeek(self):
        return week_label(self._week) if self.shoppingBusy else ""

    @Property(str, notify=shoppingCalcChanged)
    def shoppingStatus(self):
        job = self._shopping_jobs.get(self._week.isoformat())
        if job:
            return job["catalog"].status
        if self._shopping_error:
            return self._shopping_error
        if self.currentWeekHasMenu and not self.menuConfirmed:
            return "Проверьте блюда и нажмите «Подтвердить меню», чтобы собрать список продуктов."
        if self.currentWeekHasMenu and not self.shoppingReady and len(self._shopping_jobs) >= 2:
            return "Для этой недели расчёт не запущен. Уже рассчитываются две другие недели; дождитесь завершения или остановите одну из них."
        if self.menuConfirmed and not self.shoppingReady:
            return "Список продуктов собран. Стоимость можно рассчитать отдельно."
        return ""

    @Slot()
    def calculateShopping(self):
        if not self.currentWeekHasMenu or self.shoppingBusy:
            return
        if not self.menuConfirmed:
            self.message.emit("Сначала проверьте блюда и подтвердите меню.")
            return
        if len(self._shopping_jobs) >= 2:
            self.message.emit("Одновременно можно рассчитывать не больше двух недель. Дождитесь завершения или остановите один расчёт.")
            return
        key = self._week.isoformat()
        prefs = self.planPreferences
        for job_key in list(self._product_price_jobs):
            if job_key[0] == key:
                job = self._product_price_jobs.pop(job_key)
                job["catalog"].cancel()
                job["catalog"].deleteLater()
        self._shopping_error = ""
        self._shopping_ready = False
        report = self._shopping_reports[key]
        if remove_ignored_products(report):
            self.saveShopping()
        self._rows = deepcopy(report["rows"])
        for row in self._rows:
            clear_promotion(row)
            row.update(packaging="", packages=0, store="", price=0, regular=0, discount=0,
                       priceKnown=False, productName="", sourceUrl="", offers=[], conversionNote="", status="Ищу предложение")
        self._total, self._savings = 0, 0
        self._checked = set(report.get("checked", []))
        self._shopping_notices.pop(key, None)
        catalog = TergiCatalog(self)
        self._shopping_jobs[key] = dict(catalog=catalog, rows=self._rows, fingerprint=signature(self._menu, prefs))
        catalog.changed.connect(lambda: self.shoppingCalculationChanged(key, catalog))
        catalog.completed.connect(lambda rows, error: self.shoppingCompleted(key, catalog, rows, error))
        self.changed.emit()
        self.shoppingChanged.emit()
        self.shoppingCalcChanged.emit()
        if prefs["country"] != GEORGIA:
            self.shoppingCompleted(key, catalog, self._rows, "Каталог Tergi доступен только для Грузии. Ингредиенты собраны без цен.")
        else:
            catalog.start(self._rows, self.storesForCountry(prefs["country"]), deepcopy(self._product_preferences))

    def shoppingCalculationChanged(self, key, catalog):
        job = self._shopping_jobs.get(key)
        if job and job["catalog"] is catalog:
            self.applyProductOverrides(job, job["rows"])
        if job and job["catalog"] is catalog and key == self._week.isoformat():
            self._total = money(sum(row["price"] for row in job["rows"] if row["priceKnown"]))
            self._savings = money(sum(row["regular"] - row["price"] for row in job["rows"] if row["priceKnown"]))
            self.changed.emit()
            self.shoppingChanged.emit()
        self.shoppingCalcChanged.emit()

    @Slot()
    @Slot(str)
    def cancelShopping(self, selected_week=""):
        key = selected_week or self._week.isoformat()
        job = self._shopping_jobs.pop(key, None)
        if not job:
            return
        job["catalog"].cancel()
        job["catalog"].deleteLater()
        notice = "Расчёт остановлен. Можно запустить его снова."
        self._shopping_notices[key] = notice
        if key == self._week.isoformat():
            # Restore the saved report immediately, just as when reopening the week.
            self.refresh()
        else:
            self.shoppingCalcChanged.emit()

    def shoppingCompleted(self, key, catalog, rows, error):
        job = self._shopping_jobs.get(key)
        if not job or job["catalog"] is not catalog:
            return
        self.applyProductOverrides(job, rows)
        fingerprint = job["fingerprint"]
        del self._shopping_jobs[key]
        catalog.deleteLater()
        plan = self._plans.get(key)
        prefs = self._plan_preferences.get(key)
        if key not in self._composed_weeks or plan is None or prefs is None or fingerprint != signature(plan, prefs):
            self.shoppingCalcChanged.emit()
            self.message.emit("Меню изменилось во время расчёта. Рассчитайте стоимость заново.")
            return
        total = money(sum(r["price"] for r in rows))
        self.rememberProductTitles(rows)
        savings = money(sum(r["regular"] - r["price"] for r in rows if r["priceKnown"]))
        unknown = sum(not row["priceKnown"] for row in rows)
        notice = error or (f"Цены найдены для {len(rows) - unknown} из {len(rows)} продуктов. Остальные оставлены без цены." if unknown else "")
        checked = self._shopping_reports.get(key, {}).get("checked", [])
        self._shopping_reports[key] = dict(signature=fingerprint, rows=rows, total=total,
                                           savings=savings, checked=checked, error=notice, priced=True)
        self._shopping_notices.pop(key, None)
        if key == self._week.isoformat():
            self._rows, self._total, self._savings = rows, total, savings
            self._shopping_ready = True
            self._shopping_error = notice
            self._checked = set(checked)
        self.saveShopping()
        self.changed.emit()
        self.shoppingChanged.emit()
        self.shoppingCalcChanged.emit()
        self.message.emit(week_label(date.fromisoformat(key)) + ": " + (notice or "Список покупок и стоимость рассчитаны."))

    def rememberProductTitles(self, rows):
        updated = False
        for row in rows:
            preference = self._product_preferences.get(normalized(row["name"]), {})
            if (preference.get("url") and row.get("referenceProductUrl") == preference["url"]
                    and row.get("referenceProductName") and preference.get("title") != row["referenceProductName"]):
                preference["title"] = row["referenceProductName"]
                updated = True
        if updated:
            self.settings.setValue("productPreferences", json.dumps(self._product_preferences, ensure_ascii=False))
            self.settings.sync()

    def saveShopping(self):
        self.settings.setValue("weeklyShopping", json.dumps(self._shopping_reports, ensure_ascii=False))
        self.settings.sync()

    @Property(float, notify=changed)
    def total(self):
        return self._total

    @Property(float, notify=changed)
    def savings(self):
        return self._savings

    @Property(int, notify=changed)
    def dishCount(self):
        return sum(1 for day in self._menu for dish in day if dish)

    @Property("QVariantList", notify=recipesChanged)
    def recipes(self):
        return self._custom_recipes[:]

    @Property("QVariantList", notify=recipeFiltersChanged)
    def recipeMealFilters(self):
        return self._recipe_filters[:]

    @Property("QVariantList", notify=recipeCollectionChanged)
    def filteredRecipes(self):
        categories = [0, 3, 1, 2]
        return [r for r in self.recipes if self._recipe_filters[categories.index(r["meal"])]]

    @Slot(int, bool)
    def setRecipeMealFilter(self, index, enabled):
        if not 0 <= index < 4:
            return
        self._recipe_filters[index] = enabled
        self.settings.setValue("recipeMealFilters", json.dumps(self._recipe_filters))
        self.settings.sync()
        self.recipeFiltersChanged.emit()

    @Property(int, notify=changed)
    def unpricedCount(self):
        return sum(not row.get("priceKnown", True) for row in self._rows)

    @Property(bool, notify=menuBuildChanged)
    def menuBuildBusy(self):
        return self._pending_build is not None

    @Property(str, notify=menuBuildChanged)
    def menuBuildStatus(self):
        return self._recipe_discovery.status if self.menuBuildBusy else ""

    @Property(str, notify=menuBuildChanged)
    def menuBuildError(self):
        return self._build_error

    @Property(QObject, constant=True)
    def recipeImporter(self):
        return self._recipe_importer

    @Property(QObject, constant=True)
    def recipeDiscovery(self):
        return self._recipe_discovery

    def importDiscoveredRecipe(self, draft):
        from .food_search import draft_rejection, source_key
        reason = draft_rejection(draft)
        if reason:
            raise ValueError(reason)
        if any(source_key(r.get("sourceUrl", "")) == source_key(draft["sourceUrl"]) for r in self.recipes):
            raise ValueError("Рецепт уже есть в коллекции")
        items = [dict(name=row["ingredientName"], amount=int(row["grams"]), unit=row["unit"])
                 for row in draft["ingredients"]]
        data = dict(title=draft["title"], meal=draft["meal"], minutes=draft["minutes"], kcal=draft["kcal"],
                    ingredientItems=items, steps="\n".join(f"{i}. {step}" for i, step in enumerate(draft["steps"], 1)),
                    sourceUrl=draft["sourceUrl"], sourceRating=draft["sourceRating"],
                    sourceRatingCount=draft["sourceRatingCount"], importNotice=draft.get("notice", ""))
        custom = self.customRecipe(data, "user_" + uuid4().hex)
        self._custom_recipes.append(custom)
        self.settings.setValue("customRecipes", json.dumps(self._custom_recipes, ensure_ascii=False))
        self.settings.sync()
        self.recipesChanged.emit()

    @staticmethod
    def catalogIngredients(items):
        names = {value[0].casefold(): key for key, value in PRODUCTS.items()}
        return {names[item["name"].casefold()]: item["amount"] for item in items
                if item["name"].casefold() in names}

    @Slot(str, result="QVariantMap")
    def recipeForEditing(self, recipe_id):
        dish = next((r for r in self.recipes if r["id"] == recipe_id), None)
        if not dish:
            return {}
        data = dict(dish)
        if not data.get("ingredientItems"):
            data["ingredientItems"] = [dict(name=PRODUCTS[key][0], amount=amount,
                                            unit="pcs" if PRODUCTS[key][2] == "шт." else "g")
                                       for key, amount in dish["ingredients"].items()]
        return data

    @Slot(str, str, int, int, int, str, str, str, result=bool)
    @Slot(str, str, int, int, int, str, str, str, int, result=bool)
    def editRecipe(self, recipe_id, title, meal, minutes, kcal, ingredients, steps, source_url, menu_days=1):
        dish = next((r for r in self.recipes if r["id"] == recipe_id), None)
        if dish is None:
            return False
        try:
            edited = self.customRecipe(dict(title=title, meal=meal, minutes=minutes, kcal=kcal,
                                           ingredientItems=json.loads(ingredients), steps=steps,
                                           sourceUrl=source_url, menuDays=menu_days), recipe_id)
        except (ValueError, TypeError, KeyError) as error:
            self.message.emit(str(error))
            return False
        edited["ingredients"] = self.catalogIngredients(edited["ingredientItems"])
        for field in ("sourceRating", "sourceRatingCount", "importNotice"):
            edited[field] = dish.get(field, "" if field == "importNotice" else 0)
        # Update in place so saved weekly menus retain the same recipe identity.
        dish.update(edited)
        self.settings.setValue("customRecipes", json.dumps(self._custom_recipes, ensure_ascii=False))
        self.settings.sync()
        checked = self._checked.copy()
        self.refresh()
        self._checked = checked
        self.recipesChanged.emit()
        self.shoppingChanged.emit()
        self.message.emit("Изменения рецепта сохранены.")
        return True

    @staticmethod
    def customRecipe(data, key):
        title = str(data["title"]).strip()
        ingredients = str(data.get("ingredientText", "")).strip()
        items = data.get("ingredientItems")
        if items is None and ingredients:
            # Migrate earlier recipes entered as "Ingredient — 100 г" lines.
            parsed = []
            lines = [line.strip() for line in ingredients.splitlines() if line.strip()]
            for line in lines:
                match = re.fullmatch(r"(.+?)\s*[—–-]\s*(\d+(?:[.,]\d+)?)\s*(г|шт\.?)", line)
                if match:
                    name, amount, unit = match.groups()
                    parsed.append(dict(name=name.strip(), amount=float(amount.replace(",", ".")), unit="g" if unit == "г" else "pcs"))
            items = parsed if len(parsed) == len(lines) else []
        if not isinstance(items, list):
            raise ValueError("Проверьте список ингредиентов.")
        normalised = []
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("Проверьте ингредиенты.")
            name = str(item.get("name", "")).strip()
            unit = item.get("unit")
            try:
                amount = Decimal(str(item.get("amount")))
            except InvalidOperation:
                raise ValueError("Проверьте количество ингредиентов.") from None
            if not name or unit not in ("g", "pcs") or not amount.is_finite() or amount <= 0 or amount > 1_000_000:
                raise ValueError("Укажите название, количество и единицу измерения ингредиента.")
            normalised.append(dict(name=name, amount=max(1, int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))), unit=unit))
        if normalised:
            ingredients = Backend.formatIngredients(normalised, 1)
        steps = str(data["steps"]).strip()
        meal, minutes, kcal = int(data["meal"]), int(data["minutes"]), int(data["kcal"])
        menu_days = int(data.get("menuDays", 1))
        if menu_days not in (1, 2):
            raise ValueError("Выберите длительность блюда: 1 или 2 дня.")
        if not title or not ingredients:
            raise ValueError("Укажите название блюда и хотя бы один ингредиент с количеством.")
        if meal not in (0, 1, 2, 3) or not 1 <= minutes <= 1440 or not 1 <= kcal <= 10000:
            raise ValueError("Проверьте приём пищи, время приготовления и калорийность.")
        return dict(id=key, title=title, meal=meal, minutes=minutes, kcal=kcal,
                    menuDays=menu_days,
                    ingredientText=ingredients, ingredientItems=normalised,
                    ingredients=Backend.catalogIngredients(normalised), steps=steps, custom=True,
                    sourceUrl=str(data.get("sourceUrl", "")),
                    sourceRating=float(data.get("sourceRating", 0)),
                    sourceRatingCount=int(data.get("sourceRatingCount", 0)),
                    importNotice=str(data.get("importNotice", "")))

    @staticmethod
    def formatIngredients(items, people):
        lines = []
        for item in items:
            amount = str(max(1, int((Decimal(str(item["amount"])) * people).quantize(Decimal("1"), rounding=ROUND_HALF_UP))))
            unit = "г" if item["unit"] == "g" else "шт."
            lines.append(f"{item['name']} — {amount} {unit}")
        return "\n".join(lines)

    @Slot(str, int, int, int, str, str, str, result=bool)
    @Slot(str, int, int, int, str, str, str, int, result=bool)
    @Slot(str, int, int, int, str, str, str, int, bool, result=bool)
    def addRecipe(self, title, meal, minutes, kcal, ingredients, steps, source_url="", menu_days=1, for_menu=False):
        try:
            try:
                items = json.loads(ingredients)
            except ValueError:
                items = None
            custom = self.customRecipe(dict(title=title, meal=meal, minutes=minutes, kcal=kcal,
                                           ingredientText=ingredients if items is None else "", ingredientItems=items,
                                           steps=steps, sourceUrl=source_url, menuDays=menu_days), "user_" + uuid4().hex)
            request = self._manual_meal if for_menu else None
            if for_menu:
                if not request or request["week"] not in self._composed_weeks:
                    raise ValueError("Меню для этого приёма пищи уже сброшено.")
                if self.placementCells(request["week"], request["day"], request["slot"], custom) is None:
                    raise ValueError("Для блюда на два дня нужен обед или ужин следующего дня. Выберите приготовление на один день.")
        except (ValueError, TypeError) as error:
            self.message.emit(str(error))
            return False
        self._custom_recipes.append(custom)
        self.settings.setValue("customRecipes", json.dumps(self._custom_recipes, ensure_ascii=False))
        self.settings.sync()
        self.recipesChanged.emit()
        if request:
            self.placeMealRecipe(request["week"], request["day"], request["slot"], custom)
            self._manual_meal = None
            self.mealEditChanged.emit()
        self.message.emit("Рецепт добавлен в коллекцию.")
        return True

    @Property("QVariantMap", notify=ratingsChanged)
    def recipeRatings(self):
        return self._ratings.copy()

    @Slot(str, int)
    def rateRecipe(self, recipe_id, value):
        if recipe_id not in {r["id"] for r in self.recipes} or value not in (-1, 1):
            return
        if self._ratings.get(recipe_id) == value:
            self._ratings.pop(recipe_id)
        else:
            self._ratings[recipe_id] = value
        self.settings.setValue("recipeRatings", json.dumps(self._ratings))
        self.settings.sync()
        self.ratingsChanged.emit()

    def refresh(self, mark_composed=False):
        key = self._week.isoformat()
        self._plans[key] = self._menu
        self._plan_preferences.setdefault(key, self._prefs.copy())
        if mark_composed:
            self._composed_weeks.add(self._week.isoformat())
            self._cleared_weeks.discard(key)
        self.savePlans()
        prefs = self.planPreferences
        if key in self._confirmed_menus and not self.menuConfirmed:
            del self._confirmed_menus[key]
            self.saveConfirmations()
            self._shopping_notices.pop(key, None)
        job = self._shopping_jobs.get(key)
        if job:
            if self.currentWeekHasMenu and job["fingerprint"] == signature(self._menu, prefs):
                # Opening the weekly tab again must not interrupt its calculation.
                self._rows = job["rows"]
                self._total, self._savings = 0, 0
                self._shopping_ready = False
                self._shopping_error = ""
                self._checked = set(self._shopping_reports.get(key, {}).get("checked", []))
                self.changed.emit()
                self.shoppingChanged.emit()
                self.shoppingCalcChanged.emit()
                return
            self.cancelShopping(key)
            self._shopping_notices.pop(key, None)
        report = self._shopping_reports.get(key, {})
        if isinstance(report, dict) and remove_ignored_products(report):
            self.saveShopping()
        valid = (self.menuConfirmed and isinstance(report, dict)
                 and report.get("signature") == signature(self._menu, prefs))
        self._shopping_ready = bool(valid and report.get("priced", True))
        self._rows = report.get("rows", []) if valid else []
        self._total = report.get("total", 0) if valid else 0
        self._savings = report.get("savings", 0) if valid else 0
        self._shopping_error = self._shopping_notices.get(key, report.get("error", "") if valid else "")
        self._checked = set(report.get("checked", [])) if valid else set()
        if not valid and key in self._shopping_reports:
            del self._shopping_reports[key]
            self.saveShopping()
        self.changed.emit()
        self.shoppingChanged.emit()
        self.shoppingCalcChanged.emit()
        QTimer.singleShot(0, lambda selected_key=key: self.restoreRejectedProductPrices(selected_key))

    @Slot()
    def generateMenu(self):
        self.buildWeek(self._week.isoformat(), json.dumps(self._schedule))

    @Slot()
    def resetCurrentWeek(self):
        key = self._week.isoformat()
        self.resetMealHistory(key)
        self._composed_weeks.discard(key)
        self._cleared_weeks.add(key)
        self._menu = [[None] * 4 for _ in range(7)]
        self._schedule = [[False] * 4 for _ in range(7)]
        self._plan_preferences[key] = self._prefs.copy()
        self.refresh()
        self.message.emit("Меню выбранной недели сброшено.")

    @Slot(int, int)
    def replaceMeal(self, day, meal):
        self.requestMealRecipe(day, meal)

    @Slot(int, int, bool)
    def setMealEnabled(self, day, meal, enabled):
        if enabled:
            self.requestMealRecipe(day, meal)
        else:
            self.removeMeal(day, meal)

    @Slot(int)
    def shiftWeek(self, direction):
        self.selectWeek((self._week + timedelta(weeks=direction)).isoformat(), False)

    @Slot()
    def openCurrentWeek(self):
        self.selectWeek(date.today().isoformat(), False)

    def defaultShoppingWeek(self, today):
        current = week_start(today)
        if today.weekday() not in (2, 3, 4):
            return current
        upcoming = current + timedelta(weeks=1)
        key = upcoming.isoformat()
        report = self._shopping_reports.get(key)
        plan = self._plans.get(key)
        prefs = self._plan_preferences.get(key)
        if (key in self._composed_weeks and plan is not None and prefs is not None
                and isinstance(report, dict) and report.get("rows")
                and report.get("signature") == signature(plan, prefs)):
            return upcoming
        return current

    @Slot()
    def openShoppingWeek(self):
        self.selectWeek(self.defaultShoppingWeek(date.today()).isoformat(), False)

    @Slot(str, bool, result=bool)
    def selectWeek(self, selected_date, rebuild):
        if rebuild:
            return self.buildWeek(selected_date, json.dumps(self.scheduleForWeek(selected_date)))
        try:
            start = week_start(date.fromisoformat(selected_date))
            key = start.isoformat()
            existing = self._plans.get(key) if key in self._composed_weeks else None
            schedule = ([[dish is not None for dish in day] for day in existing]
                        if existing is not None else default_schedule())
            if existing is not None:
                menu = existing
            else:
                schedule = [[False] * 4 for _ in range(7)]
                menu = [[None] * 4 for _ in range(7)]
        except ValueError as error:
            self.message.emit(str(error))
            return False
        self._week, self._schedule, self._menu = start, schedule, menu
        if rebuild or existing is None:
            self._plan_preferences[start.isoformat()] = self._prefs.copy()
        self.refresh(mark_composed=rebuild)
        return True

    @Slot(str, result="QVariantList")
    def scheduleForWeek(self, selected_date):
        start = week_start(date.fromisoformat(selected_date))
        existing = self._plans.get(start.isoformat()) if start.isoformat() in self._composed_weeks else None
        return ([[dish is not None for dish in day] for day in existing]
                if existing is not None else default_schedule())

    @Slot(str, str, result=bool)
    @Slot(str, str, str, result=bool)
    def buildWeek(self, selected_date, schedule_json, unrated_counts=None):
        if self.menuBuildBusy:
            return False
        self._build_error = ""
        try:
            start = week_start(date.fromisoformat(selected_date))
            schedule = validate_schedule(json.loads(schedule_json))
            if not any(any(day) for day in schedule):
                raise ValueError("Выберите хотя бы один приём пищи.")
            values = json.loads(unrated_counts) if isinstance(unrated_counts, str) else unrated_counts
            quota = validate_quotas(schedule, values)
        except (ValueError, TypeError) as error:
            self._build_error = str(error)
            self.menuBuildChanged.emit()
            self.message.emit(str(error))
            return False
        if start.isoformat() in self._composed_weeks:
            self._build_error = "Для этой недели меню уже составлено. Сначала сбросьте его."
            self.menuBuildChanged.emit()
            return False
        self._pending_build = dict(start=start, schedule=schedule, preferences=self._prefs.copy(),
                                   unrated_counts=quota,
                                   seed=random.randrange(2 ** 31))
        self.menuBuildChanged.emit()
        self.continueMenuBuild()
        return True

    def continueMenuBuild(self):
        pending = self._pending_build
        if pending is None:
            return
        try:
            menu, missing, details = compose_week(pending["schedule"], self.recipes,
                                                  pending["unrated_counts"],
                                                  self._ratings, pending["seed"])
        except ValueError as error:
            self.failMenuBuild(str(error))
            return
        if missing:
            slot = max(missing, key=missing.get)
            self._build_missing_before = sum(missing.values())
            # Two additional unrated recipes remain available for replacements.
            self._recipe_discovery.startForMeal([0, 3, 1, 2][slot], missing[slot] + 2)
            return
        self._week, self._schedule, self._menu = pending["start"], pending["schedule"], menu
        self.resetMealHistory(self._week.isoformat())
        self._plan_preferences[self._week.isoformat()] = pending["preferences"]
        self.settings.setValue("schedule", json.dumps(self._schedule))
        self._pending_build = None
        self.refresh(mark_composed=True)
        self.menuBuildChanged.emit()
        self.menuBuilt.emit()

    def discoveryCompleted(self, status):
        if self._pending_build is None:
            return
        pending = self._pending_build
        try:
            _, missing, _ = compose_week(pending["schedule"], self.recipes,
                                         pending["unrated_counts"],
                                         self._ratings, pending["seed"])
        except ValueError as error:
            self.failMenuBuild(str(error))
            return
        if missing and sum(missing.values()) >= self._build_missing_before:
            self.failMenuBuild("Не удалось найти достаточно подходящих рецептов. " + status
                               + " Найденные рецепты сохранены. Можно добавить свои и повторить подбор.")
            return
        self.continueMenuBuild()

    def failMenuBuild(self, message):
        self._pending_build = None
        self._build_error = message
        self.menuBuildChanged.emit()

    @Slot()
    def cancelMenuBuild(self):
        if self._pending_build is not None:
            self._pending_build = None
            self._recipe_discovery.cancel()
            self.menuBuildChanged.emit()

    @Slot()
    def clearMenuBuildError(self):
        self._build_error = ""
        self.menuBuildChanged.emit()

    @Slot(int, int, str)
    def savePreferences(self, people, budget, country):
        try:
            if country not in self.countryNames:
                raise ValueError("Выберите страну из списка.")
            prefs = validate_preferences(dict(people=people, budget=budget, country=country), self._countries)
        except (ValueError, TypeError) as error:
            self.message.emit(str(error))
            return
        self._prefs = prefs
        self.settings.setValue("preferences", json.dumps(prefs, ensure_ascii=False))
        self.settings.sync()
        self.preferencesChanged.emit()
        self.message.emit("Изменения сохранены.")

    @Slot(str, bool)
    def checkProduct(self, key, checked):
        if not any(row["id"] == key for row in self._rows):
            return
        if checked:
            self._checked.add(key)
        else:
            self._checked.discard(key)
        report = self._shopping_reports.get(self._week.isoformat())
        if report and self.menuConfirmed:
            report["checked"] = sorted(self._checked)
            self.saveShopping()
        self.shoppingChanged.emit()

    @Slot(str, result=str)
    @Slot(str, int, result=str)
    def ingredientsText(self, recipe_id, portions=1):
        portions = max(1, min(1000, int(portions)))
        dish = next((r for r in self.recipes if r["id"] == recipe_id), None)
        if not dish:
            return ""
        if dish.get("custom"):
            text = (self.formatIngredients(dish["ingredientItems"], portions)
                    if dish.get("ingredientItems") else dish["ingredientText"])
            if not dish.get("ingredientItems") and portions != 1:
                def scale_quantity(match):
                    amount = Decimal(match[1].replace(",", ".")) * portions
                    return str(int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))) + match[2]
                text = re.sub(r"(\d+(?:[.,]\d+)?)(\s*(?:г|мл|шт\.?)\s*)$", scale_quantity, text, flags=re.M)
            return "\n".join("• " + line.strip().removeprefix("•").strip()
                             for line in text.splitlines() if line.strip())
        return "\n".join(f"• {PRODUCTS[p][0]} — {amount * portions} {PRODUCTS[p][2]}"
                         for p, amount in dish["ingredients"].items())
