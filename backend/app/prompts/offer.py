"""Prompt of the offer texts: the pack above the buy button, the countdown, the announcement bar and
the "How it works" section. Schema identical to mock_generator._mock_offer and elite_modifier."""
from app.prompts.copy_style import build_product_context, explains_usage, final_check, image_note, language_rules, style_guide

BUNDLE_STYLES = ("classic", "images", "gifts")


def build_offer_prompt(context: dict) -> tuple[str, str]:
    quality_rule, lang_note = language_rules(context.get("language", "fr"))

    if explains_usage(context):
        steps_rule = ("Les 4 étapes pour se servir du produit, dans l'ordre, une action par étape "
                      "(ex. pour un avion en papier motorisé : « Chargez », « Pliez et clipsez », « Volez », "
                      "« Crash ? On replie »).")
        note_rule = "Un conseil honnête et utile pour bien s'en servir (ex. : « Honnêtement : ça reste du papier. Volez dehors, par temps calme. »)"
    else:
        steps_rule = ("Produit de tous les jours : AUCUNE explication d'utilisation. Les 4 étapes du parcours du client : "
                      "choisir, recevoir, profiter du produit au quotidien, être satisfait ou remboursé.")
        note_rule = "Une phrase rassurante et honnête (livraison, retours ou garantie)"

    system = f"""Tu écris les offres de boutiques en ligne qui vendent : packs, minuteur d'offre, bandeau d'annonce et section « Comment ça marche ». Tout le monde comprend tes textes du premier coup.
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

{quality_rule}

{style_guide(context)}

LE PACK (au-dessus du bouton d'ajout au panier) : 3 offres du même produit, comme les applications de packs (Kaching Bundles).
Choisis le style qui va le mieux au produit :
- "classic" : objets du quotidien, mode, accessoires, gadgets (boutons ronds, titres simples) ;
- "images" : produits qu'on utilise et qu'on rachète (savon, crème, complément, recharge) : packs « cure », étiquette à côté du titre ;
- "gifts" : beauté, soins, routines : titres en majuscules, bandeaux « OFFRE DÉCOUVERTE », « LA PLUS POPULAIRE ».
Chaque offre a des nombres : "buy" = articles payés, "free" = articles offerts en plus, "discount_percent" = réduction sur le total.
Le titre dit EXACTEMENT ce que disent les nombres :
- buy 1, free 0, discount_percent 0 → « 1 acheté » / « L'essentiel »
- buy 2, free 0, discount_percent 15 → « 1 acheté, le 2e à -30 % » (2 articles, -15 % sur le total = -30 % sur le 2e)
- buy 2, free 0, discount_percent 20 → « 2 achetés = -20 % »
- buy 3, free 1 → « 3 achetés = 1 offert » (4 articles, on en paie 3)
- buy 1, free 2 → « 1 acheté = 2 offerts » (3 articles, on en paie 1 : seulement pour un petit prix)
Exemples de textes qui marchent (à adapter au produit, jamais à recopier) :
- classic : sous-titres « Livraison gratuite », bandeaux « LE PLUS POPULAIRE », « MEILLEURE VENTE » ;
- images : étiquettes « CURE 60 JOURS », « CURE 100 JOURS », sous-titres « Premiers résultats visibles dès 7 jours », bandeaux « Best-Seller », « Le plus rentable » ;
- gifts : titres « L'ESSENTIEL », « LA ROUTINE », « LA CURE COMPLÈTE », sous-titres « Idéal pour découvrir », « Pour de vrais résultats sur la durée ».
Les sous-titres donnent l'avantage de l'offre pour le client. Pas de faux stock (« plus que 7 »), pas de chiffre inventé."""

    user = f"""{build_product_context(context)}

{lang_note}
{image_note(context)}
Écris les textes des offres. Réponds en JSON avec ce schéma EXACT :

{{
  "bundle": {{
    "style": "classic, images ou gifts",
    "headline": "Titre court au-dessus des offres, en majuscules (ex. CHOISISSEZ VOTRE PACK)",
    "options": [
      {{"buy": 1, "free": 0, "discount_percent": 0, "title": "Offre de base", "subtitle": "Son avantage (2 à 6 mots)", "tag": "", "ribbon": ""}},
      {{"buy": 2, "free": 0, "discount_percent": 15, "title": "Offre la plus choisie", "subtitle": "Son avantage", "tag": "Étiquette courte ou vide", "ribbon": "LE PLUS POPULAIRE"}},
      {{"buy": 3, "free": 1, "discount_percent": 0, "title": "Meilleure affaire", "subtitle": "Son avantage", "tag": "Étiquette courte ou vide", "ribbon": "MEILLEURE VENTE"}}
    ]
  }},
  "timer": {{
    "heading": "La meilleure offre du pack, en majuscules, 3 à 6 mots (ex. 2 ACHETÉS = -15 %)",
    "subtext": "Une phrase courte qui donne envie d'en profiter",
    "button": "Texte du bouton (2 à 4 mots)"
  }},
  "announcement": "Bandeau tout en haut du site : l'offre ou un avantage en une ligne courte (moins de 50 caractères)",
  "how_it_works": {{
    "badge": "« Comment ça marche » dans la langue cible",
    "heading": "Titre accrocheur sur ce que le client vit avec le produit (moins de 45 caractères)",
    "steps": [
      {{"title": "1 à 4 mots", "text": "1 ou 2 phrases courtes"}},
      {{"title": "1 à 4 mots", "text": "1 ou 2 phrases courtes"}},
      {{"title": "1 à 4 mots", "text": "1 ou 2 phrases courtes"}},
      {{"title": "1 à 4 mots", "text": "1 ou 2 phrases courtes"}}
    ],
    "note": "{note_rule}"
  }}
}}

CONTRAINTES :
- Exactement 3 options : la 1re est l'offre simple (buy 1, free 0, discount_percent 0, pas de bandeau) ; les suivantes donnent de plus en plus d'avantages
- Une offre a soit des articles offerts, soit une réduction, jamais les deux ; discount_percent entre 0 et 40 ; 6 articles au plus par offre
- Le titre de chaque offre suit exactement ses nombres ; le minuteur reprend la meilleure offre avec les mêmes nombres
- L'offre dure plusieurs jours : ni le minuteur ni le bandeau ne disent « aujourd'hui », « ce soir », « avant la fin de la journée », une durée ou une heure ; écris plutôt « jusqu'à la fin de l'offre » ou « avant la fin du compte à rebours »
- Les réductions du pack sont celles que tu choisis ici, pas des chiffres inventés : écris-les avec le signe % (« -15 % »), jamais en lettres
- Titres d'offre : 30 caractères maximum ; sous-titres : 45 ; étiquettes et bandeaux : 20 ; titre du pack : 35
- how_it_works.steps : {steps_rule}
- Pas de HTML, pas d'emoji
- Les textes entre guillemets ci-dessus sont des consignes : remplace-les par de vrais textes
- {lang_note}

{final_check(context)}"""

    return system, user
