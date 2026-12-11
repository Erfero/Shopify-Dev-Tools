"""Puts the generated texts into an Elite theme rebuilt by elite_structure.

Same content as for the Story theme (see theme_modifier), written into the matching Elite sections,
with Story's own fixed texts where Story has them. The layout comes from elite_structure.
"""
import logging
import re
from pathlib import Path

from app.prompts.global_texts import product_tagline, recommendation_banner
from app.prompts.offer import BUNDLE_STYLES
from app.services.theme.elite_structure import FAQ_QUESTIONS, HOW_IT_WORKS_STEPS, offer_end
from app.services.theme.offers import MAX_OFFERS, apply_plan, plan_offers
from app.services.theme.elite_code import BENEFIT_ICONS, BENEFITS
from app.services.theme.theme_modifier import (
    _accordion_headings, _apply_colors, _distinct_advantages, _inline, _sanitize_richtext, _switch_locale_files,
    default_cta, delivery_accordion, delivery_steps, marquee_heading, newsletter_heading, review_headings,
    tracking_texts,
)
from app.services.theme.theme_parser import EDITABLE_JSON_FILES, ThemeStructure, load_editable_files
from app.utils.json_handler import write_theme_json

logger = logging.getLogger(__name__)

# Fixed texts, most of them Story's own. French and English are written here; the language check of
# the generation translates the English ones into every other language.
_FIXED = {
    "others": ("Les autres", "Others"),
    "delivery_estimate": ("Estimation de livraison", "Delivery estimate"),
    # Story's newsletter text and its two footer menus
    "newsletter_text": (
        "<p>Abonnez vous à notre newsletter et recevez <strong>-10% de réduction</strong> sur votre prochaine commande.</p>",
        "<p>Subscribe to our newsletter and get <strong>10% off</strong> your next order.</p>",
    ),
    "menu_1": ("INFORMATIONS IMPORTANTES", "IMPORTANT INFORMATION"),
    "menu_2": ("INFORMATIONS LÉGALES", "LEGAL INFORMATION"),
    # Story's countdown under the delivery estimate, and its guarantees under the accordions
    "timer": ("Commandez maintenant pour ne pas manquer l'offre", "Order now so you don't miss the offer"),
    "guarantee_1": ("Satisfaction garantie", "Satisfaction guaranteed"),
    "guarantee_2": ("Retours faciles", "Easy returns"),
    "contact_heading": ("<p>Contactez-nous</p>", "<p>Contact us</p>"),
    "contact_text": (
        "<p>Une question sur votre commande ? Écrivez-nous : l'équipe {store} vous répond rapidement.</p>",
        "<p>A question about your order? Write to us: the {store} team answers you quickly.</p>",
    ),
    "contact_form": ("Écrivez-nous", "Write to us"),
    # social proof under the title, the same sentence as in Story: "Sarah, Andréa et 5 164 autres personnes…"
    "buyers_name": ("Sarah, Andréa", "Sarah, Andrea"),
    "buyers_count": ("et 5 164 autres personnes", "and 5,164 other people"),
    "buyers_text": ("nous ont fait confiance", "trust us"),
    # payment icons under the buy button, button of the review grid, free shipping line of the pack
    "secure_payment": ("Paiement sécurisé avec", "Secure payment with"),
    "more_reviews": ("Voir plus d'avis", "See more reviews"),
    "free_shipping": ("Livraison offerte", "Free shipping"),
    # countdown
    "timer_days": ("Jours", "Days"),
    "timer_hours": ("Heures", "Hours"),
    "timer_minutes": ("Min", "Min"),
    "timer_seconds": ("Sec", "Sec"),
    "timer_ended": ("Offre terminée", "Offer ended"),
}
# Used when the offer step of the generation gave nothing usable
_DEFAULT_OFFER = {
    "fr": {
        "bundle": {"style": "classic", "headline": "CHOISISSEZ VOTRE PACK", "options": [
            {"buy": 1, "free": 0, "discount_percent": 0, "title": "1 acheté", "subtitle": "Pour découvrir"},
            {"buy": 2, "free": 1, "discount_percent": 0, "title": "2 achetés = 1 offert", "subtitle": "Idéal pour offrir",
             "ribbon": "LE PLUS POPULAIRE"},
            {"buy": 3, "free": 2, "discount_percent": 0, "title": "3 achetés = 2 offerts", "subtitle": "Le meilleur prix",
             "ribbon": "MEILLEURE AFFAIRE"}]},
        "timer": {"heading": "3 ACHETÉS = 2 OFFERTS", "subtext": "Profitez de l'offre avant la fin.", "button": "J'en profite"},
        "how_it_works": {"badge": "Comment ça marche", "heading": "Simple comme 1, 2, 3", "steps": [
            {"title": "Commandez", "text": "Choisissez votre pack en quelques clics."},
            {"title": "Recevez", "text": "Votre colis arrive vite chez vous."},
            {"title": "Profitez", "text": "Servez-vous-en dès le premier jour."},
            {"title": "Satisfait", "text": "Pas convaincu ? On vous rembourse."}], "note": ""},
    },
    "en": {
        "bundle": {"style": "classic", "headline": "CHOOSE YOUR PACK", "options": [
            {"buy": 1, "free": 0, "discount_percent": 0, "title": "Buy 1", "subtitle": "To try it"},
            {"buy": 2, "free": 1, "discount_percent": 0, "title": "Buy 2, get 1 free", "subtitle": "Perfect as a gift",
             "ribbon": "MOST POPULAR"},
            {"buy": 3, "free": 2, "discount_percent": 0, "title": "Buy 3, get 2 free", "subtitle": "Best price",
             "ribbon": "BEST VALUE"}]},
        "timer": {"heading": "BUY 3, GET 2 FREE", "subtext": "Enjoy the offer before it ends.", "button": "Get the offer"},
        "how_it_works": {"badge": "How it works", "heading": "As easy as 1, 2, 3", "steps": [
            {"title": "Order", "text": "Pick your pack in a few clicks."},
            {"title": "Receive", "text": "Your parcel arrives quickly."},
            {"title": "Enjoy", "text": "Use it from the very first day."},
            {"title": "Satisfied", "text": "Not convinced? We refund you."}], "note": ""},
    },
}
# Story's 4 guarantees above the footer (title, text), with the seller's return days
_GUARANTEES = {
    "fr": [("Livraison Gratuite", "Aujourd'hui seulement, nous offrons la livraison gratuite pour tous les achats."),
           ("Paiement 100% Sécurisé", "Chez {store}, nous utilisons les meilleurs outils dans ce domaine."),
           ("Satisfait ou Remboursé {days} jours", "Chez {store}, nous garantissons la satisfaction du client."),
           ("SAV professionnel", "Nous sommes disponibles sur notre chat en direct 24/7.")],
    "en": [("Free Shipping", "Today only, we offer free shipping on all orders."),
           ("100% Secure Payment", "At {store}, we use the best tools in this field."),
           ("Satisfied or Refunded {days} days", "At {store}, we guarantee customer satisfaction."),
           ("Professional support", "We are available on our live chat 24/7.")],
}


def _fixed(key: str, language: str, **values) -> str:
    french, english = _FIXED[key]
    return (french if language[:2].lower() == "fr" else english).format(**values)


def _number(value, low: int, high: int) -> int:
    try:
        return min(high, max(low, int(round(float(value)))))
    except (TypeError, ValueError):
        return low


def _amount(value) -> str:
    """A pack price written by the seller ("79,90"), or "" when it is not one."""
    text = str(value or "").strip()
    return text if re.fullmatch(r"\d{1,5}(?:[.,]\d{1,2})?", text) else ""


def offer_texts(all_results: dict, language: str, context: dict | None = None) -> dict:
    """The generated offer, checked: 2 or 3 pack offers whose numbers the theme can apply, the countdown,
    the announcement and the 4 steps. Without usable offers, the pack shows the seller's offers (context: the
    "Offre marketing" field and the marketing angles), else the default ones; the other missing texts come
    from _DEFAULT_OFFER."""
    default = _DEFAULT_OFFER["fr" if language[:2].lower() == "fr" else "en"]
    offer = all_results.get("offer") if isinstance(all_results.get("offer"), dict) else {}
    bundle = offer.get("bundle") if isinstance(offer.get("bundle"), dict) else {}

    def options_of(raw_bundle: dict) -> list[dict]:
        found = []
        for raw in raw_bundle.get("options") or []:
            if not isinstance(raw, dict) or not _plain(raw.get("title")):
                continue
            buy, free = _number(raw.get("buy"), 1, 10), _number(raw.get("free"), 0, 5)
            discount = 0 if free else _number(raw.get("discount_percent"), 0, 90)
            quantity = min(buy + free, 10)
            found.append({"quantity": quantity, "free": free, "discount": discount,
                          "price": _amount(raw.get("price")) if quantity > 1 else "",
                          "title": _plain(raw.get("title")), "subtitle": _plain(raw.get("subtitle")),
                          "tag": _plain(raw.get("tag")), "ribbon": _plain(raw.get("ribbon"))})
        return found[:MAX_OFFERS]

    def usable(found: list[dict]) -> bool:
        return len(found) >= 2 and len({o["quantity"] for o in found}) == len(found)

    options = options_of(bundle)
    if not usable(options):
        offers, seller = plan_offers(context or {})
        if seller:  # the seller's offers, their titles, the countdown and the announcement saying the best one
            offer = apply_plan(offer, offers, language, seller)
            bundle = {**default["bundle"], **{k: v for k, v in offer["bundle"].items() if v}}
        else:
            bundle = default["bundle"]
        options = options_of(bundle)
    style = str(bundle.get("style") or "").strip().lower()
    style = style if style in BUNDLE_STYLES else "classic"
    timer = offer.get("timer") if isinstance(offer.get("timer"), dict) else {}
    if not _plain(timer.get("heading")):
        timer = default["timer"]
    steps_source = offer.get("how_it_works") if isinstance(offer.get("how_it_works"), dict) else {}
    steps = [s for s in steps_source.get("steps") or [] if isinstance(s, dict) and _plain(s.get("title"))]
    if len(steps) < HOW_IT_WORKS_STEPS:
        steps_source = default["how_it_works"]
        steps = steps_source["steps"]
    return {
        "style": style, "headline": _plain(bundle.get("headline")), "options": options,
        "timer": {key: _plain(timer.get(key)) for key in ("heading", "subtext", "button")},
        "announcement": _plain(offer.get("announcement")),
        "how_it_works": {"badge": _plain(steps_source.get("badge")) or default["how_it_works"]["badge"],
                         "heading": _plain(steps_source.get("heading")), "note": _plain(steps_source.get("note")),
                         "steps": [{"title": _plain(s.get("title")), "text": _plain(s.get("text"))}
                                   for s in steps[:HOW_IT_WORKS_STEPS]]},
    }


# An icon for a benefit when the generation did not choose one: words of the benefit (French, English) → icon
_ICON_WORDS = [
    (r"écran|ecran|screen", "monitor-off"), (r"livr|deliver|shipping|expédi", "truck"),
    (r"rembours|garanti|refund|guarantee|protect|sécuri|secur|solide|résist|durable|incassable", "shield-check"),
    (r"télécommande|manette|remote|jeu|jouer|game|play", "gamepad-2"), (r"avion|vol\b|voler|plane|fly", "plane"),
    (r"dehors|plein air|outdoor|soleil|sun", "sun"), (r"enfant|bébé|kid|child|baby", "baby"),
    (r"famille|ensemble|à deux|together|family|friends", "users"), (r"cadeau|offrir|gift", "gift"),
    (r"rapide|vite|instant|fast|quick|énergie|energy", "zap"), (r"temps|minute|heure|time|hour", "clock"),
    (r"batterie|recharg|usb|battery", "battery-charging"), (r"naturel|nature|bio|plante|organic|natural", "leaf"),
    (r"\beau\b|hydrat|water", "droplet"), (r"léger|light", "feather"), (r"sommeil|dormir|nuit|sleep|night", "moon"),
    (r"sport|muscle|fitness", "dumbbell"), (r"chien|chat|animal|pet|dog|cat", "paw-print"),
    (r"facile|simple|montage|install|easy", "wrench"), (r"papier|feuille|paper|sheet", "file"),
    (r"stable|gyroscope|précis|precise|performance", "gauge"), (r"qualité|premium|quality", "award"),
    (r"maison|home|house", "house"), (r"retour|return", "rotate-ccw"), (r"paiement|payment|carte|card", "credit-card"),
    (r"service|support|client|customer", "headphones"), (r"recycl|écolo|eco", "recycle"),
    (r"chaud|chaleur|warm|heat", "flame"), (r"froid|frais|cold|cool", "snowflake"),
    (r"application|appli|app\b|téléphone|smartphone|phone", "smartphone"),
]


def benefit_icon(benefit: dict) -> str:
    """The benefit's icon: the one the generation chose when it exists, else one found from its words."""
    chosen = str(benefit.get("icon") or "").strip().lower()
    if chosen in BENEFIT_ICONS:
        return chosen
    text = " ".join(str(benefit.get(k) or "") for k in ("short_title", "description")).lower()
    return next((icon for words, icon in _ICON_WORDS if re.search(words, text)), "check")


def _plain(value) -> str:
    """Text for plain text settings: no HTML."""
    return " ".join(re.sub(r"<[^>]+>", " ", str(value or "")).split())


def _paragraph(value) -> str:
    """Text for richtext settings, which must start with a block tag."""
    value = _sanitize_richtext(str(value or "").strip())
    if not value or value.startswith(("<p", "<ul", "<ol", "<h")):
        return value
    return f"<p>{value}</p>"


class _Page:
    """One JSON file of the theme, read once and written once."""

    def __init__(self, structure: ThemeStructure, rel: str):
        self.path = structure.extract_dir / rel
        entry = structure.parsed_files.get(rel)
        self.data, self.comment, self.compact = entry if entry else (None, None, True)
        self.changed = False

    def section(self, section_id: str, section_type: str) -> dict | None:
        section = (self.data or {}).get("sections", {}).get(section_id)
        return section if section and section.get("type") == section_type else None

    def first(self, section_type: str) -> dict | None:
        sections = (self.data or {}).get("sections", {})
        order = (self.data or {}).get("order") or list(sections)
        return next((sections[s] for s in order if sections.get(s, {}).get("type") == section_type), None)

    def set(self, node: dict | None, key: str, value) -> None:
        """Write a setting. Empty values are written only for keys that hide an element when blank."""
        if node is None or value is None:
            return
        settings = node.setdefault("settings", {})
        if settings.get(key) != value:
            settings[key] = value
            self.changed = True

    def save(self) -> bool:
        if self.changed and self.data is not None:
            write_theme_json(self.path, self.data, self.comment, self.compact)
        return self.changed


def _blocks(section: dict | None, block_type: str) -> list[dict]:
    if not section:
        return []
    blocks = section.get("blocks") or {}
    return [blocks[b] for b in section.get("block_order") or list(blocks) if blocks.get(b, {}).get("type") == block_type]


# ── Colours ────────────────────────────────────────────────────────────────────
# Elite has no colour schemes like Story: seven plain colours. The colour editor shows
# them as one palette, with the editor's field names on the left.
ELITE_COLORS = {
    "background": "colors_background_1",
    "background_secondary": "colors_background_2",
    "text": "colors_text",
    "text_secondary": "colors_outline_button_labels",
    "accent-1": "colors_accent_1",
    "accent-2": "colors_accent_2",
    "button_label": "colors_solid_button_labels",
}
_ELITE_COLOR_LABELS = {"text_secondary": "Texte des boutons à contour", "button_label": "Texte des boutons pleins"}
_HEX = re.compile(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})")


def elite_colors(current: dict) -> dict | None:
    """Elite's colours in the colour editor's format, or None when the theme has none of them."""
    if not isinstance(current.get("colors_text"), str):
        return None
    settings = {field: current[key] for field, key in ELITE_COLORS.items() if isinstance(current.get(key), str)}
    return {"color_schemes": {"elite": {"settings": settings}}, "fixed": True, "labels": dict(_ELITE_COLOR_LABELS)}


def _apply_elite_colors(ed: Path, pf: dict, colors: dict) -> bool:
    """Write the edited palette back into Elite's seven colours."""
    rel = "config/settings_data.json"
    entry = pf.get(rel)
    schemes = colors.get("color_schemes") or {}
    if not entry or not schemes:
        return False
    data, comment, is_compact = entry
    cur = data.get("current") or {}
    if not isinstance(cur.get("colors_text"), str):
        return False
    user = (schemes.get("elite") or next(iter(schemes.values())) or {}).get("settings") or {}
    modified = False
    for field, key in ELITE_COLORS.items():
        value = user.get(field)
        if key not in cur or not isinstance(value, str) or not _HEX.fullmatch(value) or value == cur[key]:
            continue
        if key == "colors_accent_1":  # the checkout follows the main accent when it used it
            for checkout in ("checkout_accent_color", "checkout_button_color"):
                if str(cur.get(checkout, "")).lower() == str(cur[key]).lower():
                    cur[checkout] = value
        cur[key] = value
        modified = True
    if modified:
        write_theme_json(ed / rel, data, comment, is_compact)
        pf[rel] = (data, comment, is_compact)
    return modified


# ── Shared sections (home page and product page) ──────────────────────────────

def _write_advantage(page: _Page, section: dict | None, adv: dict, cta: str) -> None:
    """image-with-text-custom, rich-text or comparison-slider ← one advantage (title + text)."""
    if not section:
        return
    if section["type"] == "comparison-slider":
        page.set(section, "title", _plain(adv.get("title")))
        page.set(section, "text", _paragraph(adv.get("text")))
        return
    if section["type"] == "rich-text":
        for block in _blocks(section, "heading")[:1]:
            page.set(block, "heading", _paragraph(_inline(adv.get("title", ""))))
        for block in _blocks(section, "button")[:1]:
            page.set(block, "button_label", cta)
    else:  # image-with-text-custom
        for block in _blocks(section, "heading")[:1]:
            page.set(block, "eyebrow", "")
            page.set(block, "heading", _plain(adv.get("title")))
        for block in _blocks(section, "button")[:1]:
            page.set(block, "label", cta)
    for block in _blocks(section, "text")[:1]:
        page.set(block, "text", _paragraph(adv.get("text")))


def _write_benefits(page: _Page, section: dict | None, benefits: list[dict]) -> None:
    """icon-benefits ← the 3 benefits. No section title, as in Story."""
    if not section:
        return
    page.set(section, "heading", "")
    page.set(section, "subheading", "")
    for block, benefit in zip(_blocks(section, "benefit"), benefits):
        page.set(block, "title", _plain(benefit.get("title")))
        page.set(block, "description", _plain(benefit.get("text")))


def _write_comparison(page: _Page, section: dict | None, comparison: dict, store_name: str, language: str) -> None:
    """comparaison-table ← comparison: your store ✓ against the others ✗."""
    if not section or not comparison:
        return
    page.set(section, "heading", _plain(comparison.get("title")))
    page.set(section, "subheading", "")  # Story's comparison has no subtitle
    page.set(section, "col1_name", store_name)
    page.set(section, "col2_name", _fixed("others", language))
    page.set(section, "col3_name", "")
    for block, item in zip(_blocks(section, "row"), comparison.get("items", [])):
        page.set(block, "label", _plain(item.get("feature")))
        page.set(block, "col1_value", "check")
        page.set(block, "col2_value", "cross")
        page.set(block, "col3_value", "")


def _write_specs(page: _Page, section: dict | None, specs: dict) -> None:
    """Specifications-custom ← 4 specifications around the product picture."""
    if not section or not specs:
        return
    page.set(section, "heading", _paragraph(_plain(specs.get("title"))))
    page.set(section, "subheading", "")
    page.set(section, "description", "")
    for block, item in zip(_blocks(section, "spec"), specs.get("items", [])):
        page.set(block, "heading", _plain(item.get("title")))
        page.set(block, "text", _paragraph(_inline(item.get("description", ""))))


def _write_faq_image(page: _Page, section: dict | None, faq: dict) -> None:
    """faq-collapsible (FAQ with a picture) ← the same questions as the FAQ above it."""
    if not section or not faq:
        return
    page.set(section, "heading", _plain(faq.get("title")))
    for block, item in zip(_blocks(section, "row"), faq.get("items", [])[:FAQ_QUESTIONS]):
        page.set(block, "heading", _plain(item.get("question")))
        page.set(block, "row_content", _paragraph(item.get("answer")))


def _write_how_it_works(page: _Page, section: dict | None, how: dict) -> None:
    """elite-how-it-works ← badge, title, 4 steps, note."""
    if not section:
        return
    page.set(section, "badge", how["badge"])
    page.set(section, "heading", how["heading"])
    page.set(section, "note", how["note"])
    for block, step in zip(_blocks(section, "step"), how["steps"]):
        page.set(block, "title", step["title"])
        page.set(block, "text", step["text"])


def _write_bundle(page: _Page, block: dict | None, offer: dict, language: str) -> None:
    """The pack above the buy button: the style and the 2 or 3 offers chosen for the product.
    An offer the pack does not have gets the quantity 0, which hides it."""
    if block is None:
        return
    page.set(block, "layout", offer["style"])
    page.set(block, "headline", offer["headline"])
    page.set(block, "preselected", "2")
    page.set(block, "shipping_label", _fixed("free_shipping", language))
    for i in range(1, MAX_OFFERS + 1):
        option = offer["options"][i - 1] if i <= len(offer["options"]) else None
        page.set(block, f"option_{i}_quantity", option["quantity"] if option else 0)
        page.set(block, f"option_{i}_free", option["free"] if option else 0)
        page.set(block, f"option_{i}_discount", option["discount"] if option else 0)
        page.set(block, f"option_{i}_price", option["price"] if option else "")
        for key in ("title", "subtitle", "tag", "ribbon"):
            page.set(block, f"option_{i}_{key}", option[key] if option else "")
        page.set(block, f"option_{i}_free_shipping", bool(option) and offer["style"] == "gifts" and i > 1)


def _write_faq(page: _Page, section: dict | None, faq: dict) -> None:
    """faq-section ← the 5 questions, in one category (no tabs). No subtitle, as in Story."""
    if not section or not faq:
        return
    page.set(section, "heading", _plain(faq.get("title")))
    page.set(section, "subheading", "")
    for block in _blocks(section, "category")[:1]:
        page.set(block, "name", _plain(faq.get("title")))
    for block, item in zip(_blocks(section, "question"), faq.get("items", [])[:FAQ_QUESTIONS]):
        page.set(block, "question", _plain(item.get("question")))
        page.set(block, "answer", _paragraph(item.get("answer")))


def _write_logos(page: _Page, section: dict | None, label: str) -> None:
    """logo-marquee: Story's title ("Ils parlent de nous :" on the product page, none on the home page)."""
    page.set(section, "label", label)


def _write_review_heading(page: _Page, section: dict | None, heading: str) -> None:
    """Review sections: Story's title, no demo subtitle."""
    page.set(section, "heading", heading)
    if section and section.get("type") == "reviews-slider":
        page.set(section, "subheading", "")


# ── Example reviews ────────────────────────────────────────────────────────────
# The generated reviews are examples that show the store what its review sections look like.
# Each name carries the word "example" and no review is marked as verified, so that a shopper
# never takes them for real customers' reviews.
_EXAMPLE = {"fr": "exemple", "en": "example", "de": "Beispiel", "da": "eksempel", "sv": "exempel",
            "no": "eksempel", "fi": "esimerkki", "es": "ejemplo", "pt": "exemplo", "it": "esempio",
            "nl": "voorbeeld", "pl": "przykład", "ru": "пример"}
# Shopify documents at most 50 blocks per section and refuses a template over a limit at upload,
# so Story's 80 and 100 review cards are capped at 50 in Elite.
MAX_BLOCKS = 50
HOME_SLIDER_REVIEWS, HOME_REVIEWS, PRODUCT_REVIEWS = 30, MAX_BLOCKS, MAX_BLOCKS


def _example_reviews(reviews, language: str) -> list[dict]:
    mark = _EXAMPLE.get(language[:2].lower(), "example")
    out = []
    for review in reviews if isinstance(reviews, list) else []:
        if not isinstance(review, dict) or not _plain(review.get("text")):
            continue
        name = _plain(review.get("name"))
        try:
            stars = min(5, max(1, round(float(review.get("rating") or 5))))
        except (TypeError, ValueError):
            stars = 5
        out.append({"author": f"{name} ({mark})" if name else f"({mark})", "stars": stars,
                    "title": _plain(review.get("title")), "text": _plain(review.get("text"))})
    return out


def review_authors(all_results: dict, language: str) -> list[str]:
    """The reviewers' names as written in the theme: names, never translated by the language check."""
    reviews = (all_results.get("reviews") or {}).get("reviews")
    minis = (all_results.get("product_page") or {}).get("mini_reviews")
    items = [*(reviews if isinstance(reviews, list) else []), *(minis if isinstance(minis, list) else [])]
    names = [_plain(r.get("name")) for r in items if isinstance(r, dict) and r.get("name")]
    return list(dict.fromkeys([*names, *(r["author"] for r in _example_reviews(items, language))]))


def _write_reviews(page: _Page, section_id: str, section: dict | None, reviews: list[dict]) -> None:
    """One card per review, switched on; without reviews the section stays empty and off."""
    if section is None:
        return
    slider = section.get("type") == "reviews-slider"
    blocks, order = {}, []
    for i, review in enumerate(reviews, 1):
        if section.get("type") == "elite-reviews":
            block = {"type": "review", "settings": {"stars": review["stars"], "title": review["title"], "text": review["text"],
                                                    "author": review["author"], "verified": False}}
        elif slider:
            block = {"type": "text", "settings": {"rating": review["stars"], "author": review["author"], "verified": False,
                                                  "title": review["title"], "text": _paragraph(review["text"])}}
        else:
            block = {"type": "review", "settings": {"stars": review["stars"], "heading": review["title"], "text": review["text"],
                                                    "author": review["author"], "date": "", "verified": False}}
        blocks[f"{section_id}-review-{i}"] = block
        order.append(f"{section_id}-review-{i}")
    if section.get("blocks") != blocks or section.get("block_order") != order:
        section["blocks"], section["block_order"] = blocks, order
        page.changed = True
    if bool(section.get("disabled")) != (not blocks):
        if blocks:
            section.pop("disabled", None)
        else:
            section["disabled"] = True
        page.changed = True


def _write_mini_reviews(page: _Page, section: dict | None, minis, language: str) -> None:
    """The 3 short reviews under the buy button (Story's "review" block)."""
    for block in _blocks(section, "reviews")[:1]:
        items = _example_reviews(minis, language)[:3]
        for i in range(1, 4):
            item = items[i - 1] if i <= len(items) else None
            page.set(block, f"author_{i}", item["author"] if item else "")
            page.set(block, f"text_{i}", _paragraph(item["text"]) if item else "")
        if bool(block.get("disabled")) != (not items):
            if items:
                block.pop("disabled", None)
            else:
                block["disabled"] = True
            page.changed = True


def _all_reviews(home: _Page, product: _Page, reviews: list[dict], minis, language: str) -> None:
    _write_reviews(home, "photo-reviews", home.section("photo-reviews", "reviews-slider"), reviews[:HOME_SLIDER_REVIEWS])
    _write_reviews(home, "reviews", home.section("reviews", "reviews"), reviews[:HOME_REVIEWS])
    _write_reviews(product, "reviews", product.section("reviews", "elite-reviews"), reviews[:PRODUCT_REVIEWS])
    _write_mini_reviews(product, product.first("main-product"), minis, language)


def _cap_blocks(page: _Page) -> None:
    """Safety net: no section keeps more than MAX_BLOCKS blocks, the first ones in display order."""
    for section in ((page.data or {}).get("sections") or {}).values():
        blocks = section.get("blocks") if isinstance(section, dict) else None
        if not isinstance(blocks, dict) or len(blocks) <= MAX_BLOCKS:
            continue
        order = [b for b in section.get("block_order") or [] if b in blocks]
        keep = (order + [b for b in blocks if b not in order])[:MAX_BLOCKS]
        section["blocks"] = {b: blocks[b] for b in keep}
        section["block_order"] = [b for b in order if b in section["blocks"]]
        page.changed = True


# ── Pages ──────────────────────────────────────────────────────────────────────

def _home(page: _Page, hp: dict, faq: dict, store_name: str, language: str, ai_ui: dict, offer: dict) -> None:
    cta = _plain(hp.get("cta_button_text")) or default_cta(language)

    hero = page.section("hero", "slideshow")
    for slide in _blocks(hero, "slide")[:1]:
        page.set(slide, "heading", _plain(hp.get("slogan")))
        page.set(slide, "subheading", "")
        page.set(slide, "button_label", cta)

    _write_logos(page, page.section("logos", "logo-marquee"), "")
    reviews_title, reviews_two_title = review_headings(language, ai_ui)
    _write_review_heading(page, page.section("photo-reviews", "reviews-slider"), reviews_title)
    _write_review_heading(page, page.section("reviews", "reviews"), reviews_two_title)

    welcome = page.section("welcome", "rich-text")
    if hp.get("welcome"):
        for block in _blocks(welcome, "heading")[:1]:
            page.set(block, "heading", _paragraph(_inline(hp["welcome"].get("title", ""))))
        for block in _blocks(welcome, "text")[:1]:
            page.set(block, "text", _paragraph(hp["welcome"].get("text")))
        for block in _blocks(welcome, "button")[:1]:
            page.set(block, "button_label", cta)

    _write_benefits(page, page.section("benefits", "icon-benefits"), hp.get("benefits", []))
    slots = [page.section("advantage-1", "image-with-text-custom"), page.section("advantage-2", "image-with-text-custom"),
             page.section("advantage-3", "rich-text")]
    for section, adv in zip(slots, _distinct_advantages(hp, [0, 1, 2, 3, 4, 5, 6])):
        _write_advantage(page, section, adv, cta)
    _write_comparison(page, page.section("comparison", "comparaison-table"), hp.get("comparison", {}), store_name, language)
    _write_specs(page, page.section("specifications", "Specifications-custom"), hp.get("specs", {}))
    _write_faq(page, page.section("faq", "faq-section"), faq)
    _write_faq_image(page, page.section("faq-image", "faq-collapsible"), faq)
    _write_how_it_works(page, page.section("how-it-works", "elite-how-it-works"), offer["how_it_works"])


def _shipping_days(delay: str) -> int | None:
    """Days between "ready" and "delivered" in Elite's timeline, from the seller's delay ("3-5 jours")."""
    numbers = [int(n) for n in re.findall(r"\d+", delay or "")]
    if not numbers:
        return None
    return max(1, min(21, max(numbers) - 1))


def _product(page: _Page, pp: dict, hp: dict, faq: dict, ai_ui: dict, store_name: str,
             language: str, delivery_delay: str, return_days: str, product_name: str, offer: dict) -> None:
    cta = _plain(hp.get("cta_button_text")) or default_cta(language)
    main = page.section("main", "main-product")
    if main:
        for block in _blocks(main, "countdown_timer")[:1]:
            page.set(block, "title", _fixed("timer", language))
        for block in _blocks(main, "icon-with-text")[:1]:
            page.set(block, "heading_1", _fixed("guarantee_1", language))
            page.set(block, "heading_2", _fixed("guarantee_2", language))
            page.set(block, "heading_3", "")
        for block in _blocks(main, "text")[:1]:
            page.set(block, "text", _plain(pp.get("tagline")) or product_tagline(language, ai_ui) or product_tagline("en"))
        for block in _blocks(main, "buyers_chip")[:1]:
            page.set(block, "name", _fixed("buyers_name", language))
            page.set(block, "highlight_text", _fixed("buyers_count", language))
            page.set(block, "body_text", _fixed("buyers_text", language))
        benefits = [b for b in pp.get("product_benefits", []) if isinstance(b, dict) and _plain(b.get("short_title"))][:4]
        for block in _blocks(main, "emoji_benefits")[:1]:
            if benefits:
                page.set(block, "benefits", "".join(f"<p>✅ {_plain(b['short_title'])}</p>" for b in benefits))
        for block in _blocks(main, "elite_benefits")[:1]:
            for i in range(1, BENEFITS + 1):
                benefit = benefits[i - 1] if i <= len(benefits) else None
                page.set(block, f"benefit_{i}", _plain(benefit["short_title"]) if benefit else "")
                page.set(block, f"icon_{i}", benefit_icon(benefit) if benefit else "check")
        today, ready, delivered = delivery_steps(language, ai_ui)
        for block in _blocks(main, "delivery_timeline")[:1]:
            page.set(block, "heading", _fixed("delivery_estimate", language))
            page.set(block, "ordered_label", today)
            page.set(block, "ready_label", ready)
            page.set(block, "delivered_label", delivered)
            if _shipping_days(delivery_delay):
                page.set(block, "ready_days", 1)
                page.set(block, "shipping_days", _shipping_days(delivery_delay))
        h1, h2, h3 = _accordion_headings(pp, language, ai_ui)
        h4, text4 = delivery_accordion(language, delivery_delay, return_days, ai_ui)
        accordion = [
            (h1, (pp.get("product_description") or {}).get("text")),
            (h2, (pp.get("how_it_works") or {}).get("text")),
            (h3, (pp.get("adoption") or {}).get("text")),
            (h4, text4),
        ]
        for block in _blocks(main, "product_accordion")[:1]:
            for i, (heading, text) in enumerate(accordion, 1):
                if text:
                    page.set(block, f"heading_{i}", heading)
                    page.set(block, f"use_description_{i}", False)
                    page.set(block, f"content_{i}", _paragraph(text))
        for block in _blocks(main, "elite_bundle")[:1]:
            _write_bundle(page, block, offer, language)
        for block in _blocks(main, "elite_payment"):
            page.set(block, "heading", _fixed("secure_payment", language))

    ideas = _distinct_advantages(hp, [3, 4, 5, 6, 0, 1, 2])
    slots = [page.section("before-after", "comparison-slider"), page.section("advantage-4", "image-with-text-custom"),
             page.section("advantage-5", "image-with-text-custom"), page.section("advantage-6", "image-with-text-custom")]
    for section, adv in zip(slots, ideas):
        _write_advantage(page, section, adv, cta)

    _write_logos(page, page.section("logos", "logo-marquee"), marquee_heading(language, ai_ui))

    videos = page.section("videos", "ugc-videos")
    if videos:
        page.set(videos, "label", "")  # Story: the title only
        page.set(videos, "subheading", "")
        page.set(videos, "heading", _plain(pp.get("ugc_heading")) or None)
        for block in _blocks(videos, "video"):
            page.set(block, "product_name", product_name)

    _write_comparison(page, page.section("comparison", "comparaison-table"), hp.get("comparison", {}), store_name, language)
    _write_specs(page, page.section("specifications", "Specifications-custom"), pp.get("product_specs") or hp.get("specs", {}))
    _write_benefits(page, page.section("benefits", "icon-benefits"), hp.get("benefits", []))
    reviews = page.section("reviews", "elite-reviews")
    _write_review_heading(page, reviews, review_headings(language, ai_ui)[0])
    page.set(reviews, "more_label", _fixed("more_reviews", language))
    _write_faq(page, page.section("faq", "faq-section"), faq)
    _write_how_it_works(page, page.section("how-it-works", "elite-how-it-works"), offer["how_it_works"])


def _header(page: _Page, gt: dict, language: str, ai_ui: dict, offer: dict) -> None:
    """Announcement bar (the offer, said once) and the countdown under it."""
    banner = (offer["announcement"] or _plain((gt.get("header") or {}).get("announcement_marquee"))
              or recommendation_banner(language, ai_ui))
    for block in _blocks(page.first("announcement-bar"), "announcement")[:1]:
        page.set(block, "text", banner)
        page.set(block, "text_alignment", "center")
    for block in _blocks(page.first("horizontal-ticker"), "text"):  # theme made before the ticker was removed
        page.set(block, "title", banner)
    timer = page.first("countdown-section")
    if timer:
        page.set(timer, "heading", offer["timer"]["heading"])
        page.set(timer, "subtext", offer["timer"]["subtext"])
        page.set(timer, "button_label", offer["timer"]["button"] or default_cta(language))
        page.set(timer, "end_datetime", offer_end())
        page.set(timer, "ended_text", _fixed("timer_ended", language))
        for key in ("days", "hours", "minutes", "seconds"):
            page.set(timer, f"label_{key}", _fixed(f"timer_{key}", language))


def _footer(page: _Page, gt: dict, store_name: str, language: str, return_days: str) -> None:
    footer_texts = gt.get("footer") or {}
    footer = page.first("footer")
    if footer:
        page.set(footer, "branding_text", store_name)
        for block in _blocks(footer, "text")[:1]:
            page.set(block, "heading", "")
            if footer_texts.get("brand_text"):
                page.set(block, "subtext", _paragraph(footer_texts["brand_text"]))
        for block in _blocks(footer, "email_signup")[:1]:
            page.set(block, "heading", newsletter_heading(language, store_name, footer_texts))
            page.set(block, "subtext", _paragraph(footer_texts.get("newsletter_text")) or _fixed("newsletter_text", language))
        ai_menus = [_plain(h) for h in footer_texts.get("link_list_headings") or []]
        for i, block in enumerate(_blocks(footer, "link_list")):
            fixed_menu = _fixed(f"menu_{i + 1}", language) if f"menu_{i + 1}" in _FIXED else None
            page.set(block, "heading", (ai_menus[i] if i < len(ai_menus) and ai_menus[i] else None) or fixed_menu)

    # Story's 4 guarantees above the footer
    guarantees = page.section("footer-guarantees", "icon-benefits")
    ai_badges = [b for b in footer_texts.get("trust_badges") or [] if _plain(b.get("heading"))]
    fixed = _GUARANTEES["fr" if language[:2].lower() == "fr" else "en"]
    for i, block in enumerate(_blocks(guarantees, "benefit")[:4]):
        if i < len(ai_badges):
            title, text = _plain(ai_badges[i].get("heading")), _plain(ai_badges[i].get("description"))
        else:
            title, text = (part.format(store=store_name or "", days=return_days or "30") for part in fixed[i])
        page.set(block, "title", title)
        page.set(block, "description", text)


def _story(page: _Page, story: dict) -> None:
    timeline = page.first("timeline")
    if not timeline or not story:
        return
    page.set(timeline, "subheading", "")
    page.set(timeline, "heading", _plain(story.get("page_heading")))
    page.set(timeline, "description", _paragraph(_plain(story.get("page_subheading"))))
    for block, event in zip(_blocks(timeline, "event"), story.get("timeline_events", [])):
        page.set(block, "subheading", _plain(event.get("year")))
        page.set(block, "heading", _plain(event.get("heading")))
        page.set(block, "text", _paragraph(_plain(event.get("text"))))


def _tracking(page: _Page, language: str, ai_ui: dict) -> None:
    heading, description, button, _ = tracking_texts(language, ai_ui)
    section = page.first("track-order")
    page.set(section, "heading", heading)
    page.set(section, "text", _paragraph(description))
    page.set(section, "button_label", button)


def _contact(page: _Page, store_name: str, language: str) -> None:
    intro = page.first("rich-text")
    for block in _blocks(intro, "heading")[:1]:
        page.set(block, "heading", _fixed("contact_heading", language))
    for block in _blocks(intro, "text")[:1]:
        page.set(block, "text", _fixed("contact_text", language, store=store_name))
    page.set(page.first("contact-form"), "heading", _fixed("contact_form", language))


def _faq_page(page: _Page, faq: dict) -> None:
    section = page.first("collapsible-content")
    if not section or not faq:
        return
    page.set(section, "heading", _plain(faq.get("title")))
    for block, item in zip(_blocks(section, "collapsible_row"), faq.get("items", [])):
        page.set(block, "heading", _plain(item.get("question")))
        page.set(block, "row_content", _paragraph(item.get("answer")))


def apply_elite_texts(
    structure: ThemeStructure,
    all_results: dict,
    language: str = "fr",
    store_name: str = "",
    store_email: str = "",
    delivery_delay: str = "",
    return_policy_days: str = "30",
    product_name: str = "",
    marketing_offer: str = "",
    marketing_angles: str = "",
) -> set[str]:
    """Write the generated texts into an Elite theme. Returns the modified files."""
    ed: Path = structure.extract_dir
    modified: set[str] = set()
    colors = all_results.get("colors")
    if isinstance(colors, dict) and (_apply_elite_colors(ed, structure.parsed_files, colors)
                                     or _apply_colors(ed, structure.parsed_files, colors)):
        modified.add("config/settings_data.json")
    load_editable_files(structure)

    hp = all_results.get("homepage") or {}
    pp = all_results.get("product_page") or {}
    faq = (all_results.get("faq") or {}).get("faq") or {}
    gt = all_results.get("global_texts") or {}
    ai_ui = gt.get("ui") or {}

    offer = offer_texts(all_results, language, {"marketing_offer": marketing_offer, "marketing_angles": marketing_angles})
    pages = {rel: _Page(structure, rel) for rel in EDITABLE_JSON_FILES}
    if hp:
        _home(pages["templates/index.json"], hp, faq, store_name, language, ai_ui, offer)
    if pp or hp:
        _product(pages["templates/product.json"], pp, hp, faq, ai_ui, store_name, language,
                 delivery_delay, return_policy_days, product_name, offer)
    if gt or all_results.get("offer"):
        _header(pages["sections/header-group.json"], gt, language, ai_ui, offer)
        _footer(pages["sections/footer-group.json"], gt, store_name, language, return_policy_days)
    _all_reviews(pages["templates/index.json"], pages["templates/product.json"],
                 _example_reviews((all_results.get("reviews") or {}).get("reviews"), language),
                 pp.get("mini_reviews"), language)
    _story(pages["templates/page.story.json"], all_results.get("story_page") or {})
    _tracking(pages["templates/page.tracking.json"], language, ai_ui)
    _contact(pages["templates/page.contact.json"], store_name, language)
    _faq_page(pages["templates/page.faq.json"], faq)

    for rel, page in pages.items():
        _cap_blocks(page)
        if page.save():
            modified.add(rel)
    _switch_locale_files(ed, language)
    load_editable_files(structure)
    return modified
