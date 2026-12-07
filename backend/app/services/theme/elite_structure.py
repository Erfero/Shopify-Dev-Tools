"""Elite theme (Classique 3.x, Lumen 4.x): the page structure of the Story theme, built with Elite's sections.

Every page keeps the order of sections used for Story. Each Story section is replaced by the Elite
section that does the same job, taken from the theme itself so that it keeps Elite's design
(colours, fonts, layout). Nothing is copied from Story's settings.

    Story section                      Elite section
    ─────────────────────────────────  ─────────────────────────────────
    Home page
    banner (slogan + button)           slideshow (one slide)
    marquee-logo                       logo-marquee
    rich-text (welcome)                rich-text
    icons (3 benefits)                 icon-benefits
    image-with-text ×2                 image-with-text-custom ×2
    comparaison-list                   comparaison-table
    rich-text (advantage)              rich-text
    specs                              Specifications-custom
    reviews / reviews-two              reviews-slider / reviews (disabled, empty)
    collapsible-content (FAQ)          faq-section

    Product page
    main-product                       main-product (Elite blocks, see _shape_main_product)
    marquee-logo                       logo-marquee
    image-before-after                 comparison-slider
    image-with-text                    image-with-text-custom
    ugc                                ugc-videos
    comparaison-list                   comparaison-table
    image-with-text ×2, specs          image-with-text-custom ×2, Specifications-custom
    icons                              icon-benefits
    reviews                            reviews (disabled, empty)
    collapsible-content (FAQ)          faq-section

    Header: announcement marquee → horizontal-ticker      Footer: trust badges → trust-barr,
    Pages: page.story → timeline, page.tracking → track-order       brand text → footer text block

Review sections are kept in place but disabled and empty: they are for the store's real reviews.
"""
import copy
import json
import logging
import re
from pathlib import Path

from app.utils.json_handler import read_theme_json, write_theme_json

logger = logging.getLogger(__name__)

_SIGNATURE_SECTIONS = (
    "Specifications-custom", "comparaison-table", "icon-benefits", "image-with-text-custom", "faq-section",
    "logo-marquee", "comparison-slider", "ugc-videos", "horizontal-ticker", "trust-barr", "timeline", "track-order",
)
_SCHEMA = re.compile(r"\{%-?\s*schema\s*-?%\}(.*?)\{%-?\s*endschema\s*-?%\}", re.DOTALL)

# (section id, section type) of each page, in Story's order
HOME_LAYOUT = [
    ("hero", "slideshow"),
    ("logos", "logo-marquee"),
    ("welcome", "rich-text"),
    ("benefits", "icon-benefits"),
    ("advantage-1", "image-with-text-custom"),
    ("advantage-2", "image-with-text-custom"),
    ("comparison", "comparaison-table"),
    ("advantage-3", "rich-text"),
    ("specifications", "Specifications-custom"),
    ("photo-reviews", "reviews-slider"),
    ("reviews", "reviews"),
    ("faq", "faq-section"),
]
PRODUCT_LAYOUT = [
    ("main", "main-product"),
    ("logos", "logo-marquee"),
    ("before-after", "comparison-slider"),
    ("advantage-4", "image-with-text-custom"),
    ("videos", "ugc-videos"),
    ("comparison", "comparaison-table"),
    ("advantage-5", "image-with-text-custom"),
    ("specifications", "Specifications-custom"),
    ("advantage-6", "image-with-text-custom"),
    ("benefits", "icon-benefits"),
    ("reviews", "reviews"),
    ("faq", "faq-section"),
]
REVIEW_SECTIONS = {"reviews", "reviews-slider"}

# Elite product blocks with demo texts about other products (prices, stocks, warranties...):
# kept with Elite's design but switched off until the seller writes their own offer.
_DEMO_OFFER_BLOCKS = {"pill_badges", "bundle_deals", "countdown_timer", "urgency_banner", "quantity_selector", "usp_row"}
# Elite product blocks shown as they are
_KEPT_PRODUCT_BLOCKS = {
    "trustpilot_chip", "buyers_chip", "title", "price", "variant_picker", "emoji_benefits", "stock_status_dot",
    "buy_buttons", "payment_icons_block", "reviews", "delivery_timeline", "product_accordion", "text",
} | _DEMO_OFFER_BLOCKS

COUNTS = {"icon-benefits": ("benefit", 3), "comparaison-table": ("row", 5), "Specifications-custom": ("spec", 4)}
FAQ_QUESTIONS = 5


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


def _shape(ed: Path, section_id: str, section: dict) -> dict:
    """Keep the blocks that match the Story section, in Story's order."""
    stype = section["type"]
    blocks = _blocks(section)
    preset_blocks = (_schema(ed, stype).get("presets") or [{}])[0].get("blocks", [])
    if stype == "slideshow":
        shaped = _first(blocks, "slide") or [{"type": "slide", "settings": {}}]
    elif stype == "rich-text":
        shaped = _first(blocks, "heading") + _first(blocks, "text") + _first(blocks, "button")
    elif stype == "image-with-text-custom":
        shaped = _first(blocks, "heading") + _first(blocks, "text") + _first(blocks, "button")
        if not any(b["type"] == "heading" for b in shaped):
            shaped = [{"type": "heading", "settings": {}}, {"type": "text", "settings": {}}] + shaped
    elif stype in COUNTS:
        block_type, count = COUNTS[stype]
        shaped = _exactly(blocks, block_type, count, preset_blocks)
    elif stype == "faq-section":
        shaped = _exactly(blocks, "category", 1, preset_blocks) + _exactly(blocks, "question", FAQ_QUESTIONS, preset_blocks)
    elif stype in REVIEW_SECTIONS:
        shaped = []  # for the store's real reviews
    elif stype == "main-product":
        return _shape_main_product(section)
    else:
        shaped = blocks
    section = _with_blocks(section, section_id, shaped)
    if stype in REVIEW_SECTIONS:
        section["disabled"] = True
    else:
        section.pop("disabled", None)
    return section


def _shape_main_product(section: dict) -> dict:
    """Elite's product blocks, in Elite's order, plus the tagline under the price (as in Story).

    Story → Elite: trustpilot widget → trustpilot_chip, social proof → buyers_chip,
    4 benefits → emoji_benefits, tagline → text, 3 mini reviews → reviews (off: real reviews only),
    4 accordions → product_accordion, delivery estimation → delivery_timeline.
    """
    section = copy.deepcopy(section)
    blocks = section.get("blocks") or {}
    order = [b for b in (section.get("block_order") or list(blocks)) if b in blocks]
    kept = [b for b in order if blocks[b].get("type") in _KEPT_PRODUCT_BLOCKS or blocks[b].get("type") == "@app"]
    for block_id in order:
        if block_id not in kept:
            del blocks[block_id]

    if not any(blocks[b].get("type") == "text" for b in kept):
        blocks["tagline"] = {"type": "text", "settings": {"text_style": "body"}}
        after = next((i for i, b in enumerate(kept) if blocks[b]["type"] == "price"), len(kept) - 1)
        kept.insert(after + 1, "tagline")

    for block_id in kept:
        block = blocks[block_id]
        if block["type"] in _DEMO_OFFER_BLOCKS or block["type"] == "reviews":
            block["disabled"] = True
        elif block["type"] == "buyers_chip":
            block.pop("disabled", None)  # social proof, shown as in Story
    section["blocks"], section["block_order"] = blocks, kept
    section.pop("disabled", None)
    return section


def _layout(instances: _Instances, ed: Path, layout: list[tuple[str, str]], original: dict) -> dict:
    sections, order = {}, []
    for section_id, section_type in layout:
        if not (ed / "sections" / f"{section_type}.liquid").exists():
            logger.warning("Elite rebuild: section %s missing from this theme, skipped", section_type)
            continue
        sections[section_id] = _shape(ed, section_id, instances.get(section_type))
        order.append(section_id)
    rebuilt = {k: v for k, v in original.items() if k not in ("sections", "order")}
    rebuilt["sections"], rebuilt["order"] = sections, order
    return rebuilt


def _ensure_footer(ed: Path, instances: _Instances) -> bool:
    """Trust badges above the footer, and a text block for the brand presentation (as in Story)."""
    path = ed / "sections" / "footer-group.json"
    if not path.exists() or not (ed / "sections" / "trust-barr.liquid").exists():
        return False
    data, comment, compact = _read(path)
    changed = False
    sections = data.setdefault("sections", {})
    order = data.setdefault("order", list(sections))
    if not any(s.get("type") == "trust-barr" for s in sections.values()):
        sections["trust-badges"] = _with_blocks(instances.get("trust-barr"), "trust-badges",
                                               _blocks(instances.get("trust-barr")))
        footer_index = next((i for i, sid in enumerate(order) if sections.get(sid, {}).get("type") == "footer"), len(order))
        order.insert(footer_index, "trust-badges")
        changed = True
    footer = next((s for s in sections.values() if s.get("type") == "footer"), None)
    if footer is not None and not any(b.get("type") == "text" for b in _blocks(footer)):
        footer.setdefault("blocks", {})["brand-text"] = {"type": "text", "settings": {}}
        footer_order = footer.setdefault("block_order", [])
        images = [i for i, b in enumerate(footer_order) if footer["blocks"].get(b, {}).get("type") == "image"]
        footer_order.insert(images[0] + 1 if images else 0, "brand-text")
        changed = True
    if changed:
        write_theme_json(path, data, comment, compact)
    return changed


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
    """Give an Elite theme the Story page structure. Returns the modified files."""
    templates = {name: ed / "templates" / f"{name}.json" for name in ("index", "product")}
    loaded = {name: _read(path) for name, path in templates.items() if path.exists()}
    instances = _Instances(ed, [entry[0] for entry in loaded.values()])
    modified: set[str] = set()

    for name, layout in (("index", HOME_LAYOUT), ("product", PRODUCT_LAYOUT)):
        if name not in loaded:
            continue
        data, comment, compact = loaded[name]
        write_theme_json(templates[name], _layout(instances, ed, layout, data), comment, compact)
        modified.add(f"templates/{name}.json")

    if _ensure_footer(ed, instances):
        modified.add("sections/footer-group.json")
    timeline = _with_blocks(instances.get("timeline"), "main", [{"type": "event", "settings": {}} for _ in range(5)])
    if _ensure_page(ed, "story", timeline):
        modified.add("templates/page.story.json")
    if _ensure_page(ed, "tracking", {"type": "track-order", "settings": {}}):
        modified.add("templates/page.tracking.json")
    if _ensure_faq_page(ed):
        modified.add("templates/page.faq.json")
    return modified
