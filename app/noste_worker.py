"""Fetch server-rendered Noste pages without starting Chromium or blocking Qt."""
import json
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

from .noste import CATALOG_URL, is_product_url


class Node:
    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    def elements(self, tag):
        result = []
        for child in self.children:
            if isinstance(child, Node):
                if child.tag == tag:
                    result.append(child)
                result.extend(child.elements(tag))
        return result

    def text(self):
        return "".join(c.text() if isinstance(c, Node) else c for c in self.children)


class CatalogHTML(HTMLParser):
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.current = Node()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.current)
        self.current.children.append(node)
        if tag not in self.VOID:
            self.current = node

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        node = self.current
        while node.parent:
            if node.tag == tag:
                self.current = node.parent
                return
            node = node.parent

    def handle_data(self, text):
        self.current.children.append(text)


def parse_catalog_html(html, base_url=CATALOG_URL):
    parser = CatalogHTML()
    parser.feed(html)
    cards, pages = [], set()
    for link in parser.root.elements("a"):
        url = urljoin(base_url, link.attrs.get("href") or "")
        if re.fullmatch(r"https://nostecompany\.ge/en/products/page/\d+/", url):
            pages.add(url)
        if not is_product_url(url):
            continue
        node = link.parent
        while node:
            headings = node.elements("h2")
            if headings:
                break
            node = node.parent
        if not node or len(headings) > 3:
            continue
        text = [" ".join(h.text().split()) for h in headings]
        cards.append(dict(title=next((h for h in text if not re.search(r"GEL|₾", h, re.I)), ""),
                          priceText=next((h for h in text if re.search(r"GEL|₾", h, re.I)), ""), url=url))
    return dict(products=cards, pages=sorted(pages))


def fetch_catalog():
    pending, visited, cards = [CATALOG_URL], set(), []
    while pending:
        url = pending.pop(0)
        if url in visited:
            continue
        if len(visited) >= 10:
            raise ValueError("Too many Noste catalog pages")
        visited.add(url)
        request = Request(url, headers={"User-Agent": "WTC/1.0", "Accept-Language": "en"})
        with urlopen(request, timeout=12) as response:
            if urlsplit(response.geturl()).netloc != "nostecompany.ge":
                raise ValueError("Unexpected catalog redirect")
            data = response.read(4_000_001)
            if len(data) > 4_000_000:
                raise ValueError("Catalog page too large")
            html = data.decode(response.headers.get_content_charset() or "utf-8")
        parsed = parse_catalog_html(html, url)
        if not parsed["products"]:
            raise ValueError("Noste product cards not found")
        cards.extend(parsed["products"])
        pending.extend(u for u in parsed["pages"] if u not in visited)
    return {"products": cards}


def main():
    try:
        data = fetch_catalog()
    except Exception:
        # The parent shows a localized status; no traceback or partial prices.
        return 1
    from .worker_result import emit_result
    emit_result(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
