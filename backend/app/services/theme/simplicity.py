"""Contrôle de simplicité : repère les textes trop compliqués et les fait réécrire une fois.

Le prompt demande des textes qu'un enfant de 7 ans comprend ; ce module vérifie le
résultat (phrases longues, mots creux, chiffres inventés) au lieu de faire confiance au modèle.
"""
import copy
import json
import logging
import re

from app.prompts.copy_style import STYLE_GUIDE, build_product_context, language_rules

logger = logging.getLogger(__name__)

# The prompt asks for 12 words; leave a margin so only real offenders are rewritten.
_MAX_WORDS = 16
_MAX_REWRITES = 40

# Languages written without spaces between words: counting words makes no sense.
_NO_SPACES = {"zh", "ja", "th", "lo", "km", "my"}

# Fixed labels, years and customer testimonials are not marketing copy.
_SKIPPED_KEYS = {
    "mini_reviews", "year", "ui", "cart", "delivery", "settings",
    "announcement_timer", "link_list_headings", "newsletter_heading", "newsletter_text", "trust_badges",
}

_EMPTY_WORDS = {
    "fr": [
        "révélez", "révèle", "sublim", "libérez", "transformez", "rayonn", "boost", "optimis", "optimal",
        "rituel", "expérience unique", "innovant", "révolutionn", "technologie avancée", "formule avancée",
        "haute performance", "synergie", "incontournable", "inégalé", "d'exception", "premium", "ultime",
        "qualité supérieure", "ergonomi", "n'attendez plus", "bénéficiez",
    ],
    "en": [
        "unleash", "elevate", "unlock", "revolution", "cutting-edge", "state-of-the-art", "innovative",
        "premium", "ultimate", "unparalleled", "seamless", "optimal", "ritual", "game-chang", "transform your",
    ],
}

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?\s?%?")


def _plain(text: str) -> str:
    text = re.sub(r"</(?:p|li|h\d)>|<br\s*/?>", ". ", text)
    text = re.sub(r"<[^>]+>", "", text)
    return " ".join(text.split())


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"[.!?…:;]+(?:\s|$)", _plain(text)) if s.strip()]


def _walk(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            if key not in _SKIPPED_KEYS:
                yield from _walk(value, path + (key,))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, path + (i,))
    elif isinstance(node, str) and node.strip():
        yield path, node


def _numbers(text: str) -> set[str]:
    return {n.replace(" ", "").replace(",", ".") for n in _NUMBER.findall(text)}


def known_numbers(context: dict) -> set[str]:
    """Numbers the seller gave us. Anything else in the copy was made up."""
    sources = [
        context.get("store_name"), context.get("product_description"), context.get("marketing_angles"),
        context.get("product_price"), context.get("delivery_delay"), context.get("return_policy_days"),
        *(context.get("product_names") or []),
    ]
    return _numbers(" ".join(str(s) for s in sources if s))


def check_text(text: str, lang: str, allowed_numbers: set[str]) -> list[str]:
    """Return the list of problems found in one text (empty list = simple enough)."""
    lang2 = lang.lower()[:2]
    problems = []
    if lang2 not in _NO_SPACES:
        longest = max((len(s.split()) for s in _sentences(text)), default=0)
        if longest > _MAX_WORDS:
            problems.append(f"phrase trop longue ({longest} mots)")
    lowered = _plain(text).lower().replace("’", "'")
    found = [w for w in _EMPTY_WORDS.get(lang2, []) if w in lowered]
    if found:
        problems.append("mots interdits : " + ", ".join(found))
    invented = [
        n for n in _numbers(_plain(text)) - allowed_numbers
        if n.endswith("%") or float(n) > 3
    ]
    if invented:
        problems.append("chiffres non fournis par le vendeur : " + ", ".join(sorted(invented)))
    return problems


def find_issues(data: dict, context: dict) -> list[tuple[tuple, str, list[str]]]:
    lang = context.get("language", "fr")
    allowed = known_numbers(context)
    seen: set[str] = set()
    issues = []
    for path, text in _walk(data):
        problems = check_text(text, lang, allowed)
        normalized = re.sub(r"\W", "", _plain(text).lower())
        if len(normalized) > 12 and normalized in seen:
            problems.append("texte déjà utilisé dans une autre section : trouve une autre idée")
        seen.add(normalized)
        if problems:
            issues.append((path, text, problems))
    return issues


def _set(data, path: tuple, value: str) -> None:
    for key in path[:-1]:
        data = data[key]
    data[path[-1]] = value


async def simplify(data: dict, context: dict) -> dict:
    """Rewrite the texts that fail the check. Returns data unchanged when all is simple."""
    from app.services.theme.ai_generator import call_openrouter  # late import to avoid cycles

    issues = find_issues(data, context)[:_MAX_REWRITES]
    if not issues:
        return data

    lang = context.get("language", "fr")
    quality_rule, lang_note = language_rules(lang)
    system = (
        "Tu réécris des textes de boutique en ligne pour les rendre très simples.\n"
        f"Tu réponds UNIQUEMENT en JSON valide.\n\n{quality_rule}\n\n{STYLE_GUIDE}"
    )
    payload = [
        {"id": i, "champ": ".".join(map(str, path)), "texte": text, "problemes": problems}
        for i, (path, text, problems) in enumerate(issues)
    ]
    user = f"""{build_product_context(context)}

{lang_note}

Réécris chaque texte ci-dessous : garde l'idée et l'angle marketing, corrige les problèmes indiqués.
Garde le même format (mêmes balises HTML, texte simple si le texte n'a pas de balise) et une longueur proche.
Supprime les chiffres non fournis par le vendeur, sans les remplacer par d'autres.

{json.dumps(payload, ensure_ascii=False)}

Réponds avec : {{"items": [{{"id": 0, "texte": "texte réécrit"}}]}}"""

    try:
        result = await call_openrouter(system, user)
        rewritten = {item["id"]: item["texte"] for item in result["items"]}
    except Exception as e:
        logger.warning("Simplification skipped: %s", e)
        return data

    simplified = copy.deepcopy(data)
    allowed = known_numbers(context)
    for i, (path, text, problems) in enumerate(issues):
        new = rewritten.get(i)
        if not isinstance(new, str) or not new.strip():
            continue
        same_format = ("<p>" in text) == ("<p>" in new) and ("<li>" in text) == ("<li>" in new)
        if same_format and len(check_text(new, lang, allowed)) < len(problems):
            _set(simplified, path, new.strip())
    return simplified
