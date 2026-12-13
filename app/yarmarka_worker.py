"""Read server-rendered public promotions without starting a web engine."""
import re
import sys
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from .noste_worker import CatalogHTML, Node
from .worker_result import emit_result
from .yarmarka import PAGE_URL


def elements_with_class(node, name):
    found = []
    for child in node.children:
        if isinstance(child, Node):
            if name in child.attrs.get("class", "").split():
                found.append(child)
            found.extend(elements_with_class(child, name))
    return found


def parse_discounts_html(html, url):
    parser = CatalogHTML()
    parser.feed(html)
    root = parser.root
    products = []
    for row in elements_with_class(root, "deal-item"):
        def text(name):
            nodes = elements_with_class(row, name)
            return " ".join(nodes[0].text().split()) if nodes else ""
        links = elements_with_class(row, "deal-row")
        products.append(dict(title=text("deal-name"), category=text("deal-cat"),
            store=text("deal-store-tag"), until=text("deal-date"),
            price=text("deal-new"), regular=text("deal-old"),
            url=urljoin(url, links[0].attrs.get("href", "")) if links else ""))
    pages = []
    for nav in root.elements("nav"):
        if nav.attrs.get("aria-label") == "Страницы":
            pages.extend(urljoin(url, link.attrs.get("href", "")) for link in nav.elements("a"))
    headings = root.elements("h1")
    return dict(ready=any(re.search("акци", h.text(), re.I) for h in headings),
                products=products, pages=pages)


def main():
    if len(sys.argv) != 2 or not PAGE_URL.fullmatch(sys.argv[1]):
        return 2
    url = sys.argv[1]
    try:
        with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "ru"}), timeout=12) as response:
            if not PAGE_URL.fullmatch(response.url):
                return 3
            data = response.read(4_000_001)
            if len(data) > 4_000_000:
                return 3
            result = parse_discounts_html(data.decode(response.headers.get_content_charset() or "utf-8"), url)
        if not result["ready"]:
            return 3
        emit_result(result)
        return 0
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
