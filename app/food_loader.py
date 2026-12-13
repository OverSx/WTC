"""Asynchronous Qt transport for the Food.ru draft importer."""
from urllib.parse import unquote, urlsplit
from urllib.request import getproxies, proxy_bypass

from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply, QNetworkProxy

from .food_import import parse_food_page, recipe_url


class FoodRecipeLoader(QObject):
    busyChanged = Signal()
    loaded = Signal("QVariantMap")
    failed = Signal(str)
    MAX_BYTES = 5_000_000

    def __init__(self, parent=None):
        super().__init__(parent)
        self._manager = QNetworkAccessManager(self)
        # QNetworkAccessManager does not automatically honour HTTPS_PROXY.
        # Keep its normal system configuration when no supported proxy is set.
        proxies = getproxies()
        if not proxy_bypass("food.ru"):
            try:
                proxy = urlsplit(proxies.get("https") or proxies.get("http") or "")
                if proxy.hostname and proxy.scheme in ("http", "socks5"):
                    kind = QNetworkProxy.ProxyType.Socks5Proxy if proxy.scheme == "socks5" else QNetworkProxy.ProxyType.HttpProxy
                    self._manager.setProxy(QNetworkProxy(kind, proxy.hostname, proxy.port or (1080 if proxy.scheme == "socks5" else 80),
                                                        unquote(proxy.username or ""), unquote(proxy.password or "")))
            except ValueError:
                pass
        self._reply = None
        self._busy = False
        self._buffer = bytearray()
        self._redirects = 0
        self._too_large = False

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    def setBusy(self, value):
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    @Slot(str)
    def load(self, url):
        if self._busy:
            return
        try:
            url = self.validateUrl(url)
        except ValueError as error:
            self.failed.emit(str(error))
            return
        self._redirects = 0
        self.setBusy(True)
        self.request(url)

    def validateUrl(self, url):
        return recipe_url(url)

    def parseDocument(self, document, url):
        return parse_food_page(document, url)

    def request(self, url):
        self._buffer.clear()
        self._too_large = False
        request = QNetworkRequest(QUrl(url))
        request.setRawHeader(b"User-Agent", b"Mozilla/5.0 WTC/1.0")
        request.setRawHeader(b"Accept", b"text/html,application/xhtml+xml")
        request.setRawHeader(b"Accept-Language", b"ru,en;q=0.8")
        request.setTransferTimeout(20000)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute, QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        reply = self._manager.get(request)
        self._reply = reply
        reply.readyRead.connect(lambda: self.receive(reply))
        reply.finished.connect(lambda: self.finish(reply))

    def receive(self, reply):
        if reply is not self._reply:
            return
        self._buffer.extend(bytes(reply.readAll()))
        if len(self._buffer) > self.MAX_BYTES:
            self._too_large = True
            reply.abort()

    def finish(self, reply):
        if reply is not self._reply:
            reply.deleteLater()
            return
        self._buffer.extend(bytes(reply.readAll()))
        self._too_large = self._too_large or len(self._buffer) > self.MAX_BYTES
        status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
        redirect = reply.attribute(QNetworkRequest.Attribute.RedirectionTargetAttribute)
        error = reply.error()
        url = reply.url().toString()
        self._reply = None
        reply.deleteLater()
        try:
            if self._too_large:
                raise ValueError("Страница слишком большая для импорта.")
            if status in (301, 302, 303, 307, 308) and redirect:
                if self._redirects >= 3:
                    raise ValueError("Слишком много перенаправлений на сайте.")
                destination = self.validateUrl(QUrl(url).resolved(redirect).toString())
                self._redirects += 1
                self.request(destination)
                return
            if error != QNetworkReply.NetworkError.NoError:
                if status in (403, 429):
                    raise ValueError("Food.ru временно ограничил доступ. Попробуйте импортировать позже.")
                if status == 404:
                    raise ValueError("Рецепт не найден. Проверьте ссылку.")
                raise ValueError("Не удалось загрузить страницу. Проверьте интернет и попробуйте ещё раз.")
            if status != 200:
                raise ValueError("Сайт вернул ошибку. Попробуйте позже.")
            result = self.parseDocument(self._buffer.decode("utf-8", errors="replace"), url)
        except (ValueError, TypeError, KeyError, RecursionError) as error:
            self.setBusy(False)
            self.failed.emit(str(error) if isinstance(error, ValueError) else "Не удалось разобрать страницу Food.ru. Исходная форма сохранена.")
            return
        self.setBusy(False)
        self.loaded.emit(result)

    @Slot()
    def cancel(self):
        reply, self._reply = self._reply, None
        if reply is not None:
            reply.abort()
        self.setBusy(False)
