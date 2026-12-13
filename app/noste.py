"""Noste's public catalog: explicit chicken cuts and prices for loose meat."""
import math
import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlsplit

from .product_matching import amount_for_pack

CATALOG_URL = "https://nostecompany.ge/en/products/"
# The user confirmed that Noste catalog prices are per kilogram.
PRICES_PER_KG_CONFIRMED = True


def is_product_url(url):
    return bool(re.fullmatch(r"https://nostecompany\.ge/en/products/[^/?#]+/", str(url)))


CUTS = {
    "whole chicken": ("whole", "Курица целая"),
    "boneless fillet": ("fillet", "Куриное филе"),
    "breast": ("breast", "Куриная грудка на кости"),
    "drumstick": ("drumstick", "Куриные голени"),
    "whole drumstick": ("whole_leg", "Куриные окорочка"),
    "chicken whole drumstick": ("whole_leg", "Куриные окорочка"),
    "thigh": ("thigh", "Куриные бёдра"),
    "wing": ("wing", "Куриные крылья"),
    "wings": ("wing", "Куриные крылья"),
    "mid-joint wing": ("mid_wing", "Средняя часть куриного крыла"),
    "wing tip": ("wing_tip", "Кончик куриного крыла"),
    "heart-liver": ("heart_liver", "Куриные сердечки и печень"),
    "gizzard": ("gizzard", "Куриные желудки"),
    "headless chicken": ("whole", "Курица целая"),
}


def chicken_cut(name):
    """None means another ingredient; unspecified chicken stays in Noste only."""
    text = str(name).casefold().replace("ё", "е")
    if not re.search(r"куриц|курин|куряч|цыпл|chicken|ქათ", text):
        return None
    if re.search(r"яйц|бульон|приправа|специ|соус|egg|stock|broth", text):
        return None
    if re.search(r"фарш|копчен|колбас|сосиск|ветчин|наггет|smoked|mince|sausage|nugget", text):
        return "unsupported"
    if "бед" in text or "thigh" in text:
        return "boneless_thigh" if re.search(r"филе|без кост|boneless", text) else "thigh"
    if "груд" in text or "breast" in text:
        return "breast" if "на кости" in text or "bone-in" in text else "fillet"
    if "филе" in text or "fillet" in text:
        return "fillet"
    if "окороч" in text or "whole leg" in text or "leg quarter" in text:
        return "whole_leg"
    if re.search(r"голен|ножк|ног[аи]|drumstick", text):
        return "drumstick"
    if "крыл" in text or "wing" in text:
        if "средн" in text or "mid-joint" in text:
            return "mid_wing"
        if "кончик" in text or "tip" in text:
            return "wing_tip"
        return "wing"
    if "желуд" in text or "gizzard" in text:
        return "gizzard"
    heart, liver = bool(re.search(r"серд|heart", text)), bool(re.search(r"печен|liver", text))
    if heart or liver:
        return "heart_liver" if heart and liver else "heart" if heart else "liver"
    if re.search(r"цел|тушк|whole", text):
        return "whole"
    return "unspecified"


def parse_products(cards):
    """Convert recognized catalog cards; never invent a price for a blank card."""
    products = {}
    checked = datetime.now(timezone.utc).isoformat()
    for card in cards:
        title = " ".join(str(card.get("title", "")).split())
        frozen = "frozen" in title.casefold()
        base = re.sub(r"\bfrozen\b|,", " ", title.casefold())
        cut = CUTS.get(" ".join(base.split()))
        url = str(card.get("url", ""))
        parts = urlsplit(url)
        if not cut or parts.scheme != "https" or parts.netloc != "nostecompany.ge":
            continue
        if not re.fullmatch(r"/en/products/[^/]+/", parts.path):
            continue
        price = re.fullmatch(r"\s*(\d+(?:[.,]\d{1,2})?)\s*(?:GEL|₾)\s*", str(card.get("priceText", "")), re.I)
        if not price or Decimal(price[1].replace(",", ".")) <= 0:
            continue
        products[url] = dict(cut=cut[0], title=cut[1], catalogTitle=title, url=url,
                             pricePerKg=float(price[1].replace(",", ".")), frozen=frozen, checkedAt=checked)
    return list(products.values())


def apply_noste(row, products, error="", preference=None, prices_per_kg=False):
    """Price the requested grams, rather than rounding loose meat to 1 kg packs."""
    row.update(priceKnown=False, price=0, regular=0, discount=0, offers=[], store="",
               productName="", sourceUrl="", packaging="", packages=0, conversionNote="")
    cut = chicken_cut(row["name"])
    if preference and preference.get("url", "").startswith(CATALOG_URL):
        # A user may explicitly resolve an ingredient with no specified cut.
        choices = [p for p in products if p["url"] == preference["url"]]
    else:
        choices = [p for p in products if p["cut"] == cut]
        # Explicitly frozen ingredients must not silently use the chilled price.
        frozen = bool(re.search(r"заморож|frozen", row["name"], re.I))
        choices = [p for p in choices if p["frozen"] == frozen]
    grams, conversion_note = amount_for_pack(row, "g")
    if error:
        row["status"] = error
    elif not choices:
        row["status"] = "В Noste нет цены для этой части курицы. Уточните товар."
    elif not prices_per_kg:
        row["status"] = "Нужно подтвердить, что цены Noste указаны за 1 кг."
    elif grams is None:
        row["status"] = "Для расчёта Noste укажите вес курицы в граммах."
    else:
        grams = float(grams)
        if not math.isfinite(grams) or grams <= 0:
            row["status"] = "Для расчёта Noste нужен положительный вес в граммах."
            return row
        product = min(choices, key=lambda p: p["pricePerKg"])
        total = float((Decimal(str(product["pricePerKg"])) * Decimal(str(grams)) / 1000)
                      .quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        offer = dict(store="Noste", price=total, regular=total, packages=1,
                     packaging=f"{grams:g} г", productName=product["title"], sourceUrl=product["url"],
                     checkedAt=product["checkedAt"], packAmount=grams, packUnit="g",
                     pricePerKg=product["pricePerKg"], conversionNote=conversion_note)
        row.update(offer, priceKnown=True, status="", offers=[offer])
    return row
