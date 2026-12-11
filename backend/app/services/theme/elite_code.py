"""Theme code added to every Elite theme: new sections, blocks and small fixes of Elite's own files.

Added files (theme_reference/elite):
- sections/elite-how-it-works.liquid  "How it works": badge, title, numbered cards with pictures, note
- sections/elite-reviews.liquid       reviews in a grid (3 per row on computers, 2 on phones), a picture each
- snippets/elite-bundle.liquid        pack offers above the buy button (3 looks), assets elite-bundle.css/.js
- snippets/elite-payment-icons.liquid payment icons (under the buy button and under the checkout button)
- assets/elite-custom.css             centred texts, bigger pictures, spacing of the product blocks...

Changes to Elite's files, each found by a piece of Elite's code and skipped (with a warning) when the
theme's code differs:
- main-product, featured-product: the "elite_bundle" and "elite_payment" blocks
- header: "show search" and "show account" switches
- cart drawer and cart page: the payment icons under the checkout button
- the 3 short reviews: the first letter of the name when there is no picture
- home review sections, FAQ with picture: the product's photos until the seller adds their own
- countdown: the section hides itself when the offer has ended; the button leads to the products
- logo strip: logos up to 120 px high

Every change is marked, so running it twice changes nothing.
"""
import json
import logging
import re
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

_FILES = Path(__file__).parent.parent.parent / "theme_reference" / "elite"
_SCHEMA = re.compile(r"(\{%-?\s*schema\s*-?%\})(.*?)(\{%-?\s*endschema\s*-?%\})", re.DOTALL)
MARK = "elite-tool"

# Payment icons: under the buy button (the seller's first badge) and under the checkout button
# (the second badge with the one it lacked, Shop Pay)
PRODUCT_PAYMENTS = ("master", "visa", "american_express", "apple_pay", "shopify_pay", "paypal", "google_pay", "klarna")
PRODUCT_PAYMENTS_ON = {"master", "visa", "american_express", "apple_pay", "shopify_pay", "paypal"}
CART_PAYMENTS = "american_express,apple_pay,master,paypal,visa,shopify_pay"
_PAYMENT_LABELS = {"master": "Mastercard", "visa": "Visa", "american_express": "American Express",
                   "apple_pay": "Apple Pay", "shopify_pay": "Shop Pay", "paypal": "PayPal",
                   "google_pay": "Google Pay", "klarna": "Klarna"}


# ── Blocks of the product sections ─────────────────────────────────────────────

def _option_settings(i: int) -> list[dict]:
    return [
        {"type": "header", "content": f"Offre {i}"},
        {"type": "range", "id": f"option_{i}_quantity", "label": "Quantité (0 = offre cachée)",
         "min": 0, "max": 10, "step": 1, "default": i},
        {"type": "text", "id": f"option_{i}_title", "label": "Titre"},
        {"type": "text", "id": f"option_{i}_subtitle", "label": "Sous-titre"},
        {"type": "text", "id": f"option_{i}_tag", "label": "Étiquette à côté du titre"},
        {"type": "text", "id": f"option_{i}_ribbon", "label": "Bandeau au-dessus de l'offre"},
        {"type": "range", "id": f"option_{i}_discount", "label": "Réduction sur le total",
         "min": 0, "max": 90, "step": 1, "unit": "%", "default": 0},
        {"type": "range", "id": f"option_{i}_free", "label": "Articles offerts",
         "min": 0, "max": 5, "step": 1, "default": 0},
        {"type": "image_picker", "id": f"option_{i}_image", "label": "Image (sinon la photo du produit)"},
        {"type": "product", "id": f"option_{i}_gift", "label": "Cadeau ajouté au panier"},
        {"type": "text", "id": f"option_{i}_gift_label", "label": "Texte du cadeau"},
        {"type": "checkbox", "id": f"option_{i}_free_shipping", "label": "Ligne « livraison offerte »",
         "default": False},
    ]


BUNDLE_BLOCK = {
    "type": "elite_bundle",
    "name": "Pack (offres)",
    "limit": 1,
    "settings": [
        {"type": "paragraph", "content": "Les prix affichés sont ceux du produit avec la réduction de chaque offre. "
                                         "Créez la même réduction dans Shopify (Réductions > Réduction automatique) "
                                         "pour que le panier l'applique."},
        {"type": "select", "id": "layout", "label": "Style", "default": "classic", "options": [
            {"value": "classic", "label": "Classique"},
            {"value": "images", "label": "Avec images"},
            {"value": "gifts", "label": "Avec cadeaux"},
        ]},
        {"type": "text", "id": "headline", "label": "Titre au-dessus des offres"},
        {"type": "select", "id": "preselected", "label": "Offre choisie au départ", "default": "2", "options": [
            {"value": "1", "label": "Offre 1"}, {"value": "2", "label": "Offre 2"}, {"value": "3", "label": "Offre 3"},
        ]},
        {"type": "checkbox", "id": "show_price_in_button", "label": "Prix du pack dans le bouton d'ajout",
         "default": True},
        {"type": "text", "id": "shipping_label", "label": "Texte de la livraison offerte", "default": "Livraison offerte"},
        *[setting for i in (1, 2, 3) for setting in _option_settings(i)],
        {"type": "header", "content": "Couleurs"},
        {"type": "color", "id": "accent_color", "label": "Couleur de l'offre choisie"},
        {"type": "color", "id": "accent_text_color", "label": "Texte sur cette couleur"},
        {"type": "color", "id": "card_color", "label": "Fond des offres"},
        {"type": "color", "id": "selected_color", "label": "Fond de l'offre choisie"},
    ],
}

PAYMENT_BLOCK = {
    "type": "elite_payment",
    "name": "Paiement sécurisé",
    "limit": 2,
    "settings": [
        {"type": "text", "id": "heading", "label": "Texte au-dessus", "default": "Paiement sécurisé avec"},
        *[{"type": "checkbox", "id": f"show_{name}", "label": _PAYMENT_LABELS[name], "default": name in PRODUCT_PAYMENTS_ON}
          for name in PRODUCT_PAYMENTS],
    ],
}

_PRODUCT_CASES = """{%- when 'elite_bundle' -%}
              {%- render 'elite-bundle', block: block, product: product, product_form_id: product_form_id -%}
            {%- when 'elite_payment' -%}
              {%- liquid
                assign pay_types = ''
""" + "".join(f"""                if block.settings.show_{name}
                  assign pay_types = pay_types | append: '{name},'
                endif
""" for name in PRODUCT_PAYMENTS) + """              -%}
              {%- render 'elite-payment-icons', types: pay_types, heading: block.settings.heading, look: 'product', block: block -%}
            """


def _schema_of(source: str) -> tuple[re.Match | None, dict | None]:
    match = _SCHEMA.search(source)
    if not match:
        return None, None
    try:
        return match, json.loads(match.group(2))
    except ValueError:
        return match, None


_BIG_FILE = 150_000  # main-product: its schema is written compact so the file stays under Elite's own size


def _with_schema(source: str, match: re.Match, schema: dict) -> str:
    if len(source) > _BIG_FILE:
        dumped = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    else:
        dumped = json.dumps(schema, ensure_ascii=False, indent=2)
    return source[:match.start(2)] + "\n" + dumped + "\n" + source[match.end(2):]


def _patch_product_section(path: Path) -> bool:
    """main-product / featured-product: render and declare the pack and payment blocks."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "'elite_bundle'" in source:
        return False
    loop = re.search(r"\{%-?\s*for block in section\.blocks\s*-?%\}\s*\{%-?\s*case block\.type\s*-?%\}\s*", source)
    match, schema = _schema_of(source)
    if not loop or schema is None or not isinstance(schema.get("blocks"), list):
        logger.warning("Elite code: %s not recognised, pack and payment blocks not added", path.name)
        return False
    source = source[:loop.end()] + _PRODUCT_CASES + source[loop.end():]
    match, schema = _schema_of(source)
    known = {b.get("type") for b in schema["blocks"]}
    schema["blocks"] += [block for block in (BUNDLE_BLOCK, PAYMENT_BLOCK) if block["type"] not in known]
    path.write_text(_with_schema(source, match, schema), encoding="utf-8")
    return True


# ── Header, cart ───────────────────────────────────────────────────────────────

_HEADER_SETTINGS = [
    {"type": "checkbox", "id": "show_search", "label": "Afficher la recherche", "default": True},
    {"type": "checkbox", "id": "show_account", "label": "Afficher le compte client", "default": True},
]
_HEADER_STYLE = """{%- comment -%} elite-tool: search and account switches {%- endcomment -%}
{%- unless section.settings.show_search -%}
  <style>.header__search, .header__icon--search, .header .search-modal, .menu-drawer__search { display: none !important; }</style>
{%- endunless -%}
{%- unless section.settings.show_account -%}
  <style>.header__icon--account, .menu-drawer__account { display: none !important; }</style>
{%- endunless -%}
"""


def _patch_header(path: Path) -> bool:
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "show_search" in source:
        return False
    match, schema = _schema_of(source)
    if schema is None or not isinstance(schema.get("settings"), list):
        logger.warning("Elite code: header not recognised, search and account switches not added")
        return False
    schema["settings"] = _HEADER_SETTINGS + schema["settings"]
    source = _with_schema(source, match, schema)
    match = _SCHEMA.search(source)
    path.write_text(source[:match.start()] + _HEADER_STYLE + source[match.start():], encoding="utf-8")
    return True


_CART_ICONS = "{%- render 'elite-payment-icons', types: '" + CART_PAYMENTS + "', look: 'cart' -%}"


def _patch_cart_drawer(path: Path) -> bool:
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "elite-payment-icons" in source:
        return False
    found = re.search(r"<ul class=\"payment-badges\"[^>]*>\s*\{%-?\s*for type in shop\.enabled_payment_types\s*-?%\}"
                      r".*?\{%-?\s*endfor\s*-?%\}\s*</ul>", source, re.DOTALL)
    if not found:
        logger.warning("Elite code: cart drawer not recognised, payment icons not changed")
        return False
    path.write_text(source[:found.start()] + _CART_ICONS + source[found.end():], encoding="utf-8")
    return True


def _patch_cart_page(path: Path) -> bool:
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "elite-payment-icons" in source:
        return False
    found = re.search(r"id=\"checkout\".*?</button>\s*</div>", source, re.DOTALL)
    if not found:
        logger.warning("Elite code: cart page not recognised, payment icons not added")
        return False
    icons = "\n{%- if settings.show_cart_payment_badges -%}" + _CART_ICONS + "{%- endif -%}"
    path.write_text(source[:found.end()] + icons + source[found.end():], encoding="utf-8")
    return True


# ── Reviews ────────────────────────────────────────────────────────────────────

def _patch_mini_reviews(path: Path) -> bool:
    """The 3 short reviews: a round letter when the review has no picture."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "review-item__image--initial" in source:
        return False
    pattern = re.compile(r"\{%-?\s*unless block\.settings\.image_(\d) == blank\s*-?%\}(.*?)\{%-?\s*endunless\s*-?%\}", re.DOTALL)
    if len(pattern.findall(source)) != 3:
        logger.warning("Elite code: short reviews not recognised, letters not added")
        return False
    source = pattern.sub(
        lambda m: "{%- if block.settings.image_" + m.group(1) + " != blank -%}" + m.group(2) + "{%- else -%}"
        "<div class=\"review-item__image review-item__image--initial\" aria-hidden=\"true\">"
        "{{ block.settings.author_" + m.group(1) + " | strip | slice: 0 | upcase }}</div>{%- endif -%}",
        source)
    path.write_text(source, encoding="utf-8")
    return True


_FALLBACK = """{%- liquid
  assign elite_fallback = product
  if elite_fallback == blank
    assign elite_fallback = collections.all.products.first
  endif
  assign elite_media = 0
  if section.settings.use_product_images and elite_fallback != blank
    assign elite_media = elite_fallback.media.size
  endif
-%}
"""
_FALLBACK_SETTING = {"type": "checkbox", "id": "use_product_images",
                     "label": "Photo du produit quand un avis n'a pas de photo", "default": True}
# The seller switches the review pictures off and on (2026-12-10); unset, pictures stay as before
PHOTOS_SETTING = {"type": "checkbox", "id": "show_photos", "label": "Afficher les photos des avis", "default": True}


def _picture(var: str, own: str) -> str:
    return ("{%- liquid\n  assign " + var + " = " + own + "\n  if " + var + " == blank and elite_media > 0\n"
            "    assign elite_index = forloop.index0 | modulo: elite_media\n"
            "    assign " + var + " = elite_fallback.media[elite_index].preview_image\n  endif\n"
            "  if section.settings.show_photos == false\n    assign " + var + " = nil\n  endif\n-%}")


def _add_setting(source: str, setting: dict, block_type: str | None = None, before: bool = False) -> str | None:
    match, schema = _schema_of(source)
    if schema is None:
        return None
    if block_type is None:
        target = schema.setdefault("settings", [])
    else:
        block = next((b for b in schema.get("blocks", []) if b.get("type") == block_type), None)
        if block is None:
            return None
        target = block.setdefault("settings", [])
    if all(s.get("id") != setting["id"] for s in target):
        target.insert(0, setting) if before else target.append(setting)
    return _with_schema(source, match, schema)


def _patch_home_reviews(path: Path) -> bool:
    """Elite's review carousel: a picture on every card (the product's photos until the seller adds theirs), or none."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "elite_fallback" in source:
        return False
    loop = source.find("{%- for block in section.blocks -%}")
    old = re.search(r"\{%-?\s*if b\.image != blank\s*-?%\}(\s*<div class=\"reviews-section__card-image\">\s*<img src=\"\{\{ )b\.image( \| image_url)",
                    source)
    if loop < 0 or not old:
        logger.warning("Elite code: review carousel not recognised, pictures not added")
        return False
    source = (source[:old.start()] + _picture("card_image", "b.image") + "{%- if card_image != blank -%}"
              + old.group(1) + "card_image" + old.group(2) + source[old.end():])
    source = source[:loop] + _FALLBACK + source[loop:]
    source = _add_setting(source, PHOTOS_SETTING)
    source = source and _add_setting(source, _FALLBACK_SETTING)
    if source is None:
        return False
    path.write_text(source, encoding="utf-8")
    return True


_SLIDER_PHOTO = """
                      {%- if review_photo != blank -%}
                        <div class="elite-review-photo">{{ review_photo | image_url: width: 480 | image_tag: loading: 'lazy', alt: block.settings.author }}</div>
                      {%- endif -%}"""


def _patch_review_slider(path: Path) -> bool:
    """Elite's "customer reviews" slider: a picture on every written review, or none."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "elite_fallback" in source:
        return False
    loop = source.find("{%- for block in section.blocks -%}")
    card = re.search(r"\{%\s*when 'text'\s*%\}\s*<article class=\"reviews-\{\{ section\.id \}\}__card\">", source)
    if loop < 0 or not card:
        logger.warning("Elite code: review slider not recognised, pictures not added")
        return False
    source = (source[:card.end()] + "\n                      " + _picture("review_photo", "block.settings.image")
              + _SLIDER_PHOTO + source[card.end():])
    source = source[:loop] + _FALLBACK + source[loop:]
    source = _add_setting(source, PHOTOS_SETTING)
    source = source and _add_setting(source, _FALLBACK_SETTING)
    source = source and _add_setting(source, {"type": "image_picker", "id": "image", "label": "Photo"}, "text", before=True)
    if source is None:
        return False
    path.write_text(source, encoding="utf-8")
    return True


# ── Other sections ─────────────────────────────────────────────────────────────

def _patch_faq_image(path: Path) -> bool:
    """FAQ with a picture: the product's photo until the seller adds one."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "faq_image" in source:
        return False
    condition = "{% if section.settings.enable_image and section.settings.image != blank %}"
    picture = "{{ section.settings.image | image_url: width: 1200"
    if condition not in source or picture not in source:
        logger.warning("Elite code: FAQ with picture not recognised, product photo not added")
        return False
    source = source.replace(condition, "{%- liquid\n  assign faq_image = section.settings.image\n  if faq_image == blank\n"
                                       "    assign faq_image = collections.all.products.first.featured_image\n  endif\n-%}\n"
                                       "      {% if section.settings.enable_image and faq_image != blank %}", 1)
    source = source.replace(picture, "{{ faq_image | image_url: width: 1200", 1)
    path.write_text(source, encoding="utf-8")
    return True


def _patch_countdown(path: Path) -> bool:
    """Countdown: hidden once the offer has ended, button to the products when it has no link."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "hide_when_ended" in source:
        return False
    root = 'class="conversion-timer section-{{ section.id }}-padding"'
    ended = "if (distance < 0) {"
    link = 'href="{{ section.settings.button_link }}"'
    if root not in source or ended not in source or link not in source:
        logger.warning("Elite code: countdown not recognised, not changed")
        return False
    source = source.replace(root, root + ' data-hide-ended="{{ section.settings.hide_when_ended }}"', 1)
    source = source.replace(ended, ended + "\n        var box = el.closest('[data-hide-ended=\"true\"]');"
                                           "\n        if (box) { var wrapper = box.closest('.shopify-section') || box; wrapper.style.display = 'none'; }", 1)
    source = source.replace(link, 'href="{{ section.settings.button_link | default: routes.all_products_collection_url }}"', 1)
    source = _add_setting(source, {"type": "checkbox", "id": "hide_when_ended",
                                   "label": "Cacher la section quand l'offre est terminée", "default": True})
    if source is None:
        return False
    path.write_text(source, encoding="utf-8")
    return True


def _patch_logo_size(path: Path) -> bool:
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    match, schema = _schema_of(source)
    spec = next((s for s in (schema or {}).get("settings", []) if s.get("id") == "logo_height"), None)
    if spec is None or spec.get("max", 0) >= 120:
        return False
    spec["max"] = 120
    path.write_text(_with_schema(source, match, schema), encoding="utf-8")
    return True


def _patch_layout(path: Path) -> bool:
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if "elite-custom.css" in source or "</head>" not in source:
        return False
    link = "    {{ 'elite-custom.css' | asset_url | stylesheet_tag }}\n  </head>"
    path.write_text(source.replace("</head>", link, 1), encoding="utf-8")
    return True


def install_elite_code(ed: Path) -> set[str]:
    """Add the tool's sections, blocks and fixes to an Elite theme. Returns the files written."""
    written: set[str] = set()
    for source in sorted(p for p in _FILES.rglob("*") if p.is_file()):
        rel = source.relative_to(_FILES).as_posix()
        target = ed / rel
        if not target.exists() or target.read_bytes() != source.read_bytes():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            written.add(rel)
    patches = {
        "layout/theme.liquid": _patch_layout,
        "sections/main-product.liquid": _patch_product_section,
        "sections/featured-product.liquid": _patch_product_section,
        "sections/header.liquid": _patch_header,
        "snippets/cart-drawer.liquid": _patch_cart_drawer,
        "sections/main-cart-footer.liquid": _patch_cart_page,
        "snippets/reviews.liquid": _patch_mini_reviews,
        "sections/reviews.liquid": _patch_home_reviews,
        "sections/reviews-slider.liquid": _patch_review_slider,
        "sections/faq-collapsible.liquid": _patch_faq_image,
        "sections/countdown-section.liquid": _patch_countdown,
        "sections/logo-marquee.liquid": _patch_logo_size,
    }
    for rel, patch in patches.items():
        try:
            if patch(ed / rel):
                written.add(rel)
        except (OSError, ValueError) as error:
            logger.warning("Elite code: %s not changed (%s)", rel, error)
    return written
