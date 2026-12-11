"""Prompt of the offer texts: the pack above the buy button, the countdown, the announcement bar and
the "How it works" section. Schema identical to mock_generator._mock_offer and elite_modifier."""
from app.prompts.copy_style import build_product_context, explains_usage, final_check, image_note, language_rules, style_guide
from app.services.theme.offers import describe, headline, offer_title, plan_offers, seller_offer_text

BUNDLE_STYLES = ("classic", "images", "gifts")


def _option_line(offer: dict, first: bool) -> str:
    title = offer_title(offer, "fr") or ""
    subtitle = "Son avantage (2 à 6 mots)"
    tag = "" if first else "Étiquette courte ou vide"
    ribbon = "" if first else "Badge court ou vide (ex. LE PLUS POPULAIRE)"
    return (f'      {{"buy": {offer["buy"]}, "free": {offer["free"]}, "discount_percent": {offer["discount_percent"]}, '
            f'"title": "{title}", "subtitle": "{subtitle}", "tag": "{tag}", "ribbon": "{ribbon}"}}')


def build_offer_prompt(context: dict) -> tuple[str, str]:
    quality_rule, lang_note = language_rules(context.get("language", "fr"))
    if context.get("offer_plan"):
        offers, seller = context["offer_plan"], bool(context.get("seller_offer"))
    else:
        offers, seller = plan_offers(context)
    count = len(offers)
    seller_text = seller_offer_text(context)[0] if seller else ""
    offers_list = "\n".join(f"{i}. {describe(o)}" for i, o in enumerate(offers, 1))
    options_schema = ",\n".join(_option_line(o, i == 0) for i, o in enumerate(offers))
    best = (headline(offers[-1], "fr") or "").upper()
    origin = ("Ce sont les offres du vendeur : reprends-les telles quelles, avec ses prix et ses noms."
              if seller else "Ce sont les offres par défaut de la boutique.")

    if explains_usage(context):
        steps_rule = ("Les 4 étapes pour se servir du produit, dans l'ordre, une action par étape "
                      "(ex. pour un avion en papier motorisé : « Chargez », « Pliez et clipsez », « Volez », "
                      "« Crash ? On replie »).")
        note_rule = "Un conseil honnête et utile pour bien s'en servir (ex. : « Honnêtement : ça reste du papier. Volez dehors, par temps calme. »)"
    else:
        steps_rule = ("Produit de tous les jours : AUCUNE explication d'utilisation. Les 4 étapes du parcours du client : "
                      "choisir, recevoir, profiter du produit au quotidien, être satisfait ou remboursé.")
        note_rule = "Une phrase rassurante et honnête (livraison, retours ou garantie)"

    seller_note = f"OFFRE DU VENDEUR, telle qu'il l'a écrite : {seller_text}\n" if seller_text else ""

    system = f"""Tu écris les offres de boutiques en ligne qui vendent : packs, minuteur d'offre, bandeau d'annonce et section « Comment ça marche ». Tout le monde comprend tes textes du premier coup.
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

{quality_rule}

{style_guide(context)}

LE PACK (au-dessus du bouton d'ajout au panier) : {count} offres du même produit, comme les applications de packs (Kaching Bundles).
Les offres sont déjà choisies, avec leurs nombres et leurs titres : tu écris seulement les textes autour (sous-titres, étiquettes, badges, titre du pack). {origin}
Choisis le style qui va le mieux au produit :
- "classic" : objets du quotidien, mode, accessoires, gadgets (boutons ronds, titres simples) ;
- "images" : produits qu'on utilise et qu'on rachète (savon, crème, complément, recharge) : packs « cure », étiquette à côté du titre ;
- "gifts" : beauté, soins, routines : titres en majuscules, badges « OFFRE DÉCOUVERTE », « LA PLUS POPULAIRE ».
Exemples de textes qui marchent (à adapter au produit, jamais à recopier) :
- classic : sous-titres « Livraison gratuite », bandeaux « LE PLUS POPULAIRE », « MEILLEURE VENTE » ;
- images : étiquettes « CURE 60 JOURS », « CURE 100 JOURS », sous-titres « Premiers résultats visibles dès 7 jours », bandeaux « Best-Seller », « Le plus rentable » ;
- gifts : titres « L'ESSENTIEL », « LA ROUTINE », « LA CURE COMPLÈTE », sous-titres « Idéal pour découvrir », « Pour de vrais résultats sur la durée ».
Les sous-titres donnent l'avantage de l'offre pour le client. Pas de faux stock (« plus que 7 »), pas de chiffre inventé."""

    user = f"""{build_product_context(context)}

{lang_note}
{image_note(context)}
LES {count} OFFRES DU PACK (ne change ni leur nombre, ni leurs nombres, ni leurs titres) :
{offers_list}
{seller_note}
Écris les textes des offres. Réponds en JSON avec ce schéma EXACT :

{{
  "bundle": {{
    "style": "classic, images ou gifts",
    "headline": "Titre court au-dessus des offres, en majuscules (ex. CHOISISSEZ VOTRE PACK)",
    "options": [
{options_schema}
    ]
  }},
  "timer": {{
    "heading": "{best}",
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
- Exactement {count} options, celles de la liste, dans cet ordre, avec leurs nombres et leurs titres ; la 1re n'a pas de badge
- Les sous-titres, étiquettes et badges parlent de l'offre telle qu'elle est (jamais d'autre prix, d'autre réduction ni d'autre quantité)
- Le minuteur reprend la meilleure offre : « {best} »
- L'offre dure plusieurs jours : ni le minuteur ni le bandeau ne disent « aujourd'hui », « ce soir », « avant la fin de la journée », une durée ou une heure ; écris plutôt « jusqu'à la fin de l'offre » ou « avant la fin du compte à rebours »
- Les réductions sont celles des offres, pas des chiffres inventés : écris-les avec le signe % (« -15 % »), jamais en lettres
- Sous-titres : 45 caractères maximum ; étiquettes et badges : 20 ; titre du pack : 35
- how_it_works.steps : {steps_rule}
- Pas de HTML, pas d'emoji
- Les textes entre guillemets ci-dessus sont des consignes : remplace-les par de vrais textes
- {lang_note}

{final_check(context)}"""

    return system, user
