from app.prompts.copy_style import build_product_context, explains_usage, final_check, style_guide


def build_faq_prompt(context: dict) -> tuple[str, str]:
    """Prompt FAQ — schéma identique à mock_generator.py / theme_modifier.py.

    Schema : {"faq": {"title": str, "items": [{"question": str, "answer": str}]}}
    """

    lang = context.get("language", "fr")
    lang2 = lang[:2].lower()

    # ── Language instruction (placed first so it overrides everything) ─────────
    _lang_map = {
        "fr": ("fr", "FRANÇAIS", "Génère TOUS les textes en FRANÇAIS parfait. Tous les accents sont obligatoires : é, è, ê, ë, à, â, ç, ù, û, î, ô, œ. Conjugaison et grammaire irréprochables. Zero mot sans accent."),
        "en": ("en", "ENGLISH", "Generate ALL texts in ENGLISH. Use perfect English grammar, spelling and punctuation. Do NOT write any French."),
        "de": ("de", "GERMAN",  "Erstelle ALLE Texte auf DEUTSCH. Perfekte Grammatik, Rechtschreibung, alle Umlaute (ä, ö, ü, ß). Kein Französisch."),
        "da": ("da", "DANISH",  "Generer ALLE tekster på DANSK. Perfekt dansk grammatik og stavning. Brug alle danske tegn (æ, ø, å). Ingen fransk tekst."),
        "sv": ("sv", "SWEDISH", "Generera ALLA texter på SVENSKA. Perfekt svensk grammatik och stavning. Använd alla svenska tecken (å, ä, ö). Ingen franska."),
        "no": ("no", "NORWEGIAN", "Generer ALLE tekster på NORSK. Perfekt norsk grammatik og stavemåte. Ingen fransk tekst."),
        "fi": ("fi", "FINNISH", "Luo KAIKKI tekstit SUOMEKSI. Täydellinen suomen kielioppi ja oikeinkirjoitus. Ei ranskaa."),
        "es": ("es", "SPANISH", "Genera TODOS los textos en ESPAÑOL. Gramática y ortografía perfectas, todos los acentos (á, é, í, ó, ú, ñ, ü). Sin francés."),
        "pt": ("pt", "PORTUGUESE", "Gera TODOS os textos em PORTUGUÊS. Gramática e ortografia perfeitas, todos os acentos. Sem francês."),
        "it": ("it", "ITALIAN", "Genera TUTTI i testi in ITALIANO. Grammatica e ortografia perfette, tutti gli accenti. Niente francese."),
        "nl": ("nl", "DUTCH",   "Genereer ALLE teksten in het NEDERLANDS. Perfecte grammatica en spelling. Geen Frans."),
        "pl": ("pl", "POLISH",  "Generuj WSZYSTKIE teksty po POLSKU. Perfekcyjna gramatyka i pisownia, wszystkie znaki diakrytyczne. Bez francuskiego."),
        "ru": ("ru", "RUSSIAN", "Создавай ВСЕ тексты на РУССКОМ. Идеальная грамматика и орфография. Никакого французского."),
    }
    _code, _lang_name, lang_instruction = _lang_map.get(lang2, (
        lang2, lang.upper(),
        f"CRITICAL: Generate ALL texts in the language with ISO code '{lang}'. Perfect grammar, all required special characters. Do NOT write any French or English."
    ))

    # ── FAQ title translation ──────────────────────────────────────────────────
    _faq_titles = {
        "fr": "Questions Fréquentes",
        "en": "Frequently Asked Questions",
        "de": "Häufig gestellte Fragen",
        "da": "Ofte stillede spørgsmål",
        "sv": "Vanliga frågor",
        "no": "Vanlige spørsmål",
        "fi": "Usein kysytyt kysymykset",
        "es": "Preguntas Frecuentes",
        "pt": "Perguntas Frequentes",
        "it": "Domande Frequenti",
        "nl": "Veelgestelde vragen",
        "pl": "Często zadawane pytania",
        "ru": "Часто задаваемые вопросы",
    }
    faq_title = _faq_titles.get(lang2, "FAQ")

    if explains_usage(context):
        second = ("How do I use it / how does it work?", "The gestures in order, <strong>very simply</strong>.")
        usage_rule = ""
    else:
        second = ("What is it made of, how big is it, or what makes it different?", "A real feature and <strong>the advantage it brings</strong>.")
        usage_rule = "\n- Everyday product: NO question and NO answer about how it works or how to use it. Only advantages, features, quality, style, delivery and returns."

    system = f"""You write the FAQ of online stores. Your answers are so simple that anyone understands them at once, and they remove the last doubt before buying.

CRITICAL LANGUAGE RULE — ABSOLUTE PRIORITY: {lang_instruction}
Every single word in the output JSON must be in {_lang_name}. Questions, answers, title — ALL in {_lang_name}. This rule overrides everything else.

{style_guide(context)}

FORMAT RULES:
- Answers use richtext HTML (<p>, <strong>)
- Questions are plain text, no HTML
- Questions must be SHORT and natural, the way a customer speaks: 5 to 10 words maximum
- Each answer: 2 or 3 short sentences, with one or two <strong> tags around the most important words
- Respond ONLY with valid JSON, no surrounding text"""

    user = f"""{build_product_context(context)}

LANGUAGE: {_lang_name} — {lang_instruction}

Delivery time: {context.get('delivery_delay') or 'not given'} — Returns accepted within: {context.get('return_policy_days') or 'not given'} days

Write the 5 questions a customer really asks before buying this product, with their answers, in {_lang_name}.
Respond in JSON with this EXACT schema:

{{
  "faq": {{
    "title": "{faq_title}",
    "items": [
      {{"question": "What does it do for me? (main benefit / marketing angle)", "answer": "<p>Simple answer with <strong>the main benefit</strong>.</p>"}},
      {{"question": "{second[0]}", "answer": "<p>{second[1]}</p>"}},
      {{"question": "Is it made for me? (who it is for)", "answer": "<p>Simple answer with <strong>important words</strong>.</p>"}},
      {{"question": "A real doubt before buying this product", "answer": "<p>Honest answer that reassures, with <strong>important words</strong>.</p>"}},
      {{"question": "Delivery and returns", "answer": "<p>Delivery time and returns, only with <strong>the information above</strong>.</p>"}}
    ]
  }}
}}

CONSTRAINTS:
- Exactly 5 items in faq.items
- The texts above are instructions: replace them with real questions and answers, never copy them
- ALL text MUST be in {_lang_name} — title, questions, answers
- The title must be exactly: "{faq_title}"
- Questions: plain text, NO HTML, 5 to 10 words each
- Answers: HTML with <p> and <strong>{usage_rule}

{final_check(context)}"""

    return system, user
