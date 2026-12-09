"""Puts the generated texts into an Elite theme rebuilt by elite_structure.

Same content as for the Story theme (see theme_modifier), written into the matching Elite sections,
with Story's own fixed texts where Story has them. The layout comes from elite_structure.
"""
import logging
import re
from pathlib import Path

from app.prompts.global_texts import product_tagline, recommendation_banner
from app.services.theme.elite_structure import FAQ_QUESTIONS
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
# Story's numbers of review cards: home "reviews" 30, home "reviews-two" 80, product "reviews" 100
# (Story's product section shows its first 20 reviews twice: 20 photo cards + 80 text cards).
HOME_SLIDER_REVIEWS, HOME_REVIEWS, PRODUCT_REVIEWS, PRODUCT_REPEATED = 30, 80, 80, 20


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
        if slider:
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
    _write_reviews(product, "reviews", product.section("reviews", "reviews-slider"),
                   reviews[:PRODUCT_REVIEWS] + reviews[:PRODUCT_REPEATED])
    _write_mini_reviews(product, product.first("main-product"), minis, language)


# ── Pages ──────────────────────────────────────────────────────────────────────

def _home(page: _Page, hp: dict, faq: dict, store_name: str, language: str, ai_ui: dict) -> None:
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


def _shipping_days(delay: str) -> int | None:
    """Days between "ready" and "delivered" in Elite's timeline, from the seller's delay ("3-5 jours")."""
    numbers = [int(n) for n in re.findall(r"\d+", delay or "")]
    if not numbers:
        return None
    return max(1, min(21, max(numbers) - 1))


def _product(page: _Page, pp: dict, hp: dict, faq: dict, ai_ui: dict, store_name: str,
             language: str, delivery_delay: str, return_days: str, product_name: str) -> None:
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
        benefits = [b.get("short_title") for b in pp.get("product_benefits", [])[:4] if b.get("short_title")]
        for block in _blocks(main, "emoji_benefits")[:1]:
            if benefits:
                page.set(block, "benefits", "".join(f"<p>✅ {_plain(b)}</p>" for b in benefits))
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
    _write_review_heading(page, page.section("reviews", "reviews-slider"), review_headings(language, ai_ui)[0])
    _write_faq(page, page.section("faq", "faq-section"), faq)


def _header(page: _Page, gt: dict, language: str, ai_ui: dict) -> None:
    ticker = page.first("horizontal-ticker")
    banner = _plain((gt.get("header") or {}).get("announcement_marquee")) or recommendation_banner(language, ai_ui)
    for block in _blocks(ticker, "text"):
        page.set(block, "title", banner)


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

    pages = {rel: _Page(structure, rel) for rel in EDITABLE_JSON_FILES}
    if hp:
        _home(pages["templates/index.json"], hp, faq, store_name, language, ai_ui)
    if pp or hp:
        _product(pages["templates/product.json"], pp, hp, faq, ai_ui, store_name, language,
                 delivery_delay, return_policy_days, product_name)
    if gt:
        _header(pages["sections/header-group.json"], gt, language, ai_ui)
        _footer(pages["sections/footer-group.json"], gt, store_name, language, return_policy_days)
    _all_reviews(pages["templates/index.json"], pages["templates/product.json"],
                 _example_reviews((all_results.get("reviews") or {}).get("reviews"), language),
                 pp.get("mini_reviews"), language)
    _story(pages["templates/page.story.json"], all_results.get("story_page") or {})
    _tracking(pages["templates/page.tracking.json"], language, ai_ui)
    _contact(pages["templates/page.contact.json"], store_name, language)
    _faq_page(pages["templates/page.faq.json"], faq)

    for rel, page in pages.items():
        if page.save():
            modified.add(rel)
    _switch_locale_files(ed, language)
    load_editable_files(structure)
    return modified
