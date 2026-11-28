"""Decides, once per theme, whether the texts must explain how the product works.

A massage device or a kitchen gadget needs it. A handbag, a dress or a ring does not: everybody
knows how to use them, so their pages only talk about advantages and benefits.
"""
import logging
import re
import unicodedata
from pathlib import Path

logger = logging.getLogger(__name__)

_SYSTEM = """Tu es vendeur en boutique. Tu réponds UNIQUEMENT en JSON valide."""

_PROMPT = """PRODUIT : {product}
DESCRIPTION : {description}
ANGLES MARKETING : {angles}

Un client qui voit ce produit pour la première fois sait-il s'en servir tout seul ?

- OUI, tout le monde sait s'en servir → "needs_how_to": false
  Exemples : sac à main, sac à dos, portefeuille, valise, vêtement, chaussures, sous-vêtements, bijou, montre classique, lunettes, ceinture, chapeau, écharpe, accessoire de mode, décoration, tableau, tapis, rideau, meuble, linge de maison, coussin ou oreiller ordinaire, vaisselle, gourde simple, bougie, peluche, jouet simple, carnet, coque de téléphone, parfum.
- NON, il faut lui expliquer le fonctionnement ou la façon de l'utiliser → "needs_how_to": true
  Exemples : gadget, appareil électrique ou électronique, outil ou ustensile à mécanisme, appareil de massage, de beauté ou de sport, produit à monter, à installer ou à régler, soin avec un effet ou une méthode à suivre (sérum, masque, complément), objet connecté, invention peu connue.

Un objet de tous les jours qui cache une vraie fonction spéciale à expliquer (sac avec batterie intégrée, oreiller chauffant, montre connectée) → true. Une matière, une taille, des poches ou un style particulier ne sont PAS une fonction spéciale → false.
S'il y a plusieurs produits, décide pour le premier. En cas de doute → false.

Réponds avec : {{"needs_how_to": true ou false}}"""

# Only used when the AI cannot answer
_GADGET_WORDS = re.compile(
    r"\b(?:appareil|machine|robot|masseur|massag\w*|electri\w*|electro\w*|connect\w*|smart|led|laser|usb|"
    r"rechargeable|batterie|moteur|aspirateur|mixeur|hachoir|epilat\w*|tondeuse|brosse|serum|masque|complement|"
    r"gadget|device|gerat|aparato|apparecchio|dispositi\w*|apparaat)\b"
)


def _guess(text: str) -> bool:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return bool(_GADGET_WORDS.search(plain))


async def needs_how_to(context: dict, image_paths: list[Path] | None = None) -> bool:
    """True when the product's operation must be explained to the customer."""
    from app.services.theme.ai_generator import call_openrouter  # late import to avoid cycles

    product = ", ".join(context["product_names"])
    description = (context.get("product_description") or "").strip()
    prompt = _PROMPT.format(
        product=product, description=description or "-", angles=(context.get("marketing_angles") or "-").strip()
    )
    try:
        answer = (await call_openrouter(_SYSTEM, prompt, (image_paths or [])[:2] or None)).get("needs_how_to")
        if isinstance(answer, bool):
            return answer
        if str(answer).strip().lower() in ("true", "false"):
            return str(answer).strip().lower() == "true"
        logger.warning("Unexpected product profile: %r", answer)
    except Exception as e:
        logger.warning("Product profile unavailable: %s", e)
    return _guess(f"{product} {description}")
