"""Theme code added to every Elite theme: new sections, blocks and small fixes of Elite's own files.

Added files (theme_reference/elite):
- sections/elite-how-it-works.liquid  "How it works": badge, title, numbered cards with pictures, note
- sections/elite-reviews.liquid       reviews in a grid (3 per row on computers, 2 on phones), a picture each
- snippets/elite-bundle.liquid        pack offers above the buy button (3 looks), assets elite-bundle.css/.js
- snippets/elite-payment-icons.liquid payment icons (under the buy button and under the checkout button)
- snippets/elite-benefits.liquid      benefits with icons under the product title; snippets/elite-icon.liquid its icons
- assets/elite-custom.css             centred texts, bigger pictures, spacing of the product blocks...

Changes to Elite's files, each found by a piece of Elite's code and skipped (with a warning) when the
theme's code differs:
- main-product, featured-product: the "elite_benefits" (benefits with icons), "elite_bundle" and "elite_payment"
  blocks
- header: "show search" and "show account" switches
- cart drawer and cart page: the payment icons under the checkout button
- the 3 short reviews: the first letter of the name when there is no picture
- home review sections, FAQ with picture: the product's photos until the seller adds their own
- countdown: the section hides itself when the offer has ended; the button leads to the products
- logo strip: logos up to 120 px high
- reveal on scroll (Elite Lumen): titles, pictures and cards appear as soon as they come near the screen and are
  never left hidden in a row that scrolls sideways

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
        {"type": "text", "id": f"option_{i}_tag", "label": "Étiquette à côté du titre (ex. -{saved_percentage})"},
        {"type": "text", "id": f"option_{i}_ribbon", "label": "Badge (ex. LE PLUS POPULAIRE)"},
        {"type": "image_picker", "id": f"option_{i}_image", "label": "Image de l'offre (à la place du rond)"},
        {"type": "range", "id": f"option_{i}_discount", "label": "Réduction sur le total",
         "min": 0, "max": 90, "step": 1, "unit": "%", "default": 0},
        {"type": "text", "id": f"option_{i}_amount_off", "label": "Réduction en montant sur le total (ex. 10)"},
        {"type": "range", "id": f"option_{i}_free", "label": "Articles offerts",
         "min": 0, "max": 5, "step": 1, "default": 0},
        {"type": "text", "id": f"option_{i}_price", "label": "Prix fixe de l'offre (ex. 79,90), vide = calculé"},
        {"type": "product", "id": f"option_{i}_gift", "label": "Cadeau ajouté au panier"},
        {"type": "text", "id": f"option_{i}_gift_label", "label": "Texte du cadeau"},
        {"type": "checkbox", "id": f"option_{i}_free_shipping", "label": "Ligne « livraison offerte »",
         "default": False},
    ]


def _color(setting_id: str, label: str) -> dict:
    return {"type": "color", "id": setting_id, "label": label}


def _size(setting_id: str, label: str, low: int, high: int, default: int) -> dict:
    return {"type": "range", "id": setting_id, "label": label, "min": low, "max": high, "step": 1, "unit": "px",
            "default": default}


# The settings of the bundle apps (Kaching Bundles): per offer a title, subtitle, label, badge, image, its price
# (percentage, amount, free items or fixed price), a gift and free shipping; for the block the layout, the
# prices per item, the badges' look, a countdown, every colour and size.
BUNDLE_BLOCK = {
    "type": "elite_bundle",
    "name": "Pack (offres)",
    "limit": 1,
    "settings": [
        {"type": "paragraph", "content": "Prix d'une offre : réduction en %, réduction en montant, articles offerts "
                                         "ou prix fixe. Créez la même réduction dans Shopify (Réductions > Réduction "
                                         "automatique) pour que le panier l'applique. Les textes peuvent afficher : "
                                         "{saved_total}, {saved_percentage}, {saved_amount}, {new_total}, "
                                         "{new_price}, {original_total}, {original_price}, {quantity}, "
                                         "{buy_quantity}, {get_quantity}, {product}."},
        {"type": "select", "id": "layout", "label": "Style", "default": "classic", "options": [
            {"value": "classic", "label": "Classique"},
            {"value": "images", "label": "Avec images"},
            {"value": "gifts", "label": "Avec cadeaux"},
        ]},
        {"type": "select", "id": "direction", "label": "Disposition des offres", "default": "vertical", "options": [
            {"value": "vertical", "label": "Les unes sous les autres"},
            {"value": "horizontal", "label": "Côte à côte"},
        ]},
        {"type": "text", "id": "headline", "label": "Titre au-dessus des offres"},
        {"type": "select", "id": "preselected", "label": "Offre choisie au départ", "default": "2", "options": [
            {"value": "1", "label": "Offre 1"}, {"value": "2", "label": "Offre 2"}, {"value": "3", "label": "Offre 3"},
        ]},
        {"type": "checkbox", "id": "variants_per_item", "label": "Une variante au choix pour chaque article",
         "default": True},
        {"type": "text", "id": "shipping_label", "label": "Texte de la livraison offerte", "default": "Livraison offerte"},
        {"type": "header", "content": "Prix"},
        {"type": "select", "id": "price_display", "label": "Prix affiché", "default": "total", "options": [
            {"value": "total", "label": "Prix total de l'offre"},
            {"value": "unit", "label": "Prix par article"},
            {"value": "both", "label": "Prix par article et prix total"},
        ]},
        {"type": "text", "id": "unit_label", "label": "Texte après le prix par article", "default": "/ pièce"},
        {"type": "checkbox", "id": "hide_compare", "label": "Cacher le prix barré", "default": False},
        {"type": "checkbox", "id": "show_price_in_button", "label": "Prix du pack dans le bouton d'ajout",
         "default": True},
        {"type": "checkbox", "id": "update_theme_price", "label": "Le prix du produit suit l'offre choisie",
         "default": False},
        {"type": "header", "content": "Badges"},
        {"type": "select", "id": "badge_style", "label": "Style des badges", "default": "corner", "options": [
            {"value": "corner", "label": "Étiquette en haut à droite"},
            {"value": "left", "label": "Étiquette en haut à gauche"},
            {"value": "band", "label": "Bandeau sur toute la largeur"},
        ]},
        {"type": "header", "content": "Compte à rebours"},
        {"type": "checkbox", "id": "timer_enabled", "label": "Afficher un compte à rebours au-dessus des offres",
         "default": False},
        {"type": "text", "id": "timer_end", "label": "Fin de l'offre (ex. 2026-12-31 23:59)"},
        {"type": "text", "id": "timer_title", "label": "Texte ({timer} = temps restant)",
         "default": "L'offre se termine dans {timer}"},
        *[setting for i in (1, 2, 3) for setting in _option_settings(i)],
        {"type": "header", "content": "Couleurs"},
        _color("accent_color", "Bordure et rond de l'offre choisie"),
        _color("accent_text_color", "Texte sur cette couleur"),
        _color("card_color", "Fond des offres"),
        _color("selected_color", "Fond de l'offre choisie"),
        _color("border_color", "Bordure des offres"),
        _color("headline_color", "Titre au-dessus des offres"),
        _color("title_color", "Titres des offres"),
        _color("subtitle_color", "Sous-titres"),
        _color("price_color", "Prix"),
        _color("compare_color", "Prix barré"),
        _color("label_bg", "Fond des étiquettes"),
        _color("label_text", "Texte des étiquettes"),
        _color("badge_bg", "Fond des badges"),
        _color("badge_text", "Texte des badges"),
        _color("gift_bg", "Fond du cadeau et de la livraison (offre choisie)"),
        _color("gift_text", "Texte du cadeau et de la livraison (offre choisie)"),
        _color("timer_bg", "Fond du compte à rebours"),
        _color("timer_text", "Texte du compte à rebours"),
        {"type": "header", "content": "Tailles"},
        _size("headline_size", "Titre au-dessus des offres", 10, 30, 14),
        _size("title_size", "Titres des offres", 12, 36, 20),
        _size("subtitle_size", "Sous-titres et prix barrés", 10, 24, 15),
        _size("price_size", "Prix", 12, 36, 20),
        _size("label_size", "Étiquettes", 9, 20, 13),
        _size("radius", "Arrondi des coins", 0, 30, 12),
    ],
}

# Icons of the "Avantages avec icônes" block (snippets/elite-icon.liquid, Lucide icons, ISC licence)
BENEFIT_ICONS = {
    "check": "Coche", "star": "Étoile", "heart": "Cœur", "shield-check": "Bouclier (protection)",
    "truck": "Camion (livraison)", "gift": "Cadeau", "leaf": "Feuille d'arbre (nature)", "sparkles": "Étincelles (nouveau)",
    "zap": "Éclair (rapide, énergie)", "clock": "Horloge (temps)", "thumbs-up": "Pouce levé", "award": "Médaille (qualité)",
    "package": "Colis", "rotate-ccw": "Flèche retour (retours)", "lock": "Cadenas (sécurité)",
    "headphones": "Casque (service client)", "credit-card": "Carte bancaire", "monitor-off": "Écran barré (sans écran)",
    "smartphone": "Téléphone", "gamepad-2": "Manette (jeu, télécommande)", "plane": "Avion", "send": "Avion en papier",
    "sun": "Soleil (dehors, été)", "users": "Personnes (à plusieurs)", "baby": "Bébé (enfants)",
    "battery-charging": "Batterie (recharge)", "recycle": "Recyclage", "droplet": "Goutte (eau)",
    "feather": "Plume (léger)", "ruler": "Règle (taille)", "wrench": "Clé (montage facile)", "file": "Feuille de papier",
    "hand-heart": "Main et cœur (soin)", "gauge": "Compteur (performance)", "trophy": "Trophée", "flag": "Drapeau",
    "house": "Maison", "dumbbell": "Haltère (sport)", "moon": "Lune (sommeil)", "flame": "Flamme (chaleur)",
    "snowflake": "Flocon (froid)", "paw-print": "Patte (animaux)", "scissors": "Ciseaux", "badge-percent": "Pourcentage (promo)",
    "timer": "Chronomètre", "compass": "Boussole",
}
BENEFITS = 6


def _benefit_settings(i: int) -> list[dict]:
    return [
        {"type": "header", "content": f"Avantage {i}"},
        {"type": "text", "id": f"benefit_{i}", "label": "Texte (vide = caché)"},
        {"type": "select", "id": f"icon_{i}", "label": "Icône", "default": "check",
         "options": [{"value": name, "label": label} for name, label in BENEFIT_ICONS.items()]},
        {"type": "image_picker", "id": f"image_{i}", "label": "Votre image d'icône (remplace l'icône)"},
    ]


BENEFITS_BLOCK = {
    "type": "elite_benefits",
    "name": "Avantages avec icônes",
    "limit": 1,
    "settings": [
        {"type": "select", "id": "alignment", "label": "Alignement", "default": "center", "options": [
            {"value": "center", "label": "Centré"}, {"value": "left", "label": "À gauche"},
        ]},
        {"type": "select", "id": "icon_style", "label": "Style des icônes", "default": "circle", "options": [
            {"value": "circle", "label": "Icône dans un rond"}, {"value": "plain", "label": "Icône seule"},
        ]},
        {"type": "range", "id": "icon_size", "label": "Taille des icônes", "min": 14, "max": 40, "step": 1,
         "unit": "px", "default": 20},
        {"type": "range", "id": "text_size", "label": "Taille du texte", "min": 12, "max": 26, "step": 1,
         "unit": "px", "default": 17},
        {"type": "range", "id": "margin_top", "label": "Espace au-dessus", "min": 0, "max": 60, "step": 2,
         "unit": "px", "default": 24},
        {"type": "color", "id": "icon_color", "label": "Couleur des icônes"},
        {"type": "color", "id": "icon_bg", "label": "Fond du rond"},
        {"type": "color", "id": "text_color", "label": "Couleur du texte"},
        *[setting for i in range(1, BENEFITS + 1) for setting in _benefit_settings(i)],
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

_BENEFITS_CASE = """{%- when 'elite_benefits' -%}
              {%- render 'elite-benefits', block: block -%}
            """
_TOOL_BLOCKS = (BENEFITS_BLOCK, BUNDLE_BLOCK, PAYMENT_BLOCK)
_PRODUCT_CASES = _BENEFITS_CASE + """{%- when 'elite_bundle' -%}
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


def _patch_product_section(path: Path, benefits: bool = True) -> bool:
    """main-product / featured-product: render and declare the tool's blocks (benefits with icons on the product
    page only: featured-product would go over Shopify's Liquid complexity limit)."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    tool_blocks = _TOOL_BLOCKS if benefits else tuple(b for b in _TOOL_BLOCKS if b is not BENEFITS_BLOCK)
    if "'elite_bundle'" in source:
        return _update_blocks(path, source, tool_blocks)
    loop = re.search(r"\{%-?\s*for block in section\.blocks\s*-?%\}\s*\{%-?\s*case block\.type\s*-?%\}\s*", source)
    match, schema = _schema_of(source)
    if not loop or schema is None or not isinstance(schema.get("blocks"), list):
        logger.warning("Elite code: %s not recognised, pack and payment blocks not added", path.name)
        return False
    cases = _PRODUCT_CASES if benefits else _PRODUCT_CASES[len(_BENEFITS_CASE):]
    source = source[:loop.end()] + cases + source[loop.end():]
    match, schema = _schema_of(source)
    known = {b.get("type") for b in schema["blocks"]}
    schema["blocks"] += [block for block in tool_blocks if block["type"] not in known]
    path.write_text(_with_schema(source, match, schema), encoding="utf-8")
    return True


def _update_blocks(path: Path, source: str, tool_blocks: tuple) -> bool:
    """A theme made by an older version of the tool (the seller's settings are kept): the tool's blocks get
    their current settings, and the ones added since (benefits with icons) are added."""
    changed = False
    if BENEFITS_BLOCK in tool_blocks and "'elite_benefits'" not in source:
        at = source.find("{%- when 'elite_bundle' -%}")
        if at < 0:
            logger.warning("Elite code: %s not recognised, benefits block not added", path.name)
            return False
        source = source[:at] + _BENEFITS_CASE + source[at:]
        changed = True
    match, schema = _schema_of(source)
    if schema is None or not isinstance(schema.get("blocks"), list):
        return False
    latest = {block["type"]: block for block in tool_blocks}
    blocks = [latest.get(block.get("type"), block) if isinstance(block, dict) else block for block in schema["blocks"]]
    known = {block.get("type") for block in blocks if isinstance(block, dict)}
    blocks += [block for block in tool_blocks if block["type"] not in known]
    if blocks != schema["blocks"]:
        schema["blocks"] = blocks
        changed = True
    if changed:
        path.write_text(_with_schema(source, match, schema), encoding="utf-8")
    return changed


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


# ── Reveal on scroll (Elite Lumen's elite-motion.js) ──────────────────────────
# Elite hides titles, pictures and cards until they are well inside the screen (12 % of them, 6 % above the
# bottom), so a visitor sees empty places, and never shows the ones in a row that scrolls sideways (a review
# carousel) until it is swiped. The fix: they appear as soon as they come near the screen, the ones of a
# sideways row are never hidden, and a check at each scroll shows whatever is on the screen.
_MOTION_MARK = "elite-tool: reveal fix"
_MOTION_OBSERVER = "}, { threshold: 0.12, rootMargin: '0px 0px -6% 0px' });"
_MOTION_ARM = "    if (!belowFold(el)) return; // never hide what the visitor already sees\n"
_MOTION_HELPERS = """
  /* """ + _MOTION_MARK + """: a row that scrolls sideways (carousel, slider) is never hidden */
  function inRow(el) {
    if (el.closest('slider-component, .slider, [class*="slider"], [class*="carousel"], [class*="swiper"], .splide, .flickity-viewport')) return true;
    for (var p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      var x = getComputedStyle(p).overflowX;
      if ((x === 'auto' || x === 'scroll') && p.scrollWidth > p.clientWidth + 1) return true;
    }
    var r = el.getBoundingClientRect();
    return r.left >= window.innerWidth || r.right <= 0;
  }
  function showOnScreen() {
    document.querySelectorAll('[data-lmn]:not(.lmn-in)').forEach(function (el) {
      var r = el.getBoundingClientRect();
      if (r.top < window.innerHeight * 1.1 && r.bottom > -50) {
        el.classList.add('lmn-in');
        io.unobserve(el);
        setTimeout(function () { el.classList.add('lmn-done'); }, 2200);
      }
    });
  }
  var shown = false;
  window.addEventListener('scroll', function () {
    if (shown) return;
    shown = true;
    requestAnimationFrame(function () { showOnScreen(); shown = false; });
  }, { passive: true });
"""


def _patch_motion(path: Path) -> bool:
    """elite-motion.js (Elite Lumen): what the seller shows is never left hidden (see _MOTION_MARK)."""
    if not path.exists():
        return False
    source = path.read_text(encoding="utf-8")
    if _MOTION_MARK in source:
        return False
    if _MOTION_OBSERVER not in source or _MOTION_ARM not in source:
        logger.warning("Elite code: elite-motion.js not recognised, reveal fix not added")
        return False
    source = source.replace(_MOTION_OBSERVER, "}, { threshold: 0, rootMargin: '0px 0px 10% 0px' }); // " + _MOTION_MARK)
    source = source.replace(_MOTION_ARM, _MOTION_ARM + "    if (inRow(el)) return; // " + _MOTION_MARK + "\n")
    anchor = "  function belowFold(el) {"
    source = source.replace(anchor, _MOTION_HELPERS.lstrip("\n") + "\n" + anchor, 1)
    path.write_text(source, encoding="utf-8")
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
        "sections/featured-product.liquid": lambda path: _patch_product_section(path, benefits=False),
        "sections/header.liquid": _patch_header,
        "snippets/cart-drawer.liquid": _patch_cart_drawer,
        "sections/main-cart-footer.liquid": _patch_cart_page,
        "snippets/reviews.liquid": _patch_mini_reviews,
        "sections/reviews.liquid": _patch_home_reviews,
        "sections/reviews-slider.liquid": _patch_review_slider,
        "sections/faq-collapsible.liquid": _patch_faq_image,
        "sections/countdown-section.liquid": _patch_countdown,
        "sections/logo-marquee.liquid": _patch_logo_size,
        "assets/elite-motion.js": _patch_motion,
    }
    for rel, patch in patches.items():
        try:
            if patch(ed / rel):
                written.add(rel)
        except (OSError, ValueError) as error:
            logger.warning("Elite code: %s not changed (%s)", rel, error)
    return written
