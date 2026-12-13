"""Read public, rendered Tergi catalog pages without private API dependencies."""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

from PySide6.QtCore import QDir, QObject, QProcess, QProcessEnvironment, QTemporaryFile, QTimer, Signal

from .shopping import apply_products, product_score, apply_fixed_eggs
from .product_matching import normalized, product_pack, search_queries, is_ham
from .noste import CATALOG_URL, PRICES_PER_KG_CONFIRMED, apply_noste, chicken_cut, parse_products

SEARCH_SCRIPT = """JSON.stringify({ready: !!document.querySelector('h1') &&
 !document.querySelector('[aria-busy="true"]'),
 hasMore: !!document.querySelector('a[href*="page=2"]'),
 products: Array.from(document.querySelectorAll('.pcard')).map(card => ({
 title: card.querySelector('.pcard-name')?.innerText.trim() || '',
 url: card.querySelector('.pcard-name')?.href || '',
 packText: card.querySelector('.pcard-size')?.innerText.trim() || ''})).filter(p => p.title && p.url)})"""
PRODUCT_SCRIPT = """JSON.stringify({title: document.querySelector('h1')?.innerText || '',
 packText: document.querySelector('h1.p-title + .p-meta .badge-neutral')?.innerText || '',
 url: location.href, offers: Array.from(document.querySelectorAll('.price-row')).map(r => ({
 store: r.querySelector('.who')?.getAttribute('title') || '',
 values: r.querySelector('.val')?.innerText || '',
 available: !/არ არის მარაგში|out of stock|нет в наличии/i.test(r.innerText)
 }))})"""


class TergiCatalog(QObject):
    changed = Signal()
    completed = Signal(object, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.busy = False
        self.status = ""
        self.progress = 0
        self._process = None
        self._token = 0
        self._deadline = QTimer(self)
        self._deadline.setSingleShot(True)
        self._deadline.timeout.connect(self._timeout)
        self._cache = {}
        self._noste_products = None
        self._noste_error = ""
        self._discount_catalog = None

    def start(self, rows, stores, preferences=None):
        self.cancel()
        self._noste_products = None
        self._noste_error = ""
        self._rows, self._stores = rows, stores
        self._preferences = preferences or {}
        self._index = -1
        self._failures = 0
        self._engine_failed = False
        self.busy, self.progress = True, 0
        self.status = "Ищу предложения магазинов…"
        self.changed.emit()
        self._next()

    def cancel(self):
        discounts = self._discount_catalog
        self._discount_catalog = None
        if discounts:
            discounts.cancel()
            discounts.deleteLater()
        self._token += 1
        self._deadline.stop()
        if self._process:
            self._process.kill()
            self._process = None
        self.busy = False
        self.changed.emit()

    def _next(self):
        if not self.busy:
            return
        self._index += 1
        self.progress = .5 * self._index / max(1, len(self._rows))
        if self._index >= len(self._rows):
            self._finish("Некоторые страницы Tergi не удалось загрузить." if self._failures else "")
            return
        self._products = []
        self._candidates = []
        self._seen_urls = set()
        self._pack_rejected = False
        row = self._rows[self._index]
        self._preference = self._preferences.get(normalized(row["name"]), {})
        if self._preference.get("url"):
            if row.get("referenceProductUrl") != self._preference["url"]:
                row["referenceProductName"] = self._preference.get("title", "")
                row["referenceProductUrl"] = self._preference["url"]
        self.status = f"{row['name']} · {self._index + 1} из {len(self._rows)}"
        self.changed.emit()
        if apply_fixed_eggs(row):
            self._schedule_next()
            return
        if "Noste" in self._stores and chicken_cut(row["name"]) is not None and not is_ham(row["name"]):
            if self._noste_products is None:
                self._navigate(CATALOG_URL, "noste")
            else:
                self._apply_noste()
            return
        if self._preference.get("url"):
            self._navigate(self._preference["url"], "product")
            return
        self._queries = search_queries(row["name"])
        self._query_index, self._page_number = 0, 1
        self._search_page()

    def _apply_noste(self):
        apply_noste(self._rows[self._index], self._noste_products or [], self._noste_error,
                    self._preference, prices_per_kg=PRICES_PER_KG_CONFIRMED)
        self._schedule_next()

    def _search_page(self):
        query = dict(section="grocery", lang="ru", q=self._queries[self._query_index])
        if self._page_number > 1:
            query["page"] = self._page_number
        self._navigate("https://tergi.app/catalog?" + urlencode(query), "search")

    def _navigate(self, url, kind):
        self._token += 1
        self._kind = kind
        self._deadline.start(35000)
        # Isolate Chromium from the main Qt Quick process: a driver/engine
        # failure must leave recipes and the unpriced shopping list usable.
        token = self._token
        process = QProcess(self)
        self._process = process
        process.setWorkingDirectory(str(Path(__file__).resolve().parent.parent))
        process.setProgram(sys.executable)
        if kind == "product":
            url = url.split("?")[0] + "?lang=ru"
        if getattr(sys, "frozen", False):
            # Windowed EXEs have no stdout. Keep the private result file alive
            # until the QProcess is destroyed, which also removes it from disk.
            result_file = QTemporaryFile(QDir.tempPath() + "/wtc-worker-XXXXXX.json", process)
            if not result_file.open():
                process.deleteLater()
                self._timeout()
                return
            result_file.close()
            process._result_file = result_file
            environment = QProcessEnvironment.systemEnvironment()
            environment.insert("WTC_WORKER_RESULT", result_file.fileName())
            process.setProcessEnvironment(environment)
            process.setArguments(["--wtc-worker", "yarmarka", url] if kind == "yarmarka" else
                                 ["--wtc-worker", "noste"] if kind == "noste" else
                                 ["--wtc-worker", "tergi", kind, url])
        else:
            process.setArguments(["-m", "app.yarmarka_worker", url] if kind == "yarmarka" else
                                 ["-m", "app.noste_worker"] if kind == "noste" else
                                 ["-m", "app.tergi_worker", kind, url])
        process.finished.connect(lambda code, status: self._worker_finished(process, token, code))
        process.errorOccurred.connect(lambda error: self._worker_error(token, error))
        process.start()

    def _worker_error(self, token, error):
        if token == self._token and error == QProcess.ProcessError.FailedToStart:
            self._timeout()

    def _worker_finished(self, process, token, code):
        output = bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace")
        result_file = getattr(process, "_result_file", None)
        if result_file is not None:
            try:
                output = Path(result_file.fileName()).read_text(encoding="utf-8")
            except OSError:
                output = ""
        process.deleteLater()
        if not self.busy or token != self._token:
            return
        self._process = None
        if code != 0:
            if process.exitStatus() == QProcess.ExitStatus.CrashExit and self._kind != "noste":
                self._engine_failed = True
            self._timeout()
            return
        payload = next((line[7:] for line in reversed(output.splitlines()) if line.startswith("RESULT:")), "")
        if not payload:
            self._timeout()
        else:
            self._read(payload, token)

    def _read(self, value, token):
        if not self.busy or token != self._token:
            return
        try:
            data = json.loads(value or "{}")
        except (ValueError, TypeError):
            return
        if self._kind == "noste":
            self._deadline.stop()
            self._noste_products = parse_products(data.get("products", []))
            if not self._noste_products:
                self._noste_error = "Не удалось прочитать цены каталога Noste."
            self._apply_noste()
        elif self._kind == "search":
            self._deadline.stop()
            row = self._rows[self._index]
            unique = {p["url"]: p for p in data.get("products", [])
                      if re.fullmatch(r"https://tergi\.app/product/\d+", p.get("url", "")) and p.get("title")}
            matches = [p for p in unique.values() if p["url"] not in self._seen_urls
                       and product_score(row["name"], p["title"]) > 0]
            self._pack_rejected |= any(product_pack(p) is None for p in matches)
            self._candidates = sorted((p for p in matches if product_pack(p) is not None),
                                      key=lambda p: product_score(row["name"], p["title"]), reverse=True)[:6]
            self._has_more = bool(data.get("hasMore"))
            self._next_product()
        elif data.get("offers") and data.get("title"):
            self._deadline.stop()
            offers = []
            for offer in data["offers"]:
                prices = re.findall(r"(\d+(?:[.,]\d+)?)\s*₾", offer["values"])
                if prices:
                    offers.append(dict(store=offer["store"], price=float(prices[0].replace(",", ".")),
                                       regular=float(prices[1].replace(",", ".")) if len(prices) > 1 else 0,
                                       available=offer["available"]))
            canonical_url = data["url"].split("?")[0]
            product = dict(title=data["title"], url=canonical_url, packText=data.get("packText", ""), offers=offers,
                           checkedAt=datetime.now(timezone.utc).isoformat())
            if self._preference.get("url") == canonical_url:
                self._rows[self._index].update(referenceProductName=product["title"], referenceProductUrl=canonical_url)
                self._preference["title"] = product["title"]
            self._cache[canonical_url] = product
            self._products.append(product)
            self._next_product()
        else:
            self._timeout()

    def _next_product(self):
        while self._candidates:
            candidate = self._candidates.pop(0)
            self._seen_urls.add(candidate["url"])
            cached = self._cache.get(candidate["url"])
            if cached and (datetime.now(timezone.utc) - datetime.fromisoformat(cached["checkedAt"])).total_seconds() < 3600:
                self._products.append(cached)
                continue
            self._navigate(candidate["url"], "product")
            return
        row = self._rows[self._index]
        apply_products(row, self._products, self._stores, self._preference)
        if not row["priceKnown"] and not self._preference:
            if self._page_number == 1 and self._has_more:
                self._page_number = 2
                self._search_page()
                return
            if self._query_index + 1 < len(self._queries):
                self._query_index += 1
                self._page_number = 1
                self._search_page()
                return
            if self._pack_rejected and not self._products:
                row["status"] = "Товары найдены, но вес упаковки неоднозначен. Укажите товар и размер упаковки."
        elif not row["priceKnown"] and self._preference:
            row["status"] = "У выбранного товара нет подходящей цены или упаковки. Можно заменить ссылку."
        self._schedule_next()

    def _schedule_next(self):
        token = self._token
        QTimer.singleShot(350, lambda: self._next() if self.busy and self._token == token else None)

    def _timeout(self):
        if not self.busy:
            return
        self._deadline.stop()
        self._token += 1
        if self._process:
            self._process.kill()
            self._process = None
        if self._kind == "noste":
            self._noste_products = []
            self._noste_error = "Не удалось загрузить каталог Noste. Повторите расчёт позже."
            self._apply_noste()
            return
        self._failures += 1
        if self._kind == "product":
            self._next_product()
        else:
            self._rows[self._index]["status"] = "Не удалось загрузить каталог Tergi"
            if self._failures >= 3:
                self._finish("Tergi недоступен. Список ингредиентов сохранён; повторите расчёт позже.")
            else:
                self._schedule_next()

    def _finish(self, error):
        self._deadline.stop()
        self._token += 1
        if self._engine_failed:
            error = "Не удалось запустить веб-движок каталога Tergi. Ингредиенты сохранены без недостающих цен."
        # Even an early Tergi failure must not prevent the second source or eggs.
        for row in self._rows:
            apply_fixed_eggs(row)
        from .yarmarka_catalog import YarmarkaCatalog
        discounts = YarmarkaCatalog(self)
        self._discount_catalog = discounts
        self.progress = .5
        def changed():
            if self.busy and self._discount_catalog is discounts:
                self.progress = .5 + .5 * discounts.progress
                self.status = discounts.status
                self.changed.emit()
        def completed(rows, notice):
            if not self.busy or self._discount_catalog is not discounts:
                return
            self._discount_catalog = None
            discounts.deleteLater()
            self.busy, self.progress = False, 1
            self.status = notice or "Расчёт завершён"
            self.changed.emit()
            self.completed.emit(rows, " ".join(s for s in (error, notice) if s))
        discounts.changed.connect(changed)
        discounts.completed.connect(completed)
        discounts.start(self._rows, self._stores, self._preferences)
        self.changed.emit()
