"""Conservative comparison of public Yarmarka promotions with a selected product."""
import re
import unicodedata
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

from .product_matching import normalized, pack_size, product_score, profile_for, is_ham, product_type_matches
from .shopping import apply_products

DISCOUNTS_URL = "https://yarmarka.ge/discounts"
TBILISI = timezone(timedelta(hours=4))
PAGE_URL = re.compile(r"https://yarmarka\.ge/discounts(?:/all/all/all/all/\d+/discount/desc)?\?text=[^\s]+")

MONTHS = dict(zip(("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
                   "августа", "сентября", "октября", "ноября", "декабря"), range(1, 13)))


def promotion_expiry(text, today=None):
    today = today or datetime.now(TBILISI).date()
    match = re.fullmatch(r"до\s+(\d{1,2})\s+(\w+)(?:\s+(\d{4})(?:\s*г\.?)?)?", normalized(text))
    if not match or match[2] not in MONTHS:
        return None
    year = int(match[3]) if match[3] else today.year
    month = MONTHS[match[2]]
    if not match[3] and today.month == 12 and month == 1:
        year += 1
    try:
        return date(year, month, int(match[1]))
    except ValueError:
        return None


def money_value(text):
    match = re.fullmatch(r"\s*(\d+(?:[.,]\d{1,2})?)\s*₾\s*", text)
    return float(match[1].replace(",", ".")) if match else 0


def search_url(name):
    profile = profile_for(name)
    # Broad type search: brand names can live only in .deal-cat, outside search.
    query = profile["name"] if profile else re.sub(r"[^\w\s-]", " ", name).split()[0]
    if "тунец" in normalized(name):
        query = "тунец"
    return DISCOUNTS_URL + "?" + urlencode({"text": query})


def canonical_store(value, stores):
    key = normalized(value)
    if key in ("2 nabiji", "2nabiji", "ori nabiji"):
        key = "ori nabiji"
    return next((s for s in stores if normalized(s) == key), None)


def phonetic(text):
    # Brands occur in Russian, Latin and Georgian in the selected Tergi titles.
    source = "абвгдезийклмнопрстуфхцчшщыэюяжёьъ"
    target = ("a b v g d e z i i k l m n o p r s t u f kh ts ch sh shch y e yu ya zh e  ").split(" ")
    table = dict(zip(source, target))
    table.update(dict(zip("აბგდევზთიკლმნოპჟრსტუფქღყშჩცძწჭხჯჰ",
                          "a b g d e v z t i k l m n o p zh r s t u f k gh k sh ch ts dz ts ch kh j h".split())))
    text = "".join(c for c in unicodedata.normalize("NFKD", normalized(text)) if not unicodedata.combining(c))
    value = "".join(table.get(c, c) for c in text)
    return re.sub(r"[^a-z0-9]", "", value)


def brand_key(text):
    key = phonetic(text)
    return "president" if key in ("president", "prezident", "prezidenti") else key


def same_product(row, baseline, item, preference=None):
    title = item.get("title", "")
    category = item.get("category", "")
    # Category identifies what is sold; brand metadata must never establish type.
    categories = category.rsplit("/", 1)[0] if "/" in category else category
    if not product_type_matches(row["name"], title, categories):
        return False
    brand = category.rsplit("/", 1)[-1].strip() if "/" in category else ""
    combined = title + " " + brand
    tuna = "тунец" in normalized(row["name"])
    if tuna:
        if not re.search(r"тунец|tuna|თინუს", normalized(title)):
            return False
        if not re.search(r"консерв", normalized(category + " " + title)):
            return False
        if re.search(r"фасол|горош|кукуруз|томатн|чили|салат", normalized(title)):
            return False
    elif not product_score(row["name"], combined):
        return False
    pinned = bool(preference and preference.get("url"))
    generic_cheese = normalized(row["name"]) in ("сыр", "твердый сыр", "сыр твердый") and not pinned
    reference_name = baseline.get("productName") or baseline.get("referenceProductName", "")
    if pinned:
        # Missing Tergi metadata is not permission to substitute another brand.
        reference_name = preference.get("title", "")
        if not reference_name and baseline.get("sourceUrl") == preference["url"] and baseline.get("priceKnown"):
            reference_name = baseline.get("productName", "")
        if not reference_name and baseline.get("referenceProductUrl") == preference["url"]:
            reference_name = baseline.get("referenceProductName", "")
        if not reference_name:
            return False
    reference = reference_name + " " + row["name"]
    if brand and normalized(brand) not in ("не указан", "не указано"):
        key = brand_key(brand)
        ref_key = phonetic(reference)
        if "prezident" in ref_key:
            ref_key = ref_key.replace("prezidenti", "president").replace("prezident", "president")
        if len(key) < 3 or (reference_name and not generic_cheese and key not in ref_key):
            return False
    elif pinned:
        # With no brand field, only a recognizable brand in the title proves it.
        known_brands = ("president", "prezident", "sloboda", "dardanel")
        ref_key, title_key = phonetic(reference), phonetic(title)
        found = [b for b in known_brands if b in ref_key]
        if not found or not any(brand_key(b) in title_key for b in found):
            return False
    # A variant cannot silently replace the selected kind, even for generic rows.
    variants = (
        ("оливков", "olive", "ზეთისხილ"), ("постн", "vegan", "სამარხვ"),
        ("провансаль", "provensal", "provansal", "პროვანსალ"),
        ("безлактоз", "lactose free", "ულაქტოზ"), ("обезжир", "skimmed"),
        ("плавлен", "processed"), ("копчен", "smoked"),
        ("сгущ", "condensed"), ("сухое", "powder"),
        ("черри", "cherry"), ("маринов", "pickled"),
        ("моцарел", "mozzarella"), ("маскарпоне", "mascarpone"),
        ("рикотт", "ricotta"), ("чеддер", "cheddar"), ("гауда", "gouda"),
        ("пармезан", "parmesan"), ("сулугуни", "sulguni"),
        ("фета", "feta"), ("лабне", "labne"),
        ("кетчуп", "ketchup"), ("пюре", "puree"), ("паста", "paste"),
    )
    ref, candidate = normalized(reference), normalized(title)
    cheese_kinds = {"моцарел", "маскарпоне", "рикотт", "чеддер", "гауда", "пармезан", "сулугуни", "фета", "лабне"}
    for aliases in variants:
        requested_variant = any(a in normalized(row["name"]) for a in aliases)
        if generic_cheese and aliases[0] in cheese_kinds and not requested_variant:
            continue
        if pinned and aliases[0] in cheese_kinds and any(a in ref for a in aliases) and not any(a in candidate for a in aliases):
            return False
        if requested_variant and not any(a in candidate for a in aliases):
            return False
        if any(a in candidate for a in aliases) and not any(a in ref for a in aliases):
            return False
    fats = re.findall(r"\d+(?:[.,]\d+)?\s*%", normalized(row["name"]))
    reference_fats = re.findall(r"\d+(?:[.,]\d+)?\s*%", ref)
    candidate_fats = re.findall(r"\d+(?:[.,]\d+)?\s*%", candidate)
    clean_fat = lambda f: f.replace(",", ".").replace(" ", "")
    if reference_fats and candidate_fats and not set(map(clean_fat, reference_fats)) & set(map(clean_fat, candidate_fats)):
        return False
    if fats and not all(f.replace(",", ".").replace(" ", "") in
                        candidate.replace(",", ".").replace(" ", "") for f in fats):
        return False
    pack = pack_size(title)
    # Ranges, assortments and multipacks do not establish a single retail size.
    if re.search(r"\d\s*[-–/×*]\s*\d|ассортимент|разные вкусы", title, re.I):
        return False
    # Compare the cost of the actual requirement, not identical pack sizes.
    return bool(pack)


def compare_promotions(row, items, stores, today=None, preference=None):
    """Keep original product links; promote only cheaper, verified basket costs."""
    today = today or datetime.now(TBILISI).date()
    baseline = deepcopy(row.get("tergiOffer") or row)
    baseline.pop("tergiOffer", None)
    baseline.pop("yarmarkaCheck", None)
    had_tergi_price = bool(baseline.get("priceKnown"))
    if preference and preference.get("url"):
        baseline["sourceUrl"] = preference["url"]
    elif not baseline.get("sourceUrl"):
        baseline["sourceUrl"] = baseline.get("referenceSourceUrl", "")
    choices = {o["store"]: deepcopy(o) for o in baseline.get("offers", [])}
    best = deepcopy(baseline)
    for item in items:
        if not same_product(row, baseline, item, preference):
            continue
        store = canonical_store(item.get("store", ""), stores)
        if not store or (is_ham(row["name"]) and store != "Nikora"):
            continue
        expiry = promotion_expiry(item.get("until", ""), today)
        price, regular = money_value(item.get("price", "")), money_value(item.get("regular", ""))
        if not expiry or expiry < today or price <= 0 or regular <= price:
            continue
        if not re.fullmatch(r"https://yarmarka\.ge/discount/\d+", item.get("url", "")):
            continue
        candidate = deepcopy(row)
        product = dict(title=item["title"], url=item["url"], offers=[dict(
            store=store, price=price, regular=regular, available=True)])
        candidate["priceKnown"] = False
        apply_products(candidate, [product], [store])
        if not candidate.get("priceKnown"):
            continue
        quote = deepcopy(candidate["offers"][0])
        quote.update(priceProvider="Yarmarka", priceSourceUrl=item["url"],
                     promotionUntil=expiry.isoformat(), promotionTitle=item["title"],
                     promotionCategory=item.get("category", ""),
                     sourceUrl=baseline.get("sourceUrl", ""), productName=item["title"],
                     tergiSearchFailed=not had_tergi_price,
                     checkedAt=datetime.now(TBILISI).isoformat())
        if store not in choices or quote["price"] < choices[store]["price"]:
            choices[store] = quote
        if not best.get("priceKnown") or quote["price"] < best["price"]:
            best.update(quote, priceKnown=True, status="", discount=round(100 * (1 - quote["price"] / quote["regular"])))
    improved = best.get("priceProvider") == "Yarmarka" and (not had_tergi_price or best["price"] < baseline["price"])
    row.update(best, offers=list(choices.values()), yarmarkaCheck="checked")
    if improved:
        row["tergiOffer"] = baseline
    else:
        row.pop("tergiOffer", None)
        for key in ("priceProvider", "priceSourceUrl", "promotionUntil", "promotionTitle", "tergiSearchFailed"):
            row.pop(key, None)
    return improved
