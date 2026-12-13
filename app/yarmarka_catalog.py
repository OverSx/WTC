"""Optional promotion-only pass using the existing cancellable worker transport."""
import json
from urllib.parse import parse_qs, urlsplit

from .tergi import TergiCatalog
from .yarmarka import PAGE_URL, compare_promotions, search_url
from .shopping import is_fixed_egg
from .noste import chicken_cut
from .product_matching import normalized, is_ham


class YarmarkaCatalog(TergiCatalog):
    def start(self, rows, stores, preferences=None):
        self.cancel()
        self._rows, self._stores = rows, stores
        self._preferences = preferences or {}
        self._index, self._improved, self._unavailable = -1, 0, 0
        self._discount_cache = {}
        self._failed_queries = set()
        self.busy, self.progress = True, 0
        self.status = "Сверяю акции Yarmarka…"
        self._next()

    def _next(self):
        if not self.busy:
            return
        self._index += 1
        self.progress = self._index / max(1, len(self._rows))
        if self._index >= len(self._rows):
            self._finish("")
            return
        row = self._rows[self._index]
        self.status = f"Yarmarka · {row['name']} · {self._index + 1} из {len(self._rows)}"
        self.changed.emit()
        # Preserve the user's dedicated chicken supplier and existing prices.
        if is_fixed_egg(row["name"]) or (chicken_cut(row["name"]) is not None and not is_ham(row["name"])):
            self._schedule_next()
            return
        self._query = search_url(row["name"])
        if self._query in self._failed_queries:
            self._timeout()
        elif self._query in self._discount_cache:
            self._apply_discounts()
        else:
            self._visited, self._pending, self._discounts = set(), [self._query], {}
            self._next_page()

    def _next_page(self):
        if not self._pending:
            self._discount_cache[self._query] = list(self._discounts.values())
            self._apply_discounts()
            return
        url = self._pending.pop(0)
        self._visited.add(url)
        if len(self._visited) > 100:
            self._timeout()
            return
        self._navigate(url, "yarmarka")

    def _read(self, value, token):
        if not self.busy or token != self._token:
            return
        self._deadline.stop()
        try:
            data = json.loads(value)
            if not data.get("ready") or not isinstance(data.get("products"), list):
                raise ValueError("Unexpected promotion page")
        except (ValueError, TypeError, AttributeError):
            self._timeout()
            return
        for item in data["products"]:
            if isinstance(item, dict) and item.get("url"):
                self._discounts[item["url"]] = item
        for url in data.get("pages", []):
            if (isinstance(url, str) and PAGE_URL.fullmatch(url)
                    and parse_qs(urlsplit(url).query) == parse_qs(urlsplit(self._query).query)
                    and url not in self._visited and url not in self._pending):
                self._pending.append(url)
        self._next_page()

    def _apply_discounts(self):
        row = self._rows[self._index]
        self._improved += compare_promotions(row, self._discount_cache[self._query], self._stores,
                                            preference=self._preferences.get(normalized(row["name"])))
        self._schedule_next()

    def _timeout(self):
        if not self.busy:
            return
        self._deadline.stop()
        self._token += 1
        if self._process:
            self._process.kill()
            self._process = None
        self._unavailable += 1
        self._failed_queries.add(self._query)
        self._rows[self._index]["yarmarkaCheck"] = "unavailable"
        self._schedule_next()

    def _finish(self, error):
        self._deadline.stop()
        self._token += 1
        self.busy, self.progress = False, 1
        self.status = f"Сверка Yarmarka завершена. Выгоднее: {self._improved}."
        if self._unavailable:
            self.status += f" Не удалось сверить: {self._unavailable}; прежние цены сохранены."
        self.changed.emit()
        self.completed.emit(self._rows, self.status)
