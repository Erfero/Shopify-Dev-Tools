"""Elite theme (Classique 3.x, Lumen 4.x): the pages of the Story theme, rebuilt with Elite's sections.

The Story theme's own templates (theme_reference/templates) are read section by section, and what
they contain is applied to the Elite section that does the same job:
- the ORDER of the sections, and of the blocks of the product page,
- the NUMBER of items (benefits, comparison rows, specifications, questions, logos, videos),
- the LAYOUT: image on the left or on the right, number of columns, widths, heights, alignment,
  spacing, scrolling speed, buttons present or not, title size and style, fonts, page width.
Each theme keeps what is its own: Elite's colours, its card styles, its footer section.

    Story section                      Elite section
    ─────────────────────────────────  ─────────────────────────────────
    banner (slogan + button)           slideshow (one slide)
    marquee-logo                       logo-marquee
    rich-text                          rich-text
    icons (benefits)                   icon-benefits
    image-with-text                    image-with-text-custom
    comparaison-list                   comparaison-table
    specs                              Specifications-custom
    reviews / reviews-two              reviews-slider / reviews (example reviews, see elite_modifier)
    collapsible-content (FAQ)          faq-section
    main-product                       main-product (blocks in Story's order, see _shape_main_product)
    image-before-after                 comparison-slider
    ugc                                ugc-videos

    Header: announcement bar with the offer, then the countdown ("Conversion Timer Pro"), logo on the
    left as in Story; no search or account icon. Elite's scrolling ticker is removed.
    Footer: Story's 4 guarantees (icons) → icon-benefits above the footer; logo, brand text,
    newsletter and two menus in the footer. Pages: page.story → timeline, page.tracking → track-order.

Added to Story's pages at the seller's request (2026-12-10), with the code of elite_code:
"How it works" cards after the benefits (home) and after the 4th advantage (product), the FAQ with a
picture after the FAQ (same questions, the seller hides one of the two), product reviews in a grid,
the pack above the buy button and the payment icons under it. Every section has 32 px margins,
image-with-text pictures fill half the width (the product's own pictures keep Story's size) and texts centred.

Review sections are built with Story's layout, empty and off; elite_modifier fills them with the
generated example reviews (Story's numbers, marked as examples) and switches them on.
"""
import copy
import json
import logging
import re
from pathlib import Path

from datetime import date, timedelta

from app.services.theme.elite_code import install_elite_code
from app.utils.json_handler import read_theme_json, write_theme_json

logger = logging.getLogger(__name__)

_SIGNATURE_SECTIONS = (
    "Specifications-custom", "comparaison-table", "icon-benefits", "image-with-text-custom", "faq-section",
    "logo-marquee", "comparison-slider", "ugc-videos", "horizontal-ticker", "trust-barr", "timeline", "track-order",
)
_SCHEMA = re.compile(r"\{%-?\s*schema\s*-?%\}(.*?)\{%-?\s*endschema\s*-?%\}", re.DOTALL)
_STORY_TEMPLATES = Path(__file__).parent.parent.parent / "theme_reference" / "templates"

# Story section type → the Elite section that does the same job
STORY_TO_ELITE = {
    "banner": "slideshow", "marquee-logo": "logo-marquee", "rich-text": "rich-text", "icons": "icon-benefits",
    "image-with-text": "image-with-text-custom", "comparaison-list": "comparaison-table",
    "specs": "Specifications-custom", "reviews": "reviews-slider", "reviews-two": "reviews",
    "collapsible-content": "faq-section", "main-product": "main-product",
    "image-before-after": "comparison-slider", "ugc": "ugc-videos",
}

# (section id, Elite section type) of each page, in Story's order (checked against Story by the tests)
HOME_LAYOUT = [
    ("hero", "slideshow"),
    ("logos", "logo-marquee"),
    ("welcome", "rich-text"),
    ("benefits", "icon-benefits"),
    ("how-it-works", "elite-how-it-works"),
    ("advantage-1", "image-with-text-custom"),
    ("advantage-2", "image-with-text-custom"),
    ("comparison", "comparaison-table"),
    ("advantage-3", "rich-text"),
    ("specifications", "Specifications-custom"),
    ("photo-reviews", "reviews-slider"),
    ("reviews", "reviews"),
    ("faq", "faq-section"),
    ("faq-image", "faq-collapsible"),
]
PRODUCT_LAYOUT = [
    ("main", "main-product"),
    ("logos", "logo-marquee"),
    ("before-after", "comparison-slider"),
    ("advantage-4", "image-with-text-custom"),
    ("how-it-works", "elite-how-it-works"),
    ("videos", "ugc-videos"),
    ("comparison", "comparaison-table"),
    ("advantage-5", "image-with-text-custom"),
    ("specifications", "Specifications-custom"),
    ("advantage-6", "image-with-text-custom"),
    ("benefits", "icon-benefits"),
    ("reviews", "elite-reviews"),
    ("faq", "faq-section"),
]
REVIEW_SECTIONS = {"reviews", "reviews-slider", "elite-reviews"}
# Sections that Story does not have: they take no Story section in the page order
EXTRA_SECTIONS = {"elite-how-it-works", "faq-collapsible"}
# Story sections shown by another Elite section than STORY_TO_ELITE's (product reviews in a grid)
_STORY_MATCH = {"elite-reviews": {"reviews", "reviews-two"}}
HOW_IT_WORKS_STEPS = 4

# Items of a Story section → items of the Elite section: (Story block type, Elite block type)
_ITEMS = {
    "icon-benefits": ("icon", "benefit"), "comparaison-table": ("bullet", "row"), "Specifications-custom": ("spec", "spec"),
    "logo-marquee": ("marquee", "logo"), "ugc-videos": ("ugc", "video"), "faq-section": ("collapsible_row", "question"),
}
FAQ_QUESTIONS = 5

# Product page: Story block → Elite block. Story's first icon list is the product benefits, the second
# one the guarantees under the accordions.
_PRODUCT_BLOCKS = {
    "custom_liquid": "trustpilot_chip", "title": "title", "price": "price", "social_proof": "buyers_chip",
    "variant_picker": "variant_picker", "buy_buttons": "buy_buttons", "review": "reviews", "text": "text",
    "delivery_estimation": "delivery_timeline", "timer": "countdown_timer", "description-faq": "product_accordion",
}
_PRODUCT_ICON_LISTS = ("elite_benefits", "icon-with-text")  # elite_benefits: the tool's benefits with real icons

# Story's global design (config/settings_data.json of the Story theme)
STORY_DESIGN = {"type_header_font": "poppins_n4", "type_body_font": "poppins_n4", "heading_scale": 100,
                "body_scale": 100, "page_width": 1200}
STORY_TITLE_PX = 24          # Story's section titles (style 2: 2.4rem), straight, not italic
STORY_ITEM_TITLE_PX = 24     # titles of Story's icons (heading_font_size 24)
STORY_TIMER = {"timer_mode": "fixed", "fixed_hours": 0, "fixed_minutes": 5}   # Story's countdown: 5 minutes
STORY_HEADER = {"logo_position": "middle-left", "mobile_logo_position": "center", "sticky_header_type": "on-scroll-up"}
# Story's guarantees above the footer: 4 per row, truck / lock / return / chat icons
STORY_FOOTER_ICONS = {"slides_on_desktop": 4, "alignment": "center", "padding_top": 0, "padding_bottom": 24}
_FOOTER_ICONS = ("shipping", "lock", "refresh", "thumbs-up")
STORY_FOOTER = {"padding_top": 24, "padding_bottom": 24, "logo_width": 160}

# The seller's rules for every section (2026-12-10): 32 px margins, image-with-text pictures on half the width,
# centred texts, bigger logos. Applied after Story's layout, so they win over it. The product's own
# pictures keep Story's size: larger ones crop the seller's photos. The review carousel shows no
# photos (the seller's choice); every review section has a switch for them.
TOOL_PADDING = 32
_PADDINGS = ("padding_top", "padding_bottom", "padding_top_mobile", "padding_bottom_mobile")
TOOL_SETTINGS = {
    "image-with-text-custom": {"desktop_image_width": "medium"},
    "logo-marquee": {"logo_height": 80},
    "rich-text": {"content_alignment": "center"},
    "icon-benefits": {"text_alignment": "center"},
    "Specifications-custom": {"desktop_alignment": "center"},
    "reviews-slider": {"desktop_alignment": "center", "show_photos": True},
    "reviews": {"show_photos": False},
    "faq-collapsible": {"subheading": "", "description": "", "enable_image": True},
    "elite-reviews": {"columns_desktop": 3, "columns_mobile": "2", "text_alignment": "center", "show_photos": True},
    "elite-how-it-works": {"columns_desktop": 4, "text_alignment": "center"},
}
TOOL_BLOCKS = {
    # the pack decides what is bought: no "buy now" button that would skip it
    "main-product": {"title": {"title_alignment": "center"}, "buy_buttons": {"show_dynamic_checkout": False}},
}
TOOL_HEADER = {"show_search": False, "show_account": False}
OFFER_DAYS = 7  # the countdown ends a week after the theme is made; the seller sets their real end date


def offer_end(today: date | None = None) -> str:
    """End of the offer shown by the countdown, in the format of Elite's setting."""
    return f"{(today or date.today()) + timedelta(days=OFFER_DAYS):%Y-%m-%d} 23:59:00"


# ── Detection ──────────────────────────────────────────────────────────────────

def is_elite(ed: Path) -> bool:
    """True for every Elite theme variant (Classique, Lumen...)."""
    schema = ed / "config" / "settings_schema.json"
    try:
        info = json.loads(schema.read_text(encoding="utf-8-sig"))[0]
        if "ELITE" in str(info.get("theme_name", "")).upper():
            return True
    except (OSError, ValueError, IndexError, KeyError, AttributeError):
        pass
    sections = ed / "sections"
    return sections.is_dir() and all((sections / f"{name}.liquid").exists() for name in _SIGNATURE_SECTIONS)


# ── Story's templates ──────────────────────────────────────────────────────────

def story_sections(template: str) -> list[dict]:
    """The sections of Story's template ("index" or "product"), in Story's order, without the hidden ones."""
    try:
        data = json.loads((_STORY_TEMPLATES / f"{template}.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    sections = data.get("sections") or {}
    return [sections[s] for s in data.get("order") or list(sections)
            if isinstance(sections.get(s), dict) and not sections[s].get("disabled")]


def _story_blocks(story: dict | None) -> list[dict]:
    if not story:
        return []
    blocks = story.get("blocks") or {}
    return [blocks[b] for b in story.get("block_order") or list(blocks)
            if isinstance(blocks.get(b), dict) and not blocks[b].get("disabled")]


# ── Theme files ────────────────────────────────────────────────────────────────

def _schema(ed: Path, section_type: str) -> dict:
    path = ed / "sections" / f"{section_type}.liquid"
    try:
        match = _SCHEMA.search(path.read_text(encoding="utf-8", errors="replace"))
        return json.loads(match.group(1)) if match else {}
    except (OSError, ValueError):
        return {}


def _read(path: Path) -> tuple[dict, str | None, bool]:
    from app.utils.json_handler import detect_json_format
    data, comment = read_theme_json(path)
    return data, comment, detect_json_format(path)


class _Instances:
    """Elite sections as the theme uses them (with Elite's settings), found by type."""

    def __init__(self, ed: Path, templates: list[dict]):
        self.ed = ed
        self.by_type: dict[str, list[dict]] = {}
        for data in templates:
            for sid in data.get("order") or list(data.get("sections", {})):
                section = data.get("sections", {}).get(sid)
                if isinstance(section, dict) and section.get("type"):
                    self.by_type.setdefault(section["type"], []).append(section)

    def get(self, section_type: str) -> dict:
        """A copy of the theme's own section of this type, or the section's default preset."""
        found = self.by_type.get(section_type) or []
        enabled = [s for s in found if not s.get("disabled")]
        if enabled or found:
            return copy.deepcopy((enabled or found)[0])
        preset = (_schema(self.ed, section_type).get("presets") or [{}])[0]
        return {
            "type": section_type,
            "blocks": {
                f"block-{i}": {"type": b["type"], "settings": copy.deepcopy(b.get("settings", {}))}
                for i, b in enumerate(preset.get("blocks", []))
            },
            "block_order": [f"block-{i}" for i in range(len(preset.get("blocks", [])))],
            "settings": copy.deepcopy(preset.get("settings", {})),
        }


def _blocks(section: dict) -> list[dict]:
    blocks = section.get("blocks") or {}
    order = section.get("block_order") or list(blocks)
    return [blocks[b] for b in order if b in blocks]


def _with_blocks(section: dict, section_id: str, blocks: list[dict]) -> dict:
    """The section with exactly these blocks, under ids that are unique and stable."""
    counts: dict[str, int] = {}
    new_blocks, order = {}, []
    for block in blocks:
        counts[block["type"]] = counts.get(block["type"], 0) + 1
        block_id = f"{section_id}-{block['type'].replace('_', '-')}-{counts[block['type']]}"
        new_blocks[block_id] = copy.deepcopy(block)
        order.append(block_id)
    section = {k: v for k, v in section.items() if k not in ("blocks", "block_order")}
    section["blocks"], section["block_order"] = new_blocks, order
    return section


def _first(blocks: list[dict], block_type: str) -> list[dict]:
    return [b for b in blocks if b.get("type") == block_type][:1]


def _exactly(blocks: list[dict], block_type: str, count: int, preset: list[dict]) -> list[dict]:
    """`count` blocks of a type: the theme's own first, then copies (keeping their icons and styles)."""
    own = [b for b in blocks if b.get("type") == block_type] or [b for b in preset if b.get("type") == block_type]
    if not own:
        own = [{"type": block_type, "settings": {}}]
    return [copy.deepcopy(own[i] if i < len(own) else own[-1]) for i in range(count)]


# ── Settings: only values that Elite's schema accepts ─────────────────────────

def _specs(settings: list[dict]) -> dict[str, dict]:
    return {s["id"]: s for s in settings or [] if isinstance(s, dict) and s.get("id")}


def _accepted(spec: dict | None, value):
    """The value as Elite's setting accepts it (ranges are kept within their limits and steps), else None."""
    if spec is None or value is None:
        return None
    kind = spec.get("type")
    if kind in ("select", "radio"):
        return value if value in {o.get("value") for o in spec.get("options", [])} else None
    if kind == "checkbox":
        return value if isinstance(value, bool) else None
    if kind == "range":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        low, high, step = spec.get("min", value), spec.get("max", value), spec.get("step") or 1
        value = low + round((min(max(value, low), high) - low) / step) * step
        return int(value) if float(value).is_integer() else value
    return value


def _put(node: dict, specs: dict[str, dict], values: dict) -> None:
    settings = node.setdefault("settings", {})
    for key, value in values.items():
        accepted = _accepted(specs.get(key), value)
        if accepted is not None:
            settings[key] = accepted


def _block_specs(schema: dict, block_type: str) -> dict[str, dict]:
    return _specs(next((b.get("settings") for b in schema.get("blocks", []) if b.get("type") == block_type), []))


# ── Story's layout → Elite's settings ─────────────────────────────────────────

_HEIGHTS = {"adapt": "adapt_image", "one_third": "small", "one_half": "medium", "two_thirds": "large", "full": "large"}
_HEADING_SIZES = {"1": "h1", "2": "h2", "3": "h2"}


def _title() -> dict:
    """Section titles as in Story: straight, Story's size."""
    return {"heading_style": "normal", "heading_size": STORY_TITLE_PX}


def _story_layout(elite_type: str, story: dict) -> tuple[dict, dict[str, dict]]:
    """Settings of the Elite section, and of its blocks by type, that copy the Story section's layout."""
    s = story.get("settings") or {}
    heading = next((b.get("settings", {}) for b in _story_blocks(story) if b.get("type") == "heading"), {})
    pad = {"padding_top": s.get("padding_top"), "padding_bottom": s.get("padding_bottom")}
    pad_mobile = {"padding_top_mobile": s.get("padding_top_sm"), "padding_bottom_mobile": s.get("padding_bottom_sm")}

    if elite_type == "slideshow":
        place = s.get("desktop_content_position") or "middle"
        row, _, column = place.partition("_")
        mobile_column = (s.get("mobile_content_position") or place).partition("_")[2] or "center"
        return ({"layout": "full_bleed" if "full" in (s.get("layout"), s.get("layout_width")) else "grid",
                 "slide_height": _HEIGHTS.get(s.get("height")), "auto_rotate": False},
                {"slide": {"box_align": f"{row}-{column or 'center'}", "text_alignment": column or "center",
                           "text_alignment_mobile": mobile_column,
                           "show_text_box": s.get("content_background_behavior") not in (None, "transparent"),
                           "image_overlay_opacity": s.get("image_overlay_opacity"),
                           "color_scheme": "inverse" if s.get("text_color") == "background" else "background-1",
                           "heading_size": _HEADING_SIZES.get(heading.get("heading_style"), "h1")}})
    if elite_type == "logo-marquee":
        return {"speed": s.get("delay"), "logo_gap": s.get("gap"), "grayscale": False, "logo_opacity": 100, **pad}, {}
    if elite_type == "rich-text":
        return ({"content_alignment": s.get("alignment"), "desktop_content_position": "center",
                 "full_width": s.get("layout_width") == "full", **pad},
                {"heading": {"heading_size": _HEADING_SIZES.get(heading.get("heading_style"), "h2")}})
    if elite_type == "icon-benefits":
        return ({"columns": s.get("slides_on_desktop"), "text_alignment": "left" if s.get("alignment") == "left" else "center",
                 "card_title_size": STORY_ITEM_TITLE_PX, **_title(), **pad},
                {"benefit": {"icon": "check"}} if all(b.get("settings", {}).get("icon") == "check_mark"
                                                      for b in _story_blocks(story)) else {})
    if elite_type == "image-with-text-custom":
        return ({"desktop_image_placement": "image_first" if s.get("layout") == "image_first" else "image_second",
                 "desktop_image_width": s.get("desktop_image_width"), "image_height": s.get("height"),
                 "layout_style": s.get("layout_style"), "layout_width": s.get("layout_width"),
                 "enable_animations": s.get("enable_animations"), "animation_style": s.get("animation"),
                 "hide_desktop": s.get("hide_desktop"), "hide_mobile": s.get("hide_mobile"), **pad, **pad_mobile}, {})
    if elite_type in ("comparaison-table", "faq-section", "ugc-videos"):
        return {**_title(), **pad}, {}
    if elite_type == "Specifications-custom":
        return ({"arrow_style": s.get("arrow"), "desktop_alignment": s.get("alignment"),
                 "heading_style": "style_1" if s.get("heading_style") == "1" else "style_2",
                 "layout_width": "full_width" if s.get("layout_width") == "full" else "page_width",
                 "enable_animations": s.get("enable_animations"),
                 "animation_style": str(s.get("animation") or "").replace("-", "_"), **pad}, {})
    if elite_type == "comparison-slider":
        return ({"layout": "slider_first" if s.get("layout") == "image_first" else "slider_second",
                 "heading_size": _HEADING_SIZES.get(heading.get("heading_style"), "h2"), **pad}, {})
    if elite_type == "reviews-slider":  # Story has no "write a review" button
        return ({"enable_rating": s.get("enable_rating"), "desktop_alignment": "center", "enable_write_review": False,
                 "heading_style": "style-1" if s.get("heading_style") == "1" else "style-2", **pad}, {})
    if elite_type == "reviews":
        # no invented rating or review count, no "see all" button (Story has none)
        return {**_title(), "show_rating_summary": False, "button_text": "", **pad}, {}
    if elite_type == "main-product":
        return ({"media_size": s.get("product_style"), "image_zoom": "lightbox" if s.get("enable_zoom") else "none", **pad},
                {"countdown_timer": STORY_TIMER, "text": {"text_style": "body"},
                 "icon-with-text": {"layout": "horizontal", "icon_1": "check_mark", "icon_2": "check_mark", "icon_3": "check_mark"}})
    return {}, {}


def _tool_layout(ed: Path, section: dict) -> None:
    """The seller's own rules, on top of Story's layout."""
    schema = _schema(ed, section["type"])
    specs = _specs(schema.get("settings"))
    _put(section, specs, {**{key: TOOL_PADDING for key in _PADDINGS if key in specs},
                          **TOOL_SETTINGS.get(section["type"], {})})
    for block in (section.get("blocks") or {}).values():
        values = TOOL_BLOCKS.get(section["type"], {}).get(block.get("type"))
        if values:
            _put(block, _block_specs(schema, block["type"]), values)


def _apply_layout(ed: Path, section: dict, story: dict | None) -> None:
    if not story:
        return
    schema = _schema(ed, section["type"])
    section_values, block_values = _story_layout(section["type"], story)
    _put(section, _specs(schema.get("settings")), section_values)
    for block in (section.get("blocks") or {}).values():
        if block.get("type") in block_values:
            _put(block, _block_specs(schema, block["type"]), block_values[block["type"]])


# ── Sections ───────────────────────────────────────────────────────────────────

def _story_items(story: dict | None, story_type: str, default: int) -> int:
    count = sum(1 for b in _story_blocks(story) if b.get("type") == story_type)
    return count or default


def _shape(ed: Path, section_id: str, section: dict, story: dict | None) -> dict:
    """The Elite section with Story's blocks (same pieces, same number of items) and Story's layout."""
    stype = section["type"]
    blocks = _blocks(section)
    preset_blocks = (_schema(ed, stype).get("presets") or [{}])[0].get("blocks", [])
    if stype == "slideshow":
        shaped = _first(blocks, "slide") or [{"type": "slide", "settings": {}}]
    elif stype in ("rich-text", "image-with-text-custom"):
        wanted = [b["type"] for b in _story_blocks(story) if b.get("type") in ("heading", "text", "button")]
        wanted = wanted or ["heading", "text", "button"]
        shaped = [(_first(blocks, t) or _first(preset_blocks, t) or [{"type": t, "settings": {}}])[0] for t in wanted]
    elif stype in _ITEMS:
        story_type, block_type = _ITEMS[stype]
        defaults = {"faq-section": FAQ_QUESTIONS, "icon-benefits": 3, "comparaison-table": 5, "Specifications-custom": 4}
        count = _story_items(story, story_type, defaults.get(stype, len([b for b in blocks if b.get("type") == block_type])))
        shaped = _exactly(blocks, block_type, count, preset_blocks)
        if stype == "faq-section":
            shaped = _exactly(blocks, "category", 1, preset_blocks) + shaped
    elif stype in REVIEW_SECTIONS:
        shaped = []  # filled with the example reviews by elite_modifier
    elif stype == "elite-how-it-works":
        shaped = _exactly(blocks, "step", HOW_IT_WORKS_STEPS, preset_blocks)
    elif stype == "faq-collapsible":
        shaped = _exactly(blocks, "row", FAQ_QUESTIONS, preset_blocks)
    elif stype == "main-product":
        section = _shape_main_product(ed, section, story)
        _apply_layout(ed, section, story)
        _tool_layout(ed, section)
        return section
    else:
        shaped = blocks
    section = _with_blocks(section, section_id, shaped)
    if stype in REVIEW_SECTIONS:
        section["disabled"] = True
    else:
        section.pop("disabled", None)
    _apply_layout(ed, section, story)
    _tool_layout(ed, section)
    return section


def _shape_main_product(ed: Path, section: dict, story: dict | None) -> dict:
    """Elite's product blocks in Story's order.

    Story → Elite: Trustpilot line → trustpilot_chip, title, price, social proof → buyers_chip,
    benefits → elite_benefits (Elite's emoji_benefits, switched off), variant picker, buy buttons, 3 mini reviews → reviews (off until
    elite_modifier writes them), tagline → text, delivery estimation → delivery_timeline, timer → countdown_timer,
    accordions → product_accordion, guarantees → icon-with-text.
    Elite blocks that Story does not have (stock, payment icons, bundles...) are kept, switched off,
    after Story's blocks.
    """
    section = copy.deepcopy(section)
    blocks = section.get("blocks") or {}
    order = [b for b in (section.get("block_order") or list(blocks)) if b in blocks]
    allowed = {b.get("type") for b in _schema(ed, "main-product").get("blocks", [])}

    free: dict[str, list[str]] = {}
    for block_id in sorted(order, key=lambda b: bool(blocks[b].get("disabled"))):  # enabled ones first
        free.setdefault(blocks[block_id].get("type"), []).append(block_id)

    story_order, icon_lists = [], 0
    for story_block in _story_blocks(story):
        story_type = story_block.get("type")
        if story_type == "icon-with-text":
            elite_type = _PRODUCT_ICON_LISTS[min(icon_lists, len(_PRODUCT_ICON_LISTS) - 1)]
            icon_lists += 1
        else:
            elite_type = _PRODUCT_BLOCKS.get(story_type)
        if elite_type == "elite_benefits" and allowed and elite_type not in allowed:
            elite_type = "emoji_benefits"  # a theme whose product section the tool could not change
        if not elite_type or (allowed and elite_type not in allowed):
            continue
        if free.get(elite_type):
            block_id = free[elite_type].pop(0)
        else:
            block_id = f"story-{elite_type.replace('_', '-')}-{len(story_order) + 1}"
            blocks[block_id] = {"type": elite_type, "settings": {}}
        blocks[block_id].pop("disabled", None)
        if elite_type == "reviews":
            blocks[block_id]["disabled"] = True  # on once elite_modifier writes the mini reviews
        story_order.append(block_id)

    if not story_order:  # no Story template: Elite's own blocks, as they are
        return section
    # The pack right above the buy button, the payment icons right under it
    buy = next((i for i, b in enumerate(story_order) if blocks[b].get("type") == "buy_buttons"), None)
    if buy is not None and allowed >= {"elite_bundle", "elite_payment"}:
        for block_id, block_type, at in (("elite-bundle", "elite_bundle", buy), ("elite-payment", "elite_payment", buy + 2)):
            own = next((b for b in order if blocks[b].get("type") == block_type), None)
            block_id = own or block_id
            blocks.setdefault(block_id, {"type": block_type, "settings": {}}).pop("disabled", None)
            if block_id in story_order:
                story_order.remove(block_id)
            story_order.insert(at, block_id)
    rest = [b for b in order if b not in story_order]
    for block_id in rest:
        if blocks[block_id].get("type") != "@app":
            blocks[block_id]["disabled"] = True
    section["blocks"], section["block_order"] = blocks, story_order + rest
    section.pop("disabled", None)
    return section


def _matches(story_section: dict, section_type: str) -> bool:
    story_type = story_section.get("type")
    return STORY_TO_ELITE.get(story_type) == section_type or story_type in _STORY_MATCH.get(section_type, ())


def _layout(instances: _Instances, ed: Path, layout: list[tuple[str, str]], original: dict, template: str) -> dict:
    story = story_sections(template)
    sections, order = {}, []
    position = 0  # next Story section; the added sections take none
    for section_id, section_type in layout:
        story_section = None
        if section_type not in EXTRA_SECTIONS:
            story_section = story[position] if position < len(story) else None
            position += 1
            if story_section and not _matches(story_section, section_type):
                logger.warning("Elite rebuild: Story's %s does not match %s", story_section.get("type"), section_type)
                story_section = None
        if not (ed / "sections" / f"{section_type}.liquid").exists():
            logger.warning("Elite rebuild: section %s missing from this theme, skipped", section_type)
            continue
        sections[section_id] = _shape(ed, section_id, instances.get(section_type), story_section)
        order.append(section_id)
    rebuilt = {k: v for k, v in original.items() if k not in ("sections", "order")}
    rebuilt["sections"], rebuilt["order"] = sections, order
    return rebuilt


# ── Header, footer, global design ─────────────────────────────────────────────

def _countdown(ed: Path) -> dict:
    """Elite's "Conversion Timer Pro" with the tool's margins; elite_modifier writes the offer in it."""
    schema = _schema(ed, "countdown-section")
    section = {"type": "countdown-section", "settings": {}}
    _put(section, _specs(schema.get("settings")), {"end_datetime": offer_end(), **{k: TOOL_PADDING for k in _PADDINGS}})
    return section


def _ensure_header(ed: Path) -> bool:
    """Announcement bar, then the countdown, then the header with the logo where Story puts it.

    Elite's scrolling ticker repeated one sentence across the whole page: the seller wants it gone,
    the announcement bar says it once.
    """
    path = ed / "sections" / "header-group.json"
    if not path.exists():
        return False
    data, comment, compact = _read(path)
    sections = data.setdefault("sections", {})
    order = data.setdefault("order", list(sections))
    header = next((s for s in sections.values() if s.get("type") == "header"), None)
    if header is None:
        return False
    before = json.dumps(data, sort_keys=True)
    for sid in [sid for sid, s in sections.items() if s.get("type") == "horizontal-ticker"]:
        sections.pop(sid)
        if sid in order:
            order.remove(sid)

    bar_id = next((sid for sid in order if sections.get(sid, {}).get("type") == "announcement-bar"), None)
    if bar_id is None and (ed / "sections" / "announcement-bar.liquid").exists():
        bar_id = "announcement-bar"
        sections[bar_id] = {"type": "announcement-bar", "settings": {}}
        order.insert(0, bar_id)
    if bar_id is not None:
        bar = sections[bar_id]
        bar.pop("disabled", None)
        if not _blocks(bar):
            bar["blocks"] = {f"{bar_id}-0": {"type": "announcement", "settings": {}}}
            bar["block_order"] = [f"{bar_id}-0"]
        else:  # one message, no rotation
            first = (bar.get("block_order") or list(bar["blocks"]))[0]
            bar["blocks"] = {first: bar["blocks"][first]}
            bar["block_order"] = [first]

    if (ed / "sections" / "countdown-section.liquid").exists() and not any(
            s.get("type") == "countdown-section" for s in sections.values()):
        sections["offer-timer"] = _countdown(ed)
        at = order.index(bar_id) + 1 if bar_id in order else 0
        order.insert(at, "offer-timer")

    _put(header, _specs(_schema(ed, "header").get("settings")), {**STORY_HEADER, **TOOL_HEADER})
    if json.dumps(data, sort_keys=True) == before:
        return False
    write_theme_json(path, data, comment, compact)
    return True


def _footer_icons(ed: Path, instances: _Instances) -> dict:
    """Story's 4 guarantees above the footer, as an Elite icon-benefits section."""
    section = instances.get("icon-benefits")
    preset = (_schema(ed, "icon-benefits").get("presets") or [{}])[0].get("blocks", [])
    items = _exactly(_blocks(section), "benefit", len(_FOOTER_ICONS), preset)
    for block, icon in zip(items, _FOOTER_ICONS):
        block.setdefault("settings", {})["icon"] = icon
    section = _with_blocks(section, "footer-guarantees", items)
    section.pop("disabled", None)
    specs = _specs(_schema(ed, "icon-benefits").get("settings"))
    _put(section, specs, {"heading": "", "subheading": ""})
    _put(section, specs, _story_layout("icon-benefits", {"settings": STORY_FOOTER_ICONS})[0])
    return section


def _ensure_footer(ed: Path, instances: _Instances) -> bool:
    """Story's footer: guarantees above it, then logo, brand text, newsletter and two menus."""
    path = ed / "sections" / "footer-group.json"
    if not path.exists() or not (ed / "sections" / "icon-benefits.liquid").exists():
        return False
    data, comment, compact = _read(path)
    before = json.dumps(data, sort_keys=True)
    sections = data.setdefault("sections", {})
    order = data.setdefault("order", list(sections))
    for sid in [s for s in order if s == "trust-badges"]:  # Elite trust bar added by an older version of the tool
        order.remove(sid)
        sections.pop(sid, None)
    if "footer-guarantees" not in sections:
        sections["footer-guarantees"] = _footer_icons(ed, instances)
        footer_index = next((i for i, sid in enumerate(order) if sections.get(sid, {}).get("type") == "footer"), len(order))
        order.insert(footer_index, "footer-guarantees")

    if sections.get("footer-guarantees", {}).get("type") == "icon-benefits":
        _tool_layout(ed, sections["footer-guarantees"])
    footer = next((s for s in sections.values() if s.get("type") == "footer"), None)
    if footer is not None:
        schema = _schema(ed, "footer")
        _put(footer, _specs(schema.get("settings")), {k: TOOL_PADDING for k in ("padding_top", "padding_bottom")})
        own = _blocks(footer)
        pick = lambda t: copy.deepcopy((_first(own, t) or [{"type": t, "settings": {}}])[0])
        menus = [b for b in own if b.get("type") == "link_list"]
        menu = lambda i: copy.deepcopy(menus[i] if i < len(menus) else (menus[0] if menus else {"type": "link_list", "settings": {}}))
        image, text, signup, menu_1, menu_2 = pick("image"), pick("text"), pick("email_signup"), menu(0), menu(1)
        # the logo alone on its row, centred, then 4 columns as in Story
        _put(image, _block_specs(schema, "image"), {"alignment": "center", "image_width": STORY_FOOTER["logo_width"],
                                                     "width_desktop": 12, "width_mobile": "2"})
        for block, mobile in ((text, "2"), (signup, "2"), (menu_1, "1"), (menu_2, "1")):
            _put(block, _block_specs(schema, block["type"]), {"width_desktop": 3, "width_mobile": mobile})
        _put(menu_1, _block_specs(schema, "link_list"), {"menu": "main-menu"})
        _put(menu_2, _block_specs(schema, "link_list"), {"menu": "footer"})
        apps = [b for b in own if b.get("type") == "@app"]
        rebuilt = _with_blocks(footer, "footer", [image, text, signup, menu_1, menu_2] + apps)
        footer.clear()
        footer.update(rebuilt)

    if json.dumps(data, sort_keys=True) == before:
        return False
    write_theme_json(path, data, comment, compact)
    return True


def _ensure_design(ed: Path) -> bool:
    """Story's fonts, title size and page width."""
    path = ed / "config" / "settings_data.json"
    if not path.exists():
        return False
    try:
        schema = json.loads((ed / "config" / "settings_schema.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    specs = _specs([s for group in schema if isinstance(group, dict) for s in group.get("settings", [])])
    data, comment, compact = _read(path)
    current = data.get("current")
    if not isinstance(current, dict):
        return False
    before = json.dumps(current, sort_keys=True)
    _put({"settings": current}, specs, STORY_DESIGN)
    if json.dumps(current, sort_keys=True) == before:
        return False
    write_theme_json(path, data, comment, compact)
    return True


def _ensure_page(ed: Path, name: str, section: dict) -> bool:
    """Create a page template (page.story, page.tracking) the theme does not ship."""
    path = ed / "templates" / f"page.{name}.json"
    if path.exists() or not (ed / "sections" / f"{section['type']}.liquid").exists():
        return False
    write_theme_json(path, {"sections": {"main": section}, "order": ["main"]}, None, True)
    return True


def _ensure_faq_page(ed: Path) -> bool:
    path = ed / "templates" / "page.faq.json"
    if not path.exists():
        return False
    data, comment, compact = _read(path)
    section = next((s for s in data.get("sections", {}).values() if s.get("type") == "collapsible-content"), None)
    if section is None:
        return False
    rows = [b for b in _blocks(section) if b.get("type") == "collapsible_row"]
    if len(rows) == FAQ_QUESTIONS:
        return False
    sid = next(k for k, v in data["sections"].items() if v is section)
    data["sections"][sid] = _with_blocks(section, sid, _exactly(rows, "collapsible_row", FAQ_QUESTIONS, []))
    write_theme_json(path, data, comment, compact)
    return True


def rebuild_elite_structure(ed: Path) -> set[str]:
    """Give an Elite theme the Story page structure and layout. Returns the modified files."""
    templates = {name: ed / "templates" / f"{name}.json" for name in ("index", "product")}
    loaded = {name: _read(path) for name, path in templates.items() if path.exists()}
    instances = _Instances(ed, [entry[0] for entry in loaded.values()])
    modified: set[str] = install_elite_code(ed)

    for name, layout in (("index", HOME_LAYOUT), ("product", PRODUCT_LAYOUT)):
        if name not in loaded:
            continue
        data, comment, compact = loaded[name]
        write_theme_json(templates[name], _layout(instances, ed, layout, data, name), comment, compact)
        modified.add(f"templates/{name}.json")

    if _ensure_header(ed):
        modified.add("sections/header-group.json")
    if _ensure_footer(ed, instances):
        modified.add("sections/footer-group.json")
    if _ensure_design(ed):
        modified.add("config/settings_data.json")
    timeline = _with_blocks(instances.get("timeline"), "main", [{"type": "event", "settings": {}} for _ in range(5)])
    if _ensure_page(ed, "story", timeline):
        modified.add("templates/page.story.json")
    if _ensure_page(ed, "tracking", {"type": "track-order", "settings": {}}):
        modified.add("templates/page.tracking.json")
    if _ensure_faq_page(ed):
        modified.add("templates/page.faq.json")
    return modified | _uncropped(ed)


# Settings that make Elite crop pictures to a frame (the seller's rule, 2026-12-11: never cropped), and the
# value that shows the whole picture. Elite's own product template fills the photo frame ("cover"), which cuts
# the photos; "contain" shows them whole. The product photos keep Elite's size and its limit to the screen's
# height (the seller: "ramène ça à sa taille normale").
UNCROPPED = {"image_ratio": "adapt", "media_fit": "contain"}


def _uncropped(ed: Path) -> set[str]:
    """Every template shows its pictures whole, at their own shape. Returns the modified files."""
    modified = set()
    for path in sorted((ed / "templates").glob("*.json")):
        try:
            data, comment, compact = _read(path)
        except (OSError, ValueError):
            continue
        changed = False
        for section in (data.get("sections") or {}).values():
            if not isinstance(section, dict) or not section.get("type"):
                continue
            specs = _specs(_schema(ed, section["type"]).get("settings"))
            settings = section.get("settings") or {}
            # also when the setting is missing from the template: the schema's default may crop
            wanted = {k: v for k, v in UNCROPPED.items() if k in specs and settings.get(k) != v}
            if not wanted:
                continue
            before = dict(settings)
            _put(section, specs, wanted)
            changed |= section["settings"] != before
        if changed:
            write_theme_json(path, data, comment, compact)
            modified.add(f"templates/{path.name}")
    return modified
