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

_BATCH_SIZE = 50
_PARALLEL_CALLS = 3
_MAX_ROUNDS = 3
_RETRY_SECONDS = 4

# ── Local language check ───────────────────────────────────────────────────────

# Frequent words that are typical of one language. Words shared by neighbouring languages
# are listed for each of them: a tie is "unknown" and goes to the AI.
_WORDS = {
    "fr": "le la les un une des du de et est vous votre vos nous notre nos avec pour sans dans sur pas plus ce cette ces qui que au aux en par son sa ses être avez sont chaque très tout",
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
_WORD_SETS = {code: set(words.split()) for code, words in _WORDS.items()}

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

_TOKEN = re.compile(r"<[^>]+>|\{\{.*?\}\}|\$\w+|\[\w+\]")
_LETTER = re.compile(r"[^\W\d_]")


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
    return None


# ── Translation by the AI ──────────────────────────────────────────────────────

def _same_tokens(a: str, b: str) -> bool:
    """HTML tags, Liquid variables and placeholders must survive the translation."""
    return sorted(_TOKEN.findall(a)) == sorted(_TOKEN.findall(b))


async def _ask(batch: list[str], lang: str, keep: list[str], certain: set[str]) -> dict[str, str]:
    from app.services.theme.ai_generator import call_openrouter  # late import to avoid cycles

    name = f"{language_name(lang)} (ISO code '{lang}')"
    system = f"""You make sure that every text of an online store is written in {name}. You answer ONLY with valid JSON.

Rules:
- Return only the items containing words from a language other than {name}, entirely rewritten in {name}. Words identical in both languages are fine.
- Items marked "wrong": true are in another language: always return them.
- Simple everyday words, perfect spelling, polite tone. Same meaning, same length.
- Keep HTML tags and their attributes, emojis, numbers and variables ($time, [percent], {{{{ ... }}}}) exactly as they are.
- Keep capital letters when the original is in capitals.
- Never translate brand and product names: {", ".join(keep) or "-"}."""
    items = [{"id": i, "text": t, **({"wrong": True} if t in certain else {})} for i, t in enumerate(batch)]
    user = f"""{json.dumps(items, ensure_ascii=False)}

Answer with: {{"items": [{{"id": 0, "text": "text in {language_name(lang)}"}}]}} — an empty list if everything is already in {name}."""
    result = await call_openrouter(system, user)
    answers: dict[str, str] = {}
    for item in result.get("items", []):
        index, text = item.get("id"), item.get("text")
        if isinstance(index, int) and 0 <= index < len(batch) and isinstance(text, str) and text.strip():
            answers[batch[index]] = text.strip()
    return answers


async def translate_wrong_texts(texts, lang: str, keep: list[str]) -> tuple[dict[str, str], list[str]]:
    """Return ({text: translation}, texts still in another language)."""
    names = {k.lower() for k in keep}
    pending = [
        t for t in dict.fromkeys(texts)
        if plain_text(t).lower() not in names and check_language(t, lang) is not True
    ]
    certain = {t for t in pending if check_language(t, lang) is False}
    translations: dict[str, str] = {}
    gate = asyncio.Semaphore(_PARALLEL_CALLS)

    async def run(batch: list[str]) -> dict[str, str] | None:
        async with gate:
            for attempt in range(1, _MAX_ROUNDS + 1):
                try:
                    return await _ask(batch, lang, keep, certain)
                except Exception as e:  # network, rate limit, invalid answer
                    logger.warning("Language check failed for %d texts: %s", len(batch), e)
                    if attempt < _MAX_ROUNDS:
                        await asyncio.sleep(_RETRY_SECONDS * attempt)
            return None

    unchecked: list[str] = []
    for _ in range(_MAX_ROUNDS):
        if not pending:
            break
        batches = [pending[i:i + _BATCH_SIZE] for i in range(0, len(pending), _BATCH_SIZE)]
        rejected: set[str] = set()
        for batch, answers in zip(batches, await asyncio.gather(*(run(b) for b in batches))):
            if answers is None:
                unchecked += batch
                continue
            for old, new in answers.items():
                if _same_tokens(old, new) and check_language(new, lang) is not False:
                    if new != old:
                        translations[old] = new
                else:
                    rejected.add(old)
        # Ask again only for texts known to be wrong, or whose translation was unusable
        pending = [
            t for t in pending
            if t not in translations and t not in unchecked and (t in certain or t in rejected)
        ]

    return translations, pending + unchecked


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
_SKIPPED_KEYS = {"year", "name", "rating", "colors", "color_schemes"}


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
    """{(section type, block type or None): {setting id: default text}} from the section schemas."""
    defaults: dict[tuple[str, str | None], dict[str, str]] = {}

    def texts(settings) -> dict[str, str]:
        return {
            s["id"]: s["default"] for s in settings or []
            if s.get("type") in _TEXT_SETTING_TYPES and "id" in s
            and _is_text("text", s.get("default")) and not s["default"].startswith("t:")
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
        for key, value in settings.items():
            if _is_text(key, value):
                found[path + ("settings", key)] = value
        # A text missing from the template is displayed with the default of the section code
        for key, value in defaults.get(kind, {}).items():
            if key not in settings:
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
_HTML_TAG = re.compile(r"</?([a-zA-Z][\w-]*)")
_NOT_READ = ("script", "style", "svg", "code", "pre")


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
        if inside_html and a < b and "\n" not in source[a:b] and len(_LETTER.findall(plain_text(source[a:b]))) >= 3:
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
            name = tag.group(1).lower()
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
            return collect_theme_texts(root, lang)

    texts = await asyncio.to_thread(build)
    return await translate_wrong_texts(texts, lang, keep)
