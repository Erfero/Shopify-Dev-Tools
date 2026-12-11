from app.services.theme.elite_code import BENEFIT_ICONS
from app.prompts.copy_style import (
    SPEC_TITLES_RULE, build_product_context, explains_usage, final_check, image_note, language_rules,
    specs_title_format, style_guide,
)

_INGREDIENTS_HEADING = {
    "fr": "Nos ingrédients",
    "en": "Our ingredients",
    "de": "Unsere Zutaten",
    "es": "Nuestros ingredientes",
    "it": "I nostri ingredienti",
    "pt": "Nossos ingredientes",
    "nl": "Onze ingrediënten",
    "da": "Vores ingredienser",
    "sv": "Våra ingredienser",
    "no": "Våre ingredienser",
    "fi": "Ainesosamme",
    "pl": "Nasze składniki",
    "cs": "Naše ingredience",
    "sk": "Naše ingrediencie",
    "ro": "Ingredientele noastre",
    "hu": "Összetevőink",
    "tr": "Malzemelerimiz",
    "ar": "مكوناتنا",
    "zh": "我们的成分",
    "ja": "私たちの成分",
    "ko": "우리 성분",
    "ru": "Наши ингредиенты",
    "uk": "Наші інгредієнти",
    "el": "Τα συστατικά μας",
}

# Title of the 3rd accordion when the product has no ingredients
_FEATURES_HEADING = {
    "fr": "Caractéristiques",
    "en": "Features",
    "de": "Eigenschaften",
    "es": "Características",
    "it": "Caratteristiche",
    "pt": "Características",
    "nl": "Kenmerken",
    "da": "Egenskaber",
    "sv": "Egenskaper",
    "no": "Egenskaper",
    "fi": "Ominaisuudet",
    "pl": "Cechy produktu",
    "ru": "Характеристики",
}

_GENDER_LABELS = {
    "fr": {"homme": ("hommes", "homme"), "mixte": ("personnes", "personne"), "femme": ("femmes", "femme")},
    "en": {"homme": ("men", "man"), "mixte": ("people", "person"), "femme": ("women", "woman")},
    "de": {"homme": ("Männer", "Mann"), "mixte": ("Personen", "Person"), "femme": ("Frauen", "Frau")},
    "es": {"homme": ("hombres", "hombre"), "mixte": ("personas", "persona"), "femme": ("mujeres", "mujer")},
    "it": {"homme": ("uomini", "uomo"), "mixte": ("persone", "persona"), "femme": ("donne", "donna")},
    "pt": {"homme": ("homens", "homem"), "mixte": ("pessoas", "pessoa"), "femme": ("mulheres", "mulher")},
    "nl": {"homme": ("mannen", "man"), "mixte": ("mensen", "persoon"), "femme": ("vrouwen", "vrouw")},
    "da": {"homme": ("mænd", "mand"), "mixte": ("personer", "person"), "femme": ("kvinder", "kvinde")},
    "sv": {"homme": ("män", "man"), "mixte": ("personer", "person"), "femme": ("kvinnor", "kvinna")},
    "no": {"homme": ("menn", "mann"), "mixte": ("personer", "person"), "femme": ("kvinner", "kvinne")},
    "fi": {"homme": ("miestä", "mies"), "mixte": ("henkilöä", "henkilö"), "femme": ("naista", "nainen")},
    "pl": {"homme": ("mężczyzn", "mężczyzna"), "mixte": ("osób", "osoba"), "femme": ("kobiet", "kobieta")},
    "ru": {"homme": ("мужчин", "мужчина"), "mixte": ("человек", "человек"), "femme": ("женщин", "женщина")},
}


def build_product_page_prompt(context: dict) -> tuple[str, str]:
    """Prompt page produit — schéma identique à mock_generator.py / theme_modifier.py."""
    icon_names = ", ".join(BENEFIT_ICONS)  # the benefits' icons of Elite's product page

    lang = context.get("language", "fr")
    lang2 = lang.lower()[:2]

    gender = context.get("target_gender", "femme")
    gender_map = _GENDER_LABELS.get(lang2, _GENDER_LABELS["fr"])
    gender_key = gender.lower() if gender.lower() in gender_map else "femme"
    plural_label, _ = gender_map[gender_key]

    ingredients_heading = _INGREDIENTS_HEADING.get(lang2, "Our ingredients")
    features_heading = _FEATURES_HEADING.get(lang2, "")
    features_rule = (
        f"EXACTEMENT '{features_heading}'" if features_heading
        else "'Caractéristiques' traduit dans la langue cible"
    )
    quality_rule, lang_note = language_rules(lang)

    if explains_usage(context):
        third_benefit = "Facile à utiliser : le geste (3 à 8 mots)"
        second_accordion = (
            "Comment ça marche (texte simple, dans la langue cible)",
            "<p>Le principe en 1 phrase simple.</p><ul><li>Le <strong>premier geste</strong></li>"
            "<li>Le deuxième geste</li><li>Le résultat pour le client</li></ul>",
        )
        second_accordion_rule = "how_it_works : 3 ou 4 étapes dans l'ordre, une action par étape"
        ugc_example = "Regardez comme c'est facile"
    else:
        third_benefit = "Un avantage pratique de plus (3 à 8 mots)"
        second_accordion = (
            "« Ses avantages » dans la langue cible (texte simple)",
            "<ul><li><strong>Avantage</strong> : ce que ça change pour le client</li>...</ul>",
        )
        second_accordion_rule = (
            "how_it_works : ce champ présente ici LES AVANTAGES (4 ou 5 lignes, un avantage ou bénéfice "
            "par ligne). Aucune étape, aucun geste, aucune explication d'utilisation"
        )
        ugc_example = "Regardez comme il est beau"

    mini_reviews = f'''  "mini_reviews": [
    {{"name": "First name N. (consistent with {gender} audience)", "text": "Short review: 2 simple sentences, no HTML."}},
    {{"name": "First name N.", "text": "Different short review: 2 sentences."}},
    {{"name": "First name N.", "text": "Different short review: 2 sentences."}}
  ],
'''
    used_titles = ""
    if context.get("home_spec_titles"):
        used_titles = (
            "\n- Titres déjà pris sur la page d'accueil, à ne pas reprendre : "
            + ", ".join(context["home_spec_titles"])
        )

    system = f"""Tu écris les pages produit de boutiques en ligne qui vendent. Tu es connu pour une chose : tout le monde comprend tes textes du premier coup, et ils donnent envie d'acheter.
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

{quality_rule}

{style_guide(context)}

FORMAT :
- Les champs "text" richtext utilisent du HTML (<p>, <strong>, et <ul><li> quand c'est demandé).
- Les titres, ugc_heading et short_titles sont du texte simple, sans HTML.
- Les textes des mini_reviews sont du texte simple (pas de HTML).
- Chaque champ HTML contient au moins un <strong> sur les mots les plus importants.
- Les textes sont courts : 2 paragraphes de 2 phrases maximum (les listes de how_it_works et adoption suivent leur propre consigne).

PAGE PRODUIT : écris comme un bon vendeur qui montre l'objet au client, pas comme une fiche à remplir. Les titres sont libres et naturels. Aucune phrase du genre « +5000 personnes l'ont adopté »."""

    user = f"""{build_product_context(context)}

Public : {plural_label}
{lang_note}
{image_note(context)}
Écris les textes de la page produit. Réponds en JSON avec ce schéma EXACT :

{{
  "product_benefits": [
    {{"short_title": "Angle marketing principal, dit simplement (3 à 8 mots)", "description": "Ce que le client y gagne (1 phrase)", "icon": "nom d'icône"}},
    {{"short_title": "Le problème qui disparaît (3 à 8 mots)", "description": "1 phrase", "icon": "nom d'icône"}},
    {{"short_title": "{third_benefit}", "description": "1 phrase", "icon": "nom d'icône"}},
    {{"short_title": "Une caractéristique et son avantage (3 à 8 mots)", "description": "1 phrase", "icon": "nom d'icône"}},
    {{"short_title": "Ce qui change dans la journée du client (3 à 8 mots)", "description": "1 phrase", "icon": "nom d'icône"}}
  ],
  "product_description": {{
    "heading": "Titre simple (texte simple)",
    "text": "<p>Ce qu'est le produit et <strong>ce qu'il fait</strong>.</p><p>Pour qui, quand, et <strong>ce que ça change</strong>.</p>"
  }},
  "how_it_works": {{
    "heading": "{second_accordion[0]}",
    "text": "{second_accordion[1]}"
  }},
  "adoption": {{
    "heading": "Produit à base d'ingrédients (savon, crème, huile, sérum, shampoing, tisane...) → EXACTEMENT '{ingredients_heading}'. Sinon → {features_rule}",
    "text": "Produit à base d'ingrédients → '<ul><li><strong>Ingrédient</strong> : à quoi il sert</li>...</ul>'. Sinon → '<ul><li><strong>Caractéristique</strong> : à quoi elle sert</li>...</ul>'. 3 à 5 lignes, uniquement des choses écrites par le vendeur ou visibles sur les photos."
  }},
  "ugc_heading": "Titre court au-dessus des vidéos du produit en action (ex : {ugc_example})",
{mini_reviews}  "product_specs": {{
    "title": "{specs_title_format(context)}",
    "items": [
      {{"title": "Avantage 1 en EXACTEMENT 2 mots", "description": "Cet avantage expliqué en 1 phrase, avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 2 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 3 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}},
      {{"title": "Avantage 4 en EXACTEMENT 2 mots", "description": "1 phrase avec <strong>mots importants</strong>"}}
    ]
  }}
}}

{SPEC_TITLES_RULE}{used_titles}

CONTRAINTES :
- Exactement 5 product_benefits, {"" if not mini_reviews else "3 mini_reviews, "}4 product_specs.items
- Les textes entre guillemets ci-dessus sont des consignes : remplace-les par de vrais textes, ne les recopie pas
- {second_accordion_rule}
- product_specs : des avantages différents de ceux de product_benefits
- product_benefits.icon : l'icône qui illustre le mieux l'avantage, un nom de cette liste exactement : {icon_names}
{"- Les mini_reviews.text sont en texte simple (AUCUN HTML)" if mini_reviews else ""}
- {lang_note}

{final_check(context)}"""

    return system, user
