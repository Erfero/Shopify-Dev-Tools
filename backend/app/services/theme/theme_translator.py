"""
Language guard — guarantees that a theme is written in one language only.

A theme mixes languages when: the AI answers partly in French, a field of the base theme is
not covered by the generator, a locale file was completed with English, or a text is written
directly in the Liquid code. All of these are handled the same way:

  1. collect the texts,
  2. keep those that are not clearly in the target language (local check, no AI),
  3. ask the AI to translate the ones that are really in another language,
  4. write each translation back at the exact place it came from.
"""
import asyncio
import hashlib
import json
import logging
import re
import shutil
import tempfile
from pathlib import Path

from app.languages import language_name
from app.services.theme.text_surgery import apply_edits
from app.utils.json_handler import COMMENT_PATTERN

logger = logging.getLogger(__name__)

_BATCH_SIZE = 40  # small groups: with long lists, the AI starts copying texts instead of translating them
_BATCH_CHARS = 3000
_PARALLEL_CALLS = 4
_MAX_ROUNDS = 3
_RETRY_SECONDS = 4
_MAX_SPLITS = 40  # halved groups per check, when the AI cannot answer for a whole group

# ── Local language check ───────────────────────────────────────────────────────

# Frequent words that are typical of one language. Words shared by neighbouring languages
# are listed for each of them: a tie is "unknown" and goes to the AI.
_WORDS = {
    "fr": "le la les un une des du de et est se vousvotre vos nous notre nos avec pour sans dans sur pas plus ce cette ces qui que au aux en par son sa ses être avez sont chaque très tout",
    "en": "the a an and is are you your our we with for without in on not more this that these which who of to by its be have has every very all it from they",
    "de": "der die das ein eine und ist sind sie ihr ihre ihren wir unser unsere mit für ohne in auf nicht mehr dieser diese dieses von zu den dem sein haben jede sehr alle es",
    "es": "el la los las un una unos y es son usted su sus tu nuestro nuestra con para sin en sobre no más este esta estos que de del al por ser cada muy todo se lo",
    "pt": "o a os as um uma e é são você seu sua seus nosso nossa com para sem em no na não mais este esta esse que de do da ao por ser cada muito tudo se",
    "it": "il lo la gli le un una e è sono voi vostro vostra nostro nostra con per senza in su non più questo questa questi che di del della al da essere ogni molto tutto si",
    "nl": "de het een en is zijn u uw je jouw wij ons onze met voor zonder in op niet meer dit deze die van te door worden elke zeer alle",
    "da": "en et og er du din dit dine vi vores med til uden i på ikke mere denne dette disse som af at den det være hver meget alle",
    "sv": "en ett och är du din ditt dina vi vår våra med för utan i på inte mer denna detta dessa som av att den det vara varje mycket alla",
    "no": "en et og er du din ditt dine vi vår våre med for uten i på ikke mer denne dette disse som av å den det være hver veldig alle",
    "fi": "ja on ovat sinun sinä me meidän kanssa ilman ei enemmän tämä nämä joka että se ne olla jokainen hyvin kaikki voit kun myös",
    "pl": "i jest są twój twoja twoje my nasz nasza z dla bez w na nie więcej ten ta to te które który że od do przez być każdy bardzo wszystko się",
}
# Words of the theme editor and of shop interfaces. Theme labels are short ("Bottom left", "Fond onglet"):
# without these, their language is unknown and the AI tends to copy them unchanged.
# Only words that are not also written the same way in another listed language.
_UI_WORDS = {
    "en": "show hide enable disable background text button size spacing padding margin width height border "
          "radius corner heading subheading subtitle title icon icons layout desktop tablet column columns row rows "
          "link links block blocks slide slides arrows dots speed autoplay loop settings alignment left right bottom "
          "small medium bold italic uppercase overlay opacity shadow card cards cart product products price discount "
          "quantity enter here add select selected custom default number scheme primary secondary header footer search "
          "field goal progress free shipping spend get upsell offer special payment trust tutorial watch full when "
          "empty will displayed amount percentage fixed highlight highlighted use words want underlined half screen "
          "body color colors",
    "fr": "afficher masquer activer désactiver couleur couleurs fond texte bouton taille espacement marge largeur "
          "hauteur bordure rayon arrondi titre sous libellé libellés icône colonne colonnes ligne lignes lien liens "
          "bloc diapositive flèches flèche vitesse contenu paramètres alignement gauche droite haut bas petit moyen "
          "gras italique majuscules opacité ombre carte panier produit produits prix remise quantité choisir "
          "personnalisé personnalisée défaut secondaire effet entête recherche objectif barre livraison gratuite "
          "offre paiement confiance tutoriel thème marque onglet onglets étape numéro cercle croix séparateur "
          "défilement avant après avec toutes optionnel optionnelle sélectionnée semaine semaines heures valeur "
          "caractéristique apparence chiffres supérieur maximale séances période",
    "es": "mostrar ocultar activar desactivar color colores fondo texto botón tamaño espaciado margen ancho alto "
          "título subtítulo etiqueta icono fuente columna columnas fila enlace bloque diapositiva flechas velocidad "
          "contenido ajustes configuración alineación izquierda derecha arriba abajo pequeño mediano negrita cursiva "
          "mayúsculas sombra tarjeta carrito producto productos precio descuento cantidad seleccionar personalizado "
          "predeterminado número encabezado búsqueda campo mensaje barra envío oferta pago confianza tema marca "
          "pestaña pestañas paso imagen sección",
}
_WORD_SETS = {code: set(words.split()) | set(_UI_WORDS.get(code, "").split()) for code, words in _WORDS.items()}

_SCRIPTS = {
    "cyrillic": ("Ѐ-ӿ", "ru uk bg be mk kk ky mn tg sr"),
    "greek": ("Ͱ-Ͽ", "el"),
    "arabic": ("؀-ۿݐ-ݿ", "ar fa ur ps ug"),
    "hebrew": ("֐-׿", "he yi"),
    "cjk": ("぀-ヿ一-鿿", "ja zh"),
    "hangul": ("가-힯", "ko"),
    "devanagari": ("ऀ-ॿ", "hi mr ne"),
    "thai": ("฀-๿", "th"),
}
_SCRIPT_OF = {code: chars for chars, codes in _SCRIPTS.values() for code in codes.split()}

# Kept exactly as they are by every translation: HTML tags, Liquid output, placeholders ($time, [percent]),
# web addresses and email addresses. The words of a link ("[here](https://…)") are translated, its address is not.
_TOKEN = re.compile(
    r"<[^>]+>|\{\{.*?\}\}|\$\w+|\[\w+\](?!\()|https?://[^\s()<>\"']+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
)
_LETTER = re.compile(r"[^\W\d_]")
_FONT_NAME = re.compile(r"\b(?:Sans|Serif|Mono|Display|Neue|Grotesk|Garamond|Slab|Condensed)\b")


def plain_text(text: str) -> str:
    return " ".join(_TOKEN.sub(" ", text).split())


def check_language(text: str, lang: str) -> bool | None:
    """True: clearly in `lang`. False: clearly in another language. None: cannot tell."""
    words = plain_text(text)
    letters = _LETTER.findall(words)
    if not letters:
        return True

    lang2 = lang[:2].lower()
    expected = _SCRIPT_OF.get(lang2)
    if expected:
        share = len(re.findall(f"[{expected}]", words)) / len(letters)
        if share >= 0.6:
            return True
        return False if share == 0 and len(words.split()) >= 4 else None
    if any(len(re.findall(f"[{chars}]", words)) / len(letters) > 0.5 for chars, _ in _SCRIPTS.values()):
        return False

    tokens = re.findall(r"[^\W\d_]+", words.lower())
    hits = {code: sum(t in known for t in tokens) for code, known in _WORD_SETS.items()}
    own = hits.pop(lang2, 0)
    best_other = max(hits.values())
    if lang2 in _WORD_SETS and own >= 2 and own >= 2 * best_other:
        return True
    if best_other >= 3 and own * 3 <= best_other:
        return False
    # A short editor label with words of the languages themes are written in, and none of its own
    # ("Padding top mobile", "Fond onglet"). One-letter words ("a", "y", "e") belong to too many languages
    # to count here, and font names ("Open Sans") are kept.
    if lang2 in _WORD_SETS and own == 0 and not _FONT_NAME.search(words):
        words = [t for t in tokens if len(t) > 1]
        foreign = max(sum(t in _WORD_SETS[code] for t in words) for code in _UI_WORDS if code != lang2)
        if foreign and foreign * 3 >= len(words):
            return False
    return None


# ── Translation by the AI ──────────────────────────────────────────────────────

def _same_tokens(a: str, b: str) -> bool:
    """HTML tags, Liquid variables and placeholders must survive the translation, around the text
    as before: Shopify refuses a rich text that does not start with its paragraph tag."""
    def frame(text: str) -> tuple[str | None, str | None]:
        text = text.strip()
        first = re.match(r"<(\w+)", text)
        last = re.search(r"</(\w+)>$", text)
        return (first.group(1) if first else None, last.group(1) if last else None)
    def numbers(text: str) -> list[str]:  # delays, prices, quantities must not change
        return sorted(re.findall(r"\d+", plain_text(text)))
    return sorted(_TOKEN.findall(a)) == sorted(_TOKEN.findall(b)) and frame(a) == frame(b) and numbers(a) == numbers(b)


async def _ask(batch: list[str], lang: str, keep: list[str], flagged: set[str], limits: dict[str, int]) -> dict[str, str]:
    """Ask the AI for every text of `batch` in `lang`. `flagged` texts are surely in another language.

    Flags are only sent for texts asked again: on a first look, the AI given some flagged texts
    tends to rewrite only those and to copy all the others.
    """
    from app.services.theme.ai_generator import call_openrouter  # late import to avoid cycles

    name = f"{language_name(lang)} (ISO code '{lang}')"
    flag_rule = (
        f'\n- Items marked "wrong": true are surely in another language: rewrite each of them entirely in {name}.'
        if any(t in flagged for t in batch) else ""
    )
    system = f"""You make sure that every text of an online store is written in {name}. You answer ONLY with valid JSON.

Rules:
- Give back EVERY item, with its id, written in {name}: rewrite entirely in {name} each text that has words from another language (English, French or any other), and copy unchanged a text that is already in {name}.{flag_rule}
- Names of people, brands, products, fonts and payment methods stay as they are. Never translate: {", ".join(keep) or "-"}.
- Simple everyday words, perfect spelling, polite tone. Same meaning, same length.
- Keep HTML tags and their attributes, emojis, numbers, web addresses and variables ($time, [percent], {{{{ ... }}}}) exactly as they are.
- Keep capital letters when the original is in capitals.
- When an item has "max", its new text must not be longer than "max" characters (shorten it if needed)."""
    items = [
        {"id": i, "text": t, **({"wrong": True} if t in flagged else {}), **({"max": limits[t]} if t in limits else {})}
        for i, t in enumerate(batch)
    ]
    user = f"""{json.dumps(items, ensure_ascii=False)}

Answer with: {{"items": [{{"id": 0, "text": "text in {language_name(lang)}"}}, ...]}} — one entry for every item, {len(batch)} in all."""
    result = await call_openrouter(system, user, temperature=0.2)
    items = result.get("items") if isinstance(result, dict) else result
    if not isinstance(items, list):
        raise ValueError("answer without an item list")
    answers: dict[str, str] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        index, text = item.get("id"), item.get("text")
        if isinstance(index, str) and index.strip().isdigit():  # some models write the id as text
            index = int(index)
        if isinstance(index, int) and 0 <= index < len(batch) and isinstance(text, str) and text.strip():
            answers[batch[index]] = text.strip()
    return answers


def _batches(texts: list[str]) -> list[list[str]]:
    """Groups of texts for one AI call: many short labels, or a few long paragraphs."""
    batches: list[list[str]] = []
    current: list[str] = []
    size = 0
    for text in texts:
        if current and (len(current) >= _BATCH_SIZE or size + len(text) > _BATCH_CHARS):
            batches.append(current)
            current, size = [], 0
        current.append(text)
        size += len(text)
    return batches + [current] if current else batches


def _cache_key(text: str, lang: str) -> str:
    # v4: first look without flags; results kept by earlier versions are not trusted
    return hashlib.sha256(f"v4\0{lang.lower()}\0{text}".encode("utf-8")).hexdigest()


async def _from_cache(texts: list[str], lang: str) -> dict[str, str]:
    """{text: known result}; the result equals the text when it was already in the right language."""
    from app.database import get_cached_translations
    keys = {_cache_key(t, lang): t for t in texts}
    try:
        return {keys[k]: v for k, v in (await get_cached_translations(list(keys))).items()}
    except Exception as e:
        logger.warning("Translation cache unavailable: %s", e)
        return {}


async def _to_cache(results: dict[str, str], lang: str) -> None:
    from app.database import save_cached_translations
    try:
        await save_cached_translations({_cache_key(t, lang): v for t, v in results.items()})
    except Exception as e:
        logger.warning("Translation cache not saved: %s", e)


async def translate_wrong_texts(
    texts, lang: str, keep: list[str], limits: dict[str, int] | None = None,
) -> tuple[dict[str, str], list[str]]:
    """Return ({text: translation}, texts still in another language).

    `limits` gives a maximum length for some texts (Shopify limits section names to 25 characters).
    """
    limits = limits or {}
    names = {k.lower() for k in keep}
    pending = [
        t for t in dict.fromkeys(texts)
        if plain_text(t).lower() not in names and check_language(t, lang) is not True
    ]
    known = await _from_cache(pending, lang)
    # A text remembered as "already right" while it is clearly in another language is asked again
    known = {t: v for t, v in known.items() if v != t or check_language(t, lang) is not False}
    # A remembered translation longer than Shopify accepts here is asked again, shorter
    known = {t: v for t, v in known.items() if t not in limits or len(v) <= limits[t]}
    translations: dict[str, str] = {t: v for t, v in known.items() if v != t}
    pending = [t for t in pending if t not in known]
    certain = {t for t in pending if check_language(t, lang) is False}
    asked = list(pending)
    gate = asyncio.Semaphore(_PARALLEL_CALLS)
    splits = [_MAX_SPLITS]
    ask_limits = dict(limits)  # lowered for a text whose translation came back too long
    flagged: set[str] = set()  # texts asked again because they are surely in another language

    async def run(batch: list[str], tries: int = _MAX_ROUNDS) -> tuple[dict[str, str], list[str]]:
        """(answers, texts that could not be checked)."""
        from app.services.theme.ai_generator import OpenRouterError  # late import to avoid cycles

        error: Exception | None = None
        async with gate:
            for attempt in range(1, tries + 1):
                try:
                    return await _ask(batch, lang, keep, flagged, ask_limits), []
                except Exception as e:  # network, rate limit, invalid answer
                    error = e
                    logger.warning("Language check failed for %d texts: %s", len(batch), e)
                    if attempt < tries:
                        await asyncio.sleep(_RETRY_SECONDS * attempt)
        # The AI could not answer for this group (often one difficult text breaks its JSON):
        # the two halves are asked separately, so that one text never blocks the others.
        refused = isinstance(error, OpenRouterError) and error.status not in (400, 413, 422)
        if len(batch) == 1 or refused or splits[0] <= 0:
            return {}, batch
        splits[0] -= 1
        half = len(batch) // 2
        (a, fa), (b, fb) = await asyncio.gather(run(batch[:half], 1), run(batch[half:], 1))
        return {**a, **b}, fa + fb

    unchecked: list[str] = []
    for _ in range(_MAX_ROUNDS):
        if not pending:
            break
        batches = _batches(pending)
        rejected: set[str] = set()
        answered: set[str] = set()
        for answers, failed in await asyncio.gather(*(run(b) for b in batches)):
            unchecked += failed
            for old, new in answers.items():
                answered.add(old)
                too_long = old in limits and len(new) > limits[old]
                if too_long:  # asked again for a shorter text
                    ask_limits[old] = max(5, ask_limits[old] - (len(new) - limits[old]) - 2)
                if _same_tokens(old, new) and check_language(new, lang) is not False and not too_long:
                    if new != old:
                        translations[old] = new
                else:
                    rejected.add(old)
        # Ask again for texts known to be wrong, texts whose translation was unusable,
        # and texts the AI left out of its answer
        pending = [
            t for t in pending
            if t not in translations and t not in unchecked and (t in certain or t in rejected or t not in answered)
        ]
        flagged.update(t for t in pending if t in certain or t in rejected)

    left = pending + unchecked
    # Remember what was checked: translations, and texts the AI found already right
    await _to_cache(
        {t: translations.get(t, t) for t in asked if t in translations or (t not in left and t not in certain)},
        lang,
    )
    return translations, left


# ── Delivery delay ("3-5 jours ouvrés" is the default of the form) ─────────────

_UNITS = {
    "business_days": {
        "fr": "jours ouvrés", "en": "business days", "de": "Werktage", "es": "días hábiles", "pt": "dias úteis",
        "it": "giorni lavorativi", "nl": "werkdagen", "da": "hverdage", "sv": "arbetsdagar", "no": "virkedager",
        "fi": "arkipäivää", "pl": "dni roboczych", "ru": "рабочих дней",
    },
    "days": {
        "fr": "jours", "en": "days", "de": "Tage", "es": "días", "pt": "dias", "it": "giorni", "nl": "dagen",
        "da": "dage", "sv": "dagar", "no": "dager", "fi": "päivää", "pl": "dni", "ru": "дней",
    },
    "weeks": {
        "fr": "semaines", "en": "weeks", "de": "Wochen", "es": "semanas", "pt": "semanas", "it": "settimane",
        "nl": "weken", "da": "uger", "sv": "veckor", "no": "uker", "fi": "viikkoa", "pl": "tygodni", "ru": "недель",
    },
    "hours": {
        "fr": "heures", "en": "hours", "de": "Stunden", "es": "horas", "pt": "horas", "it": "ore", "nl": "uur",
        "da": "timer", "sv": "timmar", "no": "timer", "fi": "tuntia", "pl": "godzin", "ru": "часов",
    },
}
_UNIT_OF = {
    **{word.lower(): unit for unit, words in _UNITS.items() for word in words.values()},
    "jours ouvrables": "business_days", "working days": "business_days", "h": "hours",
}


async def localize_delay(delay: str, lang: str) -> str:
    """Return the delivery delay in the store's language ("3-5 jours ouvrés" → "3-5 business days")."""
    delay = (delay or "").strip()
    match = re.fullmatch(r"(\d+)(?:\s*(?:-|–|à|a|to|bis|et)\s*(\d+))?\s*([^\d]+?)\.?", delay, re.IGNORECASE)
    unit = _UNIT_OF.get(match.group(3).lower()) if match else None
    word = _UNITS[unit].get(lang[:2].lower()) if unit else None
    if word:
        return f"{'-'.join(n for n in match.groups()[:2] if n)} {word}"
    if not delay or check_language(delay, lang):
        return delay
    translations, _ = await translate_wrong_texts([delay], lang, [])
    return translations.get(delay, delay)


# ── Generated data (before it is shown in the preview) ─────────────────────────

# Not shown to visitors, or replaced by fixed translations
_SKIPPED_KEYS = {"year", "name", "rating", "colors", "color_schemes", "style", "icon"}  # style: the pack's look, icon: an icon name, keywords


def _walk_strings(node, path=()):
    if isinstance(node, dict):
        for key, child in node.items():
            if key not in _SKIPPED_KEYS:
                yield from _walk_strings(child, path + (key,))
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from _walk_strings(child, path + (index,))
    elif isinstance(node, str) and node.strip():
        yield path, node


async def ensure_language(data: dict, lang: str, keep: list[str]) -> dict:
    """Translate in place the generated texts that are not in the requested language."""
    found = list(_walk_strings(data))
    translations, left = await translate_wrong_texts([t for _, t in found], lang, keep)
    for path, text in found:
        if text in translations:
            node = data
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = translations[text]
    if left:
        logger.warning("%d generated texts could not be put in %s", len(left), lang)
    return data


# ── Theme files ────────────────────────────────────────────────────────────────

_TEXT_KEY = re.compile(
    r"(?:^|_)(?:heading|subheading|title|subtitle|text|description|content|label|placeholder|tooltip|"
    r"message|caption|announcement|marquee|newsletter|info|order_number|track|badge|footer)(?:_?\d+)?$"
)
_NOT_TEXT_KEY = re.compile(r"color|_url|liquid|css")
# Text settings that hold a code or a technical value, never translated (a discount code must stay valid)
_TECHNICAL_KEY = re.compile(
    r"(?:^|_)(?:code|coupon|handle|id|class|font|date|time|email|phone|url|link|icon|anchor|color|css|liquid|"
    r"html|svg|format|api|key|token|sku|currency|locale|lang|language)(?:_|s?$)"
)
_NOT_TEXT_VALUE = re.compile(r"^(?:#|https?:|shopify:|//|/|gid:|rgba?\()|\{%|<style|<script|^[a-z0-9][a-z0-9_-]*$")
_SCHEMA = re.compile(r"\{%-?\s*schema\s*-?%\}(.*?)\{%-?\s*endschema\s*-?%\}", re.DOTALL)
_TEXT_SETTING_TYPES = {"text", "textarea", "richtext", "inline_richtext"}


def _is_text(key: str, value) -> bool:
    if not isinstance(value, str) or len(_LETTER.findall(plain_text(value))) < 2:
        return False
    key = key.lower()
    if not _TEXT_KEY.search(key) or _NOT_TEXT_KEY.search(key):
        return False
    return not _NOT_TEXT_VALUE.search(value.strip())


def _load(path: Path):
    try:
        raw = path.read_bytes().decode("utf-8-sig")
        header = COMMENT_PATTERN.match(raw)
        return json.loads(raw[header.end():] if header else raw)
    except (OSError, ValueError):
        return None


def _template_files(root: Path) -> list[Path]:
    return [
        *sorted((root / "templates").rglob("*.json")),
        *sorted((root / "sections").glob("*-group.json")),
        root / "config" / "settings_data.json",
    ]


def _schema_defaults(root: Path) -> dict[tuple[str, str | None], dict[str, str]]:
    """{(section type, block type or None): {setting id: default text}} from the section schemas.

    Every text setting meant for visitors is listed, with "" when it has no default text: its name
    alone does not always tell ("review_count": "20,921 reviews").
    """
    defaults: dict[tuple[str, str | None], dict[str, str]] = {}

    def texts(settings) -> dict[str, str]:
        return {
            s["id"]: s["default"] if _is_text("text", s.get("default")) and not s["default"].startswith("t:") else ""
            for s in settings or []
            if s.get("type") in _TEXT_SETTING_TYPES and isinstance(s.get("id"), str)
            and (_TEXT_KEY.search(s["id"].lower()) or not _TECHNICAL_KEY.search(s["id"].lower()))
        }

    for file in (root / "sections").glob("*.liquid"):
        match = _SCHEMA.search(file.read_text(encoding="utf-8", errors="replace"))
        try:
            schema = json.loads(match.group(1)) if match else {}
            defaults[(file.stem, None)] = texts(schema.get("settings"))
            for block in schema.get("blocks") or []:
                defaults[(file.stem, block.get("type"))] = texts(block.get("settings"))
        except (ValueError, AttributeError, TypeError):
            continue
    return defaults


def _file_texts(data, defaults: dict) -> dict[tuple, str]:
    """{path: text} of one template file, including the schema defaults it relies on."""
    found: dict[tuple, str] = {}

    def settings_of(node: dict, path: tuple, kind: tuple) -> None:
        settings = node.get("settings")
        if not isinstance(settings, dict):
            return
        schema = defaults.get(kind, {})
        for key, value in settings.items():
            if _is_text(key, value) or (key in schema and _is_text("text", value)):
                found[path + ("settings", key)] = value
        # A text missing from the template is displayed with the default of the section code
        for key, value in schema.items():
            if value and key not in settings:
                found[path + ("settings", key)] = value

    def sections_of(sections, path: tuple) -> None:
        if not isinstance(sections, dict):
            return
        for sid, sec in sections.items():
            if not isinstance(sec, dict):
                continue
            settings_of(sec, path + (sid,), (sec.get("type"), None))
            for bid, blk in (sec.get("blocks") or {}).items():
                if isinstance(blk, dict):
                    settings_of(blk, path + (sid, "blocks", bid), (sec.get("type"), blk.get("type")))

    if isinstance(data, dict):
        sections_of(data.get("sections"), ("sections",))
        current = data.get("current")
        if isinstance(current, dict):
            for key, value in current.items():
                if _is_text(key, value):
                    found[("current", key)] = value
            sections_of(current.get("sections"), ("current", "sections"))
    return found


def _locale_file(root: Path, lang: str) -> Path | None:
    files = {
        f.name.removesuffix(".json").removesuffix(".default").lower(): f
        for f in (root / "locales").glob("*.json") if ".schema" not in f.name
    }
    aliases = {"no": ["nb"], "zh": ["zh-cn"], "pt": ["pt-pt", "pt-br"]}
    code = lang.lower()
    for name in [code, *aliases.get(code, []), code.split("-")[0]]:
        if name in files:
            return files[name]
    return next((f for name, f in sorted(files.items()) if name.startswith(code[:2] + "-")), None)


def _flat(node, path=()) -> dict[tuple, str]:
    if isinstance(node, dict):
        return {p: t for k, v in node.items() for p, t in _flat(v, path + (k,)).items()}
    return {path: node} if isinstance(node, str) else {}


def _locale_texts(root: Path, lang: str) -> dict[tuple, str]:
    """Labels of the store in the target language (the theme may ship them untranslated)."""
    target = _locale_file(root, lang)
    texts = _flat(_load(target)) if target else {}
    return {
        path: text for path, text in texts.items()
        if path[0] not in ("shopify", "customer_accounts") and len(_LETTER.findall(plain_text(text))) >= 2
    }


_LIQUID_BLOCK = re.compile(
    r"\{%-?\s*(comment|schema|javascript|stylesheet|style|raw|doc)\b.*?\{%-?\s*end\1\s*-?%\}", re.DOTALL
)
_LIQUID_TAG = re.compile(r"\{%.*?%\}", re.DOTALL)
_LIQUID_OUTPUT = re.compile(r"\{\{.*?\}\}", re.DOTALL)
# A tag, including tags whose name is written by Liquid: <{% if x %}a{% else %}div{% endif %} ...>
_HTML_TAG = re.compile(r"</?(?:([a-zA-Z][\w-]*)|(?=\{[{%]))")
_NOT_READ = ("script", "style", "svg", "code", "pre")
_CSS_PIECE = re.compile(r"(?:min|max)-(?:width|height)\s*:|\b\d+(?:px|rem|vw|vh)\b")  # image sizes, not words
_PLACEHOLDER = re.compile(r"""\splaceholder="([^"{}<>%]+)\"""")
# Never visible text: attribute fragments such as class="... or data-x='...
_ATTRIBUTE = re.compile(r"[\w-]+=[\"']|=\s*$")


def _liquid_texts(source: str) -> list[tuple[int, int]]:
    """Positions of the texts written directly between the HTML tags of a Liquid file.

    Reads the file tag by tag: attributes, code, styles and scripts are never returned.
    """
    spans: list[tuple[int, int]] = []
    i, start, inside_html = 0, 0, False

    def close_text(end: int) -> None:
        text = source[start:end]
        a = start + len(text) - len(text.lstrip())
        b = end - (len(text) - len(text.rstrip()))
        piece = source[a:b]
        if (inside_html and a < b and "\n" not in piece and not _ATTRIBUTE.search(_LIQUID_OUTPUT.sub("", piece))
                and not _CSS_PIECE.search(piece) and len(_LETTER.findall(plain_text(piece))) >= 3):
            spans.append((a, b))

    while i < len(source):
        if source.startswith("{%", i):
            close_text(i)
            match = _LIQUID_BLOCK.match(source, i) or _LIQUID_TAG.match(source, i)
            i = start = match.end() if match else len(source)
        elif source.startswith("{{", i):
            match = _LIQUID_OUTPUT.match(source, i)  # part of the sentence
            i = match.end() if match else len(source)
        elif source.startswith("<!--", i):
            close_text(i)
            end = source.find("-->", i)
            i = start = end + 3 if end >= 0 else len(source)
        elif tag := _HTML_TAG.match(source, i):
            close_text(i)
            i, quote = tag.end(), ""
            while i < len(source):  # read until the real end of the tag
                if match := (_LIQUID_TAG.match(source, i) or _LIQUID_OUTPUT.match(source, i)):
                    i = match.end()
                    continue
                char = source[i]
                i += 1
                if quote:
                    quote = "" if char == quote else quote
                elif char in "\"'":
                    quote = char
                elif char == ">":
                    break
            # The grey text shown inside an empty field is visible text too
            for attr in _PLACEHOLDER.finditer(source, tag.end(), i):
                if len(_LETTER.findall(attr.group(1))) >= 3:
                    spans.append(attr.span(1))
            name = (tag.group(1) or "").lower()
            if name in _NOT_READ and not tag.group(0).startswith("</"):
                end = source.lower().find(f"</{name}", i)
                i = end if end >= 0 else len(source)
            start, inside_html = i, True
        else:
            i += 1
    return spans


def _translate_liquid(source: str, translations: dict[str, str]) -> str:
    """Replace the visible texts of a piece of Liquid/HTML, leaving every other character untouched."""
    for start, end in reversed(_liquid_texts(source)):
        new = translations.get(source[start:end])
        if new and not re.search(r"[<>]|\{%", _TOKEN.sub("", new)):
            source = source[:start] + new + source[end:]
    return source


_CODE_KEYS = ("custom_liquid", "custom_html", "html")


def _file_code(data) -> dict[tuple, str]:
    """{path: code} of the "custom code" blocks of a template file."""
    return {path: text for path, text in _walk_strings(data) if path and path[-1] in _CODE_KEYS}


def _liquid_files(root: Path) -> list[Path]:
    return [f for d in ("layout", "sections", "snippets", "blocks") for f in sorted((root / d).glob("*.liquid"))]


# ── Theme editor labels ───────────────────────────────────────────────────────
# Section names, setting labels, help texts, option labels and default texts written in the theme's
# code (not the "t:" keys, translated by Shopify from locales/*.schema.json).

_EDITOR_KEYS = ("name", "label", "info", "content", "placeholder")
_NAME_LIMIT = 25  # Shopify refuses section and block names longer than this
# In a section or block schema Shopify also refuses a setting label over 70 characters, an option label over 50
# and a help text over 500 ("Invalid schema: setting with id=... label is too long (max 70 characters)"). Theme
# Check does not see it, and a zip upload silently drops the whole section file: Elite's main-product with an
# 82-character French label left the store without a product template, every product page was a 404.
# The limits asked of the AI keep a margin (accents, a different way of counting).
_LABEL_LIMIT, _OPTION_LIMIT, _INFO_LIMIT = 60, 40, 450
_LIQUID_FILE_LIMIT = 256_000  # Shopify documents 256 KB per Liquid file


def _editor_text(value) -> bool:
    return isinstance(value, str) and not value.startswith("t:") and len(_LETTER.findall(plain_text(value))) >= 2


def _editor_strings(schema, settings_file: bool = False) -> list[tuple[tuple, str, int | None]]:
    """(path, text, maximum length) of every label of a section schema (or of settings_schema.json)."""
    found: list[tuple[tuple, str, int | None]] = []

    def text_ids(settings) -> set[str]:
        return {s.get("id") for s in settings or [] if isinstance(s, dict) and s.get("type") in _TEXT_SETTING_TYPES}

    def walk(node, path: tuple, text_settings: set[str], in_settings: bool) -> None:
        if isinstance(node, list):
            for i, child in enumerate(node):
                walk(child, path + (i,), text_settings, in_settings)
            return
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            here = path + (key,)
            if key in _EDITOR_KEYS and _editor_text(value):
                if settings_file:  # settings_schema.json accepts much longer texts
                    limit = None
                elif key == "name":
                    limit = None if in_settings else _NAME_LIMIT
                elif key == "label":
                    limit = _OPTION_LIMIT if len(here) >= 3 and here[-3] == "options" else _LABEL_LIMIT
                else:
                    limit = _INFO_LIMIT if key == "info" else None
                found.append((here, value, limit))
            elif key == "default" and node.get("type") in _TEXT_SETTING_TYPES and _editor_text(value):
                found.append((here, value, None))
            elif key == "settings" and isinstance(value, dict):  # preset values
                for setting_id, setting_value in value.items():
                    if setting_id in text_settings and _editor_text(setting_value):
                        found.append((here + (setting_id,), setting_value, None))
            elif isinstance(value, (dict, list)):
                walk(value, here, text_settings, in_settings or key in ("settings", "options"))

    if settings_file:
        for i, group in enumerate(schema if isinstance(schema, list) else []):
            if i == 0 and isinstance(group, dict) and group.get("name") == "theme_info":
                continue
            walk(group, (i,), set(), False)
        return found

    section_text = text_ids(schema.get("settings"))
    block_text = {b.get("type"): text_ids(b.get("settings")) for b in schema.get("blocks", []) if isinstance(b, dict)}
    for key, value in schema.items():
        if key == "presets" and isinstance(value, list):
            for i, preset in enumerate(value):
                if not isinstance(preset, dict):
                    continue
                if _editor_text(preset.get("name")):
                    found.append((("presets", i, "name"), preset["name"], _NAME_LIMIT))
                walk({"settings": preset.get("settings", {})}, ("presets", i), section_text, False)
                for j, block in enumerate(preset.get("blocks", []) if isinstance(preset.get("blocks"), list) else []):
                    if isinstance(block, dict):
                        walk({"settings": block.get("settings", {})}, ("presets", i, "blocks", j),
                             block_text.get(block.get("type"), set()), False)
        elif key == "name" and _editor_text(value):
            found.append(((key,), value, _NAME_LIMIT))
        elif key == "blocks" and isinstance(value, list):
            for i, block in enumerate(value):
                walk(block, ("blocks", i), set(), False)
        elif key in ("settings", "default"):
            walk({key: value} if key == "default" else value, () if key == "default" else (key,), set(), True)
    return found


def _schema_files(root: Path):
    """(file, parsed schema, is settings_schema.json) of every editable schema of the theme."""
    for file in sorted((root / "sections").glob("*.liquid")) + sorted((root / "blocks").glob("*.liquid")):
        match = _SCHEMA.search(file.read_text(encoding="utf-8", errors="replace"))
        if match:
            try:
                yield file, json.loads(match.group(1)), False
            except ValueError:
                continue
    settings = root / "config" / "settings_schema.json"
    data = _load(settings) if settings.exists() else None
    if isinstance(data, list):
        yield settings, data, True


def editor_texts(root: Path) -> dict[str, int | None]:
    """{label: maximum length} of every label of the theme editor."""
    found: dict[str, int | None] = {}
    for _, schema, settings_file in _schema_files(root):
        for _, text, limit in _editor_strings(schema, settings_file):
            if limit and (found.get(text) is None or found[text] > limit):
                found[text] = limit
            else:
                found.setdefault(text, limit)
    return found


def _set_path(node, path: tuple, value) -> None:
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value


def _translate_editor(root: Path, translations: dict[str, str]) -> set[Path]:
    changed: set[Path] = set()
    for file, schema, settings_file in _schema_files(root):
        edits = [
            (path, translations[text]) for path, text, limit in _editor_strings(schema, settings_file)
            if text in translations and (not limit or len(translations[text]) <= limit)
        ]
        if not edits:
            continue
        for path, value in edits:
            _set_path(schema, path, value)
        dumped = json.dumps(schema, ensure_ascii=False, indent=2)
        if settings_file:
            file.write_bytes((dumped + "\n").encode("utf-8"))
        else:
            source = file.read_text(encoding="utf-8", errors="replace")
            match = _SCHEMA.search(source)
            result = (source[:match.start(1)] + "\n" + dumped + "\n" + source[match.end(1):]).encode("utf-8")
            if len(result) > max(len(source.encode("utf-8")), _LIQUID_FILE_LIMIT):
                # A big file (Elite's main-product is 312 KB) never grows past the size Shopify already accepts
                compact = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
                result = (source[:match.start(1)] + "\n" + compact + "\n" + source[match.end(1):]).encode("utf-8")
            file.write_bytes(result)
        changed.add(file)
    return changed


def collect_theme_texts(root: Path, lang: str) -> list[str]:
    """Every text a visitor of this theme can read, outside of the store's own content."""
    defaults = _schema_defaults(root)
    texts: list[str] = []
    for file in _template_files(root):
        data = _load(file)
        texts += _file_texts(data, defaults).values()
        for code in _file_code(data).values():
            texts += [code[a:b] for a, b in _liquid_texts(code)]
    texts += _locale_texts(root, lang).values()
    for file in _liquid_files(root):
        source = file.read_bytes().decode("utf-8", errors="replace")
        texts += [source[a:b] for a, b in _liquid_texts(source)]
    texts += list(editor_texts(root))
    return list(dict.fromkeys(texts))


def apply_translations(root: Path, lang: str, translations: dict[str, str]) -> set[str]:
    """Write the translations everywhere their original text appears. Returns the modified files."""
    if not translations:
        return set()
    modified: set[str] = set()

    def edit(file: Path, texts: dict[tuple, str], code: dict[tuple, str] = {}) -> None:
        edits = {p: translations[t] for p, t in texts.items() if t in translations}
        edits |= {p: new for p, c in code.items() if (new := _translate_liquid(c, translations)) != c}
        try:
            if apply_edits(file, edits):
                modified.add(file.relative_to(root).as_posix())
        except (ValueError, IndexError, AttributeError) as e:  # not plain JSON: leave the file alone
            logger.warning("Could not translate %s: %s", file.name, e)

    defaults = _schema_defaults(root)
    for file in _template_files(root):
        data = _load(file)
        edit(file, _file_texts(data, defaults), _file_code(data))
    target = _locale_file(root, lang)
    if target is not None:
        edit(target, _locale_texts(root, lang))

    for file in _liquid_files(root):
        source = file.read_bytes().decode("utf-8", errors="replace")
        result = _translate_liquid(source, translations)
        if result != source:
            file.write_bytes(result.encode("utf-8"))
            modified.add(file.relative_to(root).as_posix())
    modified |= {f.relative_to(root).as_posix() for f in _translate_editor(root, translations)}
    return modified


async def find_theme_translations(structure, apply, lang: str, keep: list[str]) -> tuple[dict[str, str], list[str]]:
    """Build the final theme in a temporary copy and translate whatever is in another language.

    `apply(copy)` must inject the generated texts into the given ThemeStructure.
    """
    from app.services.theme.theme_parser import ThemeStructure, load_editable_files

    def build() -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "theme"
            # Only the files holding texts: images and scripts would make the copy slow
            for folder in ("templates", "sections", "snippets", "blocks", "layout", "locales", "config"):
                if (structure.extract_dir / folder).is_dir():
                    shutil.copytree(structure.extract_dir / folder, root / folder)
            trial = ThemeStructure(session_id=structure.session_id, extract_dir=root)
            load_editable_files(trial)
            apply(trial)
            return collect_theme_texts(root, lang), editor_texts(root)

    texts, labels = await asyncio.to_thread(build)
    return await translate_wrong_texts(texts, lang, keep, {t: n for t, n in labels.items() if n})
