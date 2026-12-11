"""The pack's offers (Elite's pack above the buy button, the offer countdown and the announcement bar).

The seller's rule (2026-12-11): the pack shows exactly the offers the seller wrote in the "Offre marketing"
field, 2 offers if they wrote 2, 3 if they wrote 3. Without offers, the default is
1 bought / 2 bought = 1 free / 3 bought = 2 free.

The seller can write offers as numbers ("2 achetés = 1 offert", "-20 % dès 2") or as prices
("Avion seul à 44,90 €. Pack Duo à 79,90 €"). The numbers are read here, not by the AI, so the pack never
shows another offer than the seller's: the AI only writes the texts around them (subtitles, ribbons...).
The titles are written here too, so they always say exactly what the numbers do.
"""
import re

MAX_OFFERS = 3  # Elite's pack block has 3 offers
MAX_TITLE = 30  # longer seller names are given to the AI, the title then says the numbers

# buy = items paid, free = items given on top, discount_percent = discount on the total,
# second_percent = the "2nd at -X %" form of the same discount (for the title)
DEFAULT_OFFERS = [
    {"buy": 1, "free": 0, "discount_percent": 0, "second_percent": 0},
    {"buy": 2, "free": 1, "discount_percent": 0, "second_percent": 0},
    {"buy": 3, "free": 2, "discount_percent": 0, "second_percent": 0},
]

_N = r"(\d{1,2}|un|une|deux|trois|quatre|cinq|six|one|two|three|four|five|six)"
_WORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
          "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_BOUGHT = r"(?:achet[ée]e?s?|achat|pi[eè]ces?|articles?|produits?|unit[ée]s?)"
_FREE = r"(?:offerte?s?|gratuite?s?|cadeaux?|free)"
_PCT = r"-?\s*(\d{1,2})\s*%"

# Order matters: the more precise pattern of a sentence is tried first, its text is then left aside
_PATTERNS = [
    # 1 acheté, le 2e à -50 % / le 2e à -50 % / buy 1, get the 2nd at 50% off
    ("second", re.compile(r"(?:(?:1|un|une)\s*" + _BOUGHT + r"?\s*[,;:+]?\s*(?:et\s*)?)?(?:le|la)\s*(?:2|deux)\s*(?:e|è|ème|eme|nd|nde)?"
                          r"\s*(?:produit|article|pi[eè]ce)?\s*(?:à|a|:)?\s*" + _PCT, re.I)),
    ("second", re.compile(r"buy\s*1\s*,?\s*get\s*(?:the\s*)?2nd\s*(?:one\s*)?(?:at\s*)?" + _PCT, re.I)),
    # 2 achetés = 1 offert / 2 + 1 offert / achetez-en 2, recevez-en 1 gratuit / buy 2 get 1 free
    ("free", re.compile(_N + r"\s*" + _BOUGHT + r"?\s*(?:=|\+|:|,|et|&)?\s*" + _N + r"\s*(?:en\s*)?" + _FREE, re.I)),
    ("free", re.compile(r"achetez[- ]en\s*" + _N + r"\s*,?\s*(?:obtenez|recevez|et)?[- ]?(?:en)?\s*" + _N + r"\s*" + _FREE, re.I)),
    ("free", re.compile(r"buy\s*" + _N + r"\s*,?\s*get\s*" + _N + r"\s*free", re.I)),
    # -20 % dès 2 achetés / 2 achetés = -20 % / buy 2, save 20%
    # ("-20 % dès 2" first: in "-20 % dès 2 achetés, -30 % dès 3", "2 achetés, -30 %" is not an offer;
    # "sur un/une" is left to the next pattern: "2 achetés = -20 % sur une commande")
    ("percent_after", re.compile(_PCT + r"\s*(?:de\s*réduction\s*)?(?:dès|des|à partir de|pour|sur)\s*"
                                 r"(\d{1,2}|deux|trois|quatre|cinq|six|two|three|four|five)\b", re.I)),
    ("percent", re.compile(_N + r"\s*" + _BOUGHT + r"\s*(?:=|:|,|pour|à)?\s*" + _PCT, re.I)),
    ("percent", re.compile(r"buy\s*" + _N + r"\s*,?\s*(?:save|get)\s*" + _PCT, re.I)),
    # 1 acheté / 2 achetés (no extra): only in the offer field, too vague in the marketing angles
    ("plain", re.compile(_N + r"\s*" + _BOUGHT + r"\b", re.I)),
    ("plain", re.compile(r"buy\s*" + _N + r"\b", re.I)),
]

# Offers written with a price: "Avion seul à 44,90 €", "Pack Duo : 79,90 €", "Lot de 3 pour $59"
_AMOUNT = r"\d{1,5}(?:[.,]\d{1,2})?"
_PRICE = re.compile(r"(?:[€$£]\s*" + _AMOUNT + r"|" + _AMOUNT + r"\s*(?:€|\$|£|euros?\b|eur\b|dollars?\b|chf\b))", re.I)
# A sentence about shipping or an old price is not an offer
_NOT_AN_OFFER = re.compile(r"livraison|shipping|frais de port|au lieu de|prix barr|instead of|\bwas\b", re.I)
_QTY_HINTS = [
    (re.compile(r"\b(?:seule?|à l'unité|l'unité|unitaire|single|solo|alone)\b", re.I), 1),
    (re.compile(r"\b(?:duo|paire|pair|double)\b", re.I), 2),
    (re.compile(r"\b(?:trio|triple)\b", re.I), 3),
]
_QTY_NUMBERS = [
    # lot de 3 / pack de 2 / set of 4
    re.compile(r"\b(?:lot|pack|set|coffret|bundle|kit)\s+(?:de\s+|of\s+)?(\d{1,2}|deux|trois|quatre|cinq|six|two|three|four|five)\b", re.I),
    # x2 / 2x
    re.compile(r"\bx\s*(\d{1,2})\b|\b(\d{1,2})\s*x\b", re.I),
    # 2 avions / deux avions (not "3 jours", "2 ans")
    re.compile(r"\b(\d{1,2}|deux|trois|quatre|cinq|six|two|three|four|five)\s+"
               r"(?!(?:jours?|days?|ans?|years?|mois|months?|semaines?|weeks?|heures?|hours?|minutes?|min|pour|for)\b)"
               r"[a-zà-öø-ÿ]{3,}", re.I),
]

def _int(text: str) -> int:
    text = text.lower()
    return _WORDS[text] if text in _WORDS else int(text)


def _offer(kind: str, groups: tuple) -> dict | None:
    if kind == "second":
        pct = _int(groups[0])
        return {"buy": 2, "free": 0, "discount_percent": round(pct / 2), "second_percent": pct} if 0 < pct <= 100 else None
    if kind == "free":
        buy, free = _int(groups[0]), _int(groups[1])
        return {"buy": buy, "free": free, "discount_percent": 0, "second_percent": 0} if buy >= 1 and 1 <= free <= 5 and buy + free <= 10 else None
    if kind in ("percent", "percent_after"):
        qty, pct = (_int(groups[0]), _int(groups[1])) if kind == "percent" else (_int(groups[1]), _int(groups[0]))
        return {"buy": qty, "free": 0, "discount_percent": pct, "second_percent": 0} if 1 <= qty <= 10 and 0 < pct <= 90 else None
    qty = _int(groups[0])
    return {"buy": qty, "free": 0, "discount_percent": 0, "second_percent": 0} if 1 <= qty <= 10 else None


def _sentences(text: str) -> list[tuple[int, str]]:
    """The sentences with their position. A point between two figures (44.90) does not end a sentence."""
    out, start = [], 0
    for match in re.finditer(r"[!?;\n]|\.(?!\d)|(?<!\d)\.", text):
        out.append((start, text[start:match.start()]))
        start = match.end()
    out.append((start, text[start:]))
    return [(pos, s) for pos, s in out if s.strip()]


def _quantity_hint(text: str) -> int | None:
    for pattern, qty in _QTY_HINTS:
        if pattern.search(text):
            return qty
    for pattern in _QTY_NUMBERS:
        match = pattern.search(text)
        if match:
            qty = _int(next(g for g in match.groups() if g))
            return qty if 1 <= qty <= 10 else None
    return None


# Between two prices of one sentence, this ends the first offer: "Le produit à 29 €, le lot de 3 à 69 €"
_BETWEEN = re.compile(r",|\s(?:et|and|puis|then|ou|or)\s", re.I)


def _price_offers(sentence: str, first: bool, strict: bool) -> list[dict]:
    """The offers of a sentence that gives prices: for each price, its quantity, the price and the
    seller's name for it (the text just before the price)."""
    prices = list(_PRICE.finditer(sentence))
    # Each price owns the text from the end of the previous offer to its end, and the text after it
    # up to the next offer
    starts = [0]
    for prev, cur in zip(prices, prices[1:]):
        cut = _BETWEEN.search(sentence, prev.end(), cur.start())
        starts.append(cut.end() if cut else prev.end())
    offers = []
    for i, price in enumerate(prices):
        before = sentence[starts[i]:price.start()]
        after = sentence[price.end():starts[i + 1] if i + 1 < len(prices) else len(sentence)]
        if _NOT_AN_OFFER.search(before):  # "livraison 4,90 €", "au lieu de 89 €"
            continue
        name = re.sub(r"\s+(?:à|a|au prix de|pour|for|at|=)\s*$", "", before.strip(" :=-–"), flags=re.I)
        name = name.rsplit(":", 1)[-1].strip(" -–•*,\"'«»")
        qty = _quantity_hint(name) or _quantity_hint(re.sub(r"\([^)]*\)", " ", after)) or _quantity_hint(after)
        if qty is None:
            if strict or not first or offers:
                continue
            qty = 1  # "Le produit à 29 €": the single item
        note = re.search(r"\(([^)]{3,160})\)", after)
        amount = re.search(_AMOUNT, price.group(0)).group(0)
        offers.append({"buy": qty, "free": 0, "discount_percent": 0, "second_percent": 0,
                       "price": " ".join(price.group(0).split()), "amount": amount,
                       "name": name[:1].upper() + name[1:] if name and len(name) <= MAX_TITLE and len(name.split()) <= 5 else "",
                       "note": " ".join(note.group(1).split()) if note else ""})
    return offers


def parse_offers(text: str | None, strict: bool = False) -> list[dict]:
    """The offers written by the seller, smallest first. An empty list when none is recognised.
    strict: the text is the marketing angles, where only clear offers count."""
    text = " ".join(str(text or "").replace("’", "'").split())
    if not text:
        return []
    found: list[tuple[int, dict]] = []
    taken: list[tuple[int, int]] = []
    for pos, sentence in _sentences(text):
        priced = _price_offers(sentence, not found, strict)
        for rank, offer in enumerate(priced):
            found.append((pos + rank, offer))
        if priced:
            taken.append((pos, pos + len(sentence)))
    for kind, pattern in _PATTERNS:
        if strict and kind == "plain":
            continue
        for match in pattern.finditer(text):
            if any(start < match.end() and match.start() < end for start, end in taken):
                continue
            offer = _offer(kind, match.groups())
            if offer:
                found.append((match.start(), offer))
                taken.append(match.span())
    offers, seen = [], set()
    for _, offer in sorted(found, key=lambda x: x[0]):
        if quantity(offer) not in seen:  # one offer per quantity, the first written
            seen.add(quantity(offer))
            offers.append(offer)
    return sorted(offers, key=quantity)


def is_single(offer: dict) -> bool:
    return offer["buy"] == 1 and not offer["free"] and not offer["discount_percent"]


def seller_offer_text(context: dict) -> tuple[str, bool]:
    """The seller's offer text and whether it is their marketing angles (no offer field filled)."""
    offer = str(context.get("marketing_offer") or "").strip()
    return (offer, False) if offer else (str(context.get("marketing_angles") or "").strip(), True)


def plan_offers(context: dict) -> tuple[list[dict], bool]:
    """The pack's offers and whether they are the seller's: their own (2 or 3), else the default."""
    text, from_angles = seller_offer_text(context)
    offers = parse_offers(text, strict=from_angles)
    if offers and not is_single(offers[0]):
        offers = [dict(DEFAULT_OFFERS[0])] + offers  # promotions only: shown next to the single item
    if len(offers) >= 2:
        return offers[:MAX_OFFERS], True
    return [dict(o) for o in DEFAULT_OFFERS], False


def quantity(offer: dict) -> int:
    return offer["buy"] + offer["free"]


# Titles that say exactly what the numbers do
_TITLES = {
    "fr": {"one": "1 acheté", "plain": "{n} achetés", "free": "{b} acheté{bs} = {f} offert{fs}",
           "second": "1 acheté, le 2e à -{p} %", "percent": "{n} achetés = -{p} %", "price": "{n} pour {price}"},
    "en": {"one": "Buy 1", "plain": "Buy {n}", "free": "Buy {b}, get {f} free",
           "second": "Buy 1, get the 2nd {p}% off", "percent": "Buy {n}, save {p}%", "price": "{n} for {price}"},
    "es": {"one": "1 unidad", "plain": "{n} unidades", "free": "Compra {b}, llévate {f} gratis",
           "second": "Compra 1, la 2.ª a -{p} %", "percent": "{n} unidades = -{p} %", "price": "{n} por {price}"},
    "de": {"one": "1 Stück", "plain": "{n} Stück", "free": "{b} kaufen, {f} gratis",
           "second": "1 kaufen, das 2. zu -{p} %", "percent": "{n} Stück = -{p} %", "price": "{n} für {price}"},
    "it": {"one": "1 pezzo", "plain": "{n} pezzi", "free": "Compra {b}, {f} in omaggio",
           "second": "Compra 1, il 2° a -{p}%", "percent": "{n} pezzi = -{p}%", "price": "{n} a {price}"},
    "pt": {"one": "1 unidade", "plain": "{n} unidades", "free": "Compre {b}, leve {f} grátis",
           "second": "Compre 1, a 2.ª a -{p}%", "percent": "{n} unidades = -{p}%", "price": "{n} por {price}"},
    "nl": {"one": "1 stuk", "plain": "{n} stuks", "free": "Koop {b}, krijg {f} gratis",
           "second": "Koop 1, de 2e aan -{p}%", "percent": "{n} stuks = -{p}%", "price": "{n} voor {price}"},
}


def _lang(language: str) -> str:
    return (language or "")[:2].lower()


def has_fixed_price(offer: dict) -> bool:
    """A pack price of the seller. A single item shows the product's own price."""
    return bool(offer.get("amount")) and quantity(offer) > 1


def offer_title(offer: dict, language: str) -> str | None:
    """The offer's title: the seller's name for it, else the numbers in this language
    (None when the language has no fixed titles here)."""
    if offer.get("name"):
        return offer["name"]
    titles = _TITLES.get(_lang(language))
    if not titles:
        return None
    b, f = offer["buy"], offer["free"]
    if offer.get("second_percent"):
        return titles["second"].format(p=offer["second_percent"])
    if f:
        return titles["free"].format(b=b, f=f, bs="s" if b > 1 else "", fs="s" if f > 1 else "")
    if offer["discount_percent"]:
        return titles["percent"].format(n=b, p=offer["discount_percent"])
    if has_fixed_price(offer):
        return titles["price"].format(n=b, price=offer["price"])
    return titles["one"] if b == 1 else titles["plain"].format(n=b)


def headline(offer: dict, language: str) -> str | None:
    """The offer said in one line, for the countdown and the announcement bar:
    "Pack Duo : 2 pour 79,90 €", "3 achetés = 2 offerts"."""
    if offer.get("name") and has_fixed_price(offer):
        titles = _TITLES.get(_lang(language))
        says_count = re.search(rf"\b{quantity(offer)}\b", offer["name"])  # "Le lot de 3 : 69 €"
        detail = titles["price"].format(n=quantity(offer), price=offer["price"]) if titles and not says_count else offer["price"]
        return f"{offer['name']} : {detail}" if _lang(language) == "fr" else f"{offer['name']}: {detail}"
    return offer_title(offer, language)


def describe(offer: dict) -> str:
    """The offer for the AI, in French: what the customer buys and gets."""
    title = offer_title(offer, "fr")
    if has_fixed_price(offer):
        text = f"{quantity(offer)} articles pour {offer['price']} au total (titre : « {title} »)"
    elif offer.get("second_percent"):
        text = f"2 articles, le 2e à -{offer['second_percent']} % (titre : « {title} »)"
    elif offer["free"]:
        text = f"{quantity(offer)} articles, on en paie {offer['buy']} (titre : « {title} »)"
    elif offer["discount_percent"]:
        text = f"{offer['buy']} articles, -{offer['discount_percent']} % sur le total (titre : « {title} »)"
    else:
        text = f"{offer['buy']} article{'s' if offer['buy'] > 1 else ''}, prix normal (titre : « {title} »)"
    return text + (f" — le vendeur précise : {offer['note']}" if offer.get("note") else "")


def apply_plan(result: dict, offers: list[dict], language: str, seller: bool = False) -> dict:
    """The generated offer with exactly the planned offers: their numbers, their count, their titles and
    their prices. The countdown's title is the best offer (the last one), and so is the announcement
    when the offers are the seller's."""
    result = dict(result) if isinstance(result, dict) else {}
    bundle = dict(result.get("bundle")) if isinstance(result.get("bundle"), dict) else {}
    written = [o for o in bundle.get("options") or [] if isinstance(o, dict)]
    options = []
    for i, offer in enumerate(offers):
        text = written[i] if i < len(written) else {}
        title = offer_title(offer, language) or str(text.get("title") or "").strip() or offer_title(offer, "en")
        options.append({**text, "buy": offer["buy"], "free": offer["free"],
                        "discount_percent": offer["discount_percent"], "title": title,
                        "price": offer["amount"] if has_fixed_price(offer) else "",
                        "ribbon": text.get("ribbon", "") if i else "", "tag": text.get("tag", "")})
    bundle["options"] = options
    result["bundle"] = bundle
    best = headline(offers[-1], language)
    if best:
        timer = dict(result.get("timer")) if isinstance(result.get("timer"), dict) else {}
        timer["heading"] = best.upper()
        result["timer"] = timer
        if seller:
            result["announcement"] = best
    return result
