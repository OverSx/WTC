"""Bounded, cancellable Food.ru discovery. Network work stays off the UI thread."""
from collections import deque
from itertools import zip_longest

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from .food_loader import FoodRecipeLoader
from .recipe_rules import is_light_dinner
from .food_search import (DEFAULT_QUERIES, MIN_RATING, draft_rejection, fish_rejection,
                          parse_search_page, search_url, source_key, validate_search_url)


class FoodSearchLoader(FoodRecipeLoader):
    MAX_BYTES = 8_000_000

    def validateUrl(self, url):
        return validate_search_url(url)

    def parseDocument(self, document, url):
        return parse_search_page(document, url)


class FoodDiscovery(QObject):
    changed = Signal()
    completed = Signal(str)
    MAX_CHECKS = 120

    def __init__(self, backend):
        super().__init__(backend)
        self._backend = backend
        self._search = FoodSearchLoader(self)
        self._recipe = FoodRecipeLoader(self)
        self._search.loaded.connect(self.searchLoaded)
        self._search.failed.connect(self.failed)
        self._recipe.loaded.connect(self.recipeLoaded)
        self._recipe.failed.connect(self.recipeFailed)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(650)
        self._timer.timeout.connect(self.advance)
        self._busy = False
        self._status = ""
        self._results = []
        self._imported = 0
        self._checked = 0
        self._skipped = 0
        self._pages = deque()
        self._pending = deque()
        self._seen = set()
        self._current = {}

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(int, notify=changed)
    def importedCount(self):
        return self._imported

    @Property(int, notify=changed)
    def checkedCount(self):
        return self._checked

    @Property(int, notify=changed)
    def skippedCount(self):
        return self._skipped

    @property
    def requestedCount(self):
        return self._limit

    @Property("QVariantList", notify=changed)
    def results(self):
        return self._results[:]

    @Slot(str, int)
    def start(self, query, limit):
        self._start(query, limit)

    def startForMeal(self, meal, limit):
        self._start("", limit, meal)

    def _start(self, query, limit, meal=None):
        if self._busy:
            return
        self._target_meal = meal
        self._limit = max(1, min(30, limit))
        self._imported = self._checked = self._skipped = 0
        self._results = []
        self._pending.clear()
        self._seen = set()
        topics = {0: ("завтрак", "омлет", "сырники"),
                  3: ("бранч", "бутерброды", "завтрак"),
                  1: ("обед", "курица", "суп"),
                  2: ("овощной салат", "салат с творогом", "творог")}
        queries = ([query.strip()[:120]] if query.strip()
                   else list(topics[meal] if meal is not None else DEFAULT_QUERIES))
        self._prefetch = len(queries)
        self._groups = []
        self._pages = deque((value, page) for page in range(1, 4) for value in queries)
        self._busy = True
        self._status = "Ищем рецепты на Food.ru…"
        self.changed.emit()
        self.advance()

    def existing(self, url):
        key = source_key(url)
        return bool(key) and any(source_key(r.get("sourceUrl", "")) == key for r in self._backend.recipes)

    def log(self, title, detail, url, imported=False):
        self._results.append(dict(title=title, detail=detail, url=url, imported=imported))
        if len(self._results) > 180:
            self._results.pop(0)

    def advance(self):
        if not self._busy:
            return
        if self._imported >= self._limit or self._checked >= self.MAX_CHECKS:
            self.finish()
            return
        while self._pending and self._prefetch == 0:
            item = self._pending.popleft()
            if self.existing(item["url"]):
                self._skipped += 1
                self.log(item["title"], "Уже есть в коллекции", item["url"])
                continue
            self._current = item
            self._checked += 1
            self._status = "Проверяем: " + item["title"]
            self.changed.emit()
            self._recipe.load(item["url"])
            return
        if self._pages:
            query, page = self._pages.popleft()
            self._active_query = query
            self._status = f"Поиск «{query}» · страница {page}"
            self.changed.emit()
            self._search.load(search_url(query, page, self._target_meal))
        else:
            self.finish()

    def searchLoaded(self, data):
        if not self._busy:
            return
        ready = []
        for item in data["recipes"]:
            key = source_key(item["url"])
            if key in self._seen:
                continue
            self._seen.add(key)
            if item["rating"] < MIN_RATING or not item["votes"]:
                self._skipped += 1
                continue
            reason = fish_rejection(item["ingredients"])
            if not reason and self._target_meal == 2 and not is_light_dinner(item):
                reason = "Не подходит для лёгкого ужина"
            if reason:
                self._skipped += 1
                self.log(item["title"], reason, item["url"])
                continue
            ready.append(item)
        if self._prefetch:
            self._groups.append(ready)
            self._prefetch -= 1
            if self._prefetch == 0:
                # Mix the starter topics instead of importing only breakfasts.
                self._pending.extend(item for group in zip_longest(*self._groups)
                                     for item in group if item is not None)
        else:
            self._pending.extend(ready)
        # No extra pages for a query whose search results have ended.
        if not data["hasMore"]:
            self._pages = deque((q, p) for q, p in self._pages
                                if q != self._active_query)
        self.changed.emit()
        self._timer.start()

    def recipeLoaded(self, draft):
        if not self._busy:
            return
        reason = draft_rejection(draft)
        if not reason and self._target_meal == 2 and not is_light_dinner(draft):
            reason = "Не подходит для лёгкого ужина: состав или калорийность"
        if not reason and self.existing(draft["sourceUrl"]):
            reason = "Уже есть в коллекции"
        if not reason:
            try:
                # The search is filtered by Food.ru's meal category. A recipe
                # tagged for both lunch and dinner can fill the requested meal.
                if self._target_meal is not None:
                    draft["meal"] = self._target_meal
                self._backend.importDiscoveredRecipe(draft)
            except (ValueError, TypeError, KeyError) as error:
                reason = "Не удалось сохранить: " + str(error)
        if reason:
            self._skipped += 1
            self.log(draft["title"], reason, draft["sourceUrl"])
        else:
            self._imported += 1
            self.log(draft["title"], f"Добавлен · {draft['sourceRating']:g} ★ · оценок: {draft['sourceRatingCount']}",
                     draft["sourceUrl"], True)
        self.changed.emit()
        self._timer.start()

    def failed(self, message):
        if self._busy:
            # Stop on network/site errors rather than retrying a blocked service.
            self.finish("Поиск остановлен: " + message)

    def recipeFailed(self, message):
        if not self._busy:
            return
        if message.startswith(("Не удалось прочитать", "Не удалось разобрать", "Рецепт не найден")):
            self._skipped += 1
            self.log(self._current["title"], message, self._current["url"])
            self.changed.emit()
            self._timer.start()
        else:
            self.failed(message)

    def finish(self, prefix=""):
        self._busy = False
        self._timer.stop()
        summary = f"Добавлено рецептов: {self._imported} из {self._limit}."
        if self._imported < self._limit and not prefix:
            summary += " Не все рецепты подошли по составу, оценкам или полноте данных."
        self._status = (prefix + " " if prefix else "") + summary
        self.changed.emit()
        self.completed.emit(self._status)

    @Slot()
    def cancel(self):
        if not self._busy:
            return
        self._busy = False
        self._timer.stop()
        self._search.cancel()
        self._recipe.cancel()
        self._status = f"Поиск остановлен. Добавлено рецептов: {self._imported}."
        self.changed.emit()
