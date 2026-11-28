from app.prompts.copy_style import (
    SPEC_TITLES_RULE, build_product_context, explains_usage, final_check, image_note, language_rules,
    specs_title_format, style_guide,
)


def build_homepage_prompt(context: dict) -> tuple[str, str]:
    """Prompt homepage — schéma identique à mock_generator.py / theme_modifier.py."""

    quality_rule, lang_note = language_rules(context.get("language", "fr"))
    store = context["store_name"]

    if explains_usage(context):
        third = ("Comment ça marche, en quelques mots", "Les gestes dans l'ordre, <strong>très simplement</strong>.")
        sixth = "Facile à utiliser, ou troisième angle marketing"
        feature = "Facilité d'utilisation, 2 à 5 mots"
    else:
        third = ("Un bénéfice que le client ressent tous les jours", "2 phrases concrètes avec <strong>le bénéfice</strong>.")
        sixth = "Troisième angle marketing"
        feature = "Avantage pratique, 2 à 5 mots"

    system = f"""Tu écris les textes de boutiques en ligne qui vendent. Tu es connu pour une chose : tout le monde comprend tes textes du premier coup, et ils donnent envie d'acheter.
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

{quality_rule}

{style_guide(context)}

FORMAT :
- Les champs "text" richtext utilisent du HTML (<p>, <strong>).
- Les champs inline (benefits.text, comparison.description, tooltip, specs.description) utilisent uniquement <strong> et <em>, SANS balises de bloc (<p>, <ul>...).
- Les titres sont du texte simple, sans HTML.
- Chaque champ HTML contient au moins un <strong> sur les mots les plus importants.
- Les textes sont courts : 2 phrases maximum.
- Le slogan suit le format : NomBoutique : promesse courte et simple."""

    user = f"""{build_product_context(context)}

{lang_note}
{image_note(context)}
Écris tous les textes de la page d'accueil. Réponds en JSON avec ce schéma EXACT :

{{
  "slogan": "{store} : l'angle marketing principal dit simplement, 10 mots maximum",
  "cta_button_text": "Texte du bouton : un verbe simple au « vous », 1 à 3 mots",
  "welcome": {{
    "title": "Titre de bienvenue simple",
    "text": "<p>Phrase 1 : ce que fait le produit. Phrase 2 : <strong>ce que ça change</strong> pour le client.</p>"
  }},
  "benefits": [
    {{"title": "Avantage 1 en 2 à 5 mots", "text": "Ce que le client y gagne, <strong>dit simplement</strong> (1 phrase)"}},
    {{"title": "Avantage 2, une autre idée", "text": "1 phrase avec <strong>mots importants</strong>"}},
    {{"title": "Avantage 3, une autre idée", "text": "1 phrase avec <strong>mots importants</strong>"}}
  ],
  "advantages": [
    {{"title": "Angle marketing principal : la grande raison d'acheter", "text": "<p>2 phrases : la promesse dans la vie du client, avec <strong>l'avantage</strong>.</p>"}},
    {{"title": "Le problème du client et la solution", "text": "<p>Phrase 1 : le problème, comme le client le vit. Phrase 2 : <strong>comment le produit le règle</strong>.</p>"}},
    {{"title": "{third[0]}", "text": "<p>{third[1]}</p>"}},
    {{"title": "Avant / après : ce qui change dans la journée", "text": "<p>Phrase 1 : sans le produit. Phrase 2 : <strong>avec le produit</strong>.</p>"}},
    {{"title": "Deuxième angle marketing", "text": "<p>2 phrases concrètes avec <strong>l'avantage</strong>.</p>"}},
    {{"title": "{sixth}", "text": "<p>2 phrases concrètes avec <strong>l'avantage</strong>.</p>"}},
    {{"title": "Ce que ce produit a de différent", "text": "<p>Une caractéristique vraie, puis <strong>à quoi elle sert</strong>.</p>"}}
  ],
  "comparison": {{
    "title": "Titre simple (ex : Pourquoi choisir {store} ?)",
    "description": "1 phrase simple avec <strong>mots importants</strong>",
    "items": [
      {{"feature": "Avantage propre au produit, 2 à 5 mots", "tooltip": "Explication en 1 phrase avec <strong>mots importants</strong>"}},
      {{"feature": "Autre avantage, 2 à 5 mots", "tooltip": "1 phrase"}},
      {{"feature": "{feature}", "tooltip": "1 phrase"}},
      {{"feature": "Caractéristique utile, 2 à 5 mots", "tooltip": "1 phrase"}},
      {{"feature": "Ce qui change pour le client, 2 à 5 mots", "tooltip": "1 phrase"}}
    ]
  }},
  "specs": {{
    "title": "{specs_title_format(context)}",
    "items": [
      {{"title": "Avantage 1 en EXACTEMENT 2 mots", "description": "Cet avantage expliqué en 1 phrase, avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 2 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 3 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 4 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}}
    ]
  }}
}}

{SPEC_TITLES_RULE}

CONTRAINTES :
- Exactement 3 benefits, 7 advantages, 5 comparison.items, 4 specs.items
- Les textes entre guillemets ci-dessus sont des consignes : remplace-les par de vrais textes, ne les recopie pas
- advantages : titres de 3 à 9 mots, 7 idées différentes, dans l'ordre demandé. Le 4e (avant / après) et le 5e sont affichés l'un sous l'autre sur la page produit : titres et textes totalement différents
- comparison.items[].feature : 2 à 5 mots, propre à CE produit
- {lang_note}

{final_check(context)}"""

    return system, user
