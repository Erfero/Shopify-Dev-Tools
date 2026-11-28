from datetime import date

from app.prompts.copy_style import build_product_context, explains_usage, final_check, style_guide, image_note, language_rules


def build_story_page_prompt(context: dict) -> tuple[str, str]:
    """Prompt page Notre Histoire — schéma identique à mock_generator.py / theme_modifier.py.

    Schema : {"page_heading", "page_subheading", "timeline_events": [{year, heading, text}]} x5
    """
    current_year = date.today().year
    # 5 events ending on the current year, so the timeline never looks stale
    # no matter when the theme is actually generated (2024, 2026, 2031, ...).
    timeline_years = [current_year - 4 + i for i in range(5)]

    quality_rule, lang_note = language_rules(context.get("language", "fr"))
    product_step = (
        "ce qu'il fait et comment il marche" if explains_usage(context)
        else "ce qu'il apporte, sa matière ou son style"
    )

    system = f"""Tu écris la page « Notre histoire » de boutiques en ligne. Le lecteur doit comprendre pourquoi ce produit existe et ce qu'il apporte.
Les textes des événements sont en texte simple (pas de HTML).
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

{quality_rule}

{style_guide(context)}"""

    user = f"""{build_product_context(context)}

{lang_note}
{image_note(context)}
Écris la page « Notre histoire » : 5 étapes qui racontent le produit, du problème jusqu'à aujourd'hui.
Le produit et les angles marketing sont au centre de chaque étape.
N'invente pas de fondateur, de personne, de prix gagné, de pays, d'usine ni de chiffre de vente.

Réponds en JSON avec ce schéma EXACT :

{{
  "page_heading": "L'histoire de {context['store_name']} (texte simple, dans la langue cible)",
  "page_subheading": "1 ou 2 phrases : pourquoi nous vendons ce produit, avec l'angle principal (texte simple)",
  "timeline_events": [
    {{"year": "{timeline_years[0]}", "heading": "Le problème de départ (titre court)", "text": "2 phrases courtes : ce qui embêtait les gens tous les jours."}},
    {{"year": "{timeline_years[1]}", "heading": "L'idée (titre court)", "text": "2 phrases courtes : ce que nous voulions changer, avec l'angle principal."}},
    {{"year": "{timeline_years[2]}", "heading": "Le produit (titre court)", "text": "2 phrases courtes : {product_step}."}},
    {{"year": "{timeline_years[3]}", "heading": "Ce que ça change (titre court)", "text": "2 phrases courtes : l'avantage dans la vie du client."}},
    {{"year": "{timeline_years[4]}", "heading": "Aujourd'hui (titre court)", "text": "2 phrases courtes : ce que le client peut attendre de nous, simplement."}}
  ]
}}

CONTRAINTES :
- Exactement 5 événements dans timeline_events
- Les textes entre guillemets ci-dessus sont des consignes : remplace-les par de vrais textes, ne les recopie pas
- Utilise EXACTEMENT les années {timeline_years[0]} à {timeline_years[4]} indiquées ci-dessus, dans cet ordre — ce sont les 5 années menant à l'année en cours ({current_year}). N'invente pas d'autres années et n'écris pas d'année dans les textes.
- Les textes (heading et text) sont du texte simple (AUCUN HTML)
- Chaque "text" : 2 phrases courtes maximum
- {lang_note}

{final_check(context)}"""

    return system, user
