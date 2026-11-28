from app.prompts.copy_style import build_product_context, final_check, style_guide, image_note


_STATIC_UI: dict[str, dict] = {
    "fr": {
        "cart": {
            "button_text": "Achetez maintenant",
            "upsell_title": "Vous pourriez aussi aimer",
            "upsell_button_text": "Ajoutez",
            "protection_text": "Protection colis incluse",
            "savings_text": "Vous économisez",
            "subtotal_text": "Sous-total",
            "total_text": "Total",
            "cart_footer_text": "Livraison et taxes calculées à la caisse",
        },
        "delivery": {
            "today_info": "Commande passée aujourd'hui",
            "ready_info": "Colis préparé sous 24h",
        },
        "settings": {
            "product_card_button_text": "Voir le produit",
            "timer_timeout_text": "Offre expirée",
        },
    },
    "en": {
        "cart": {
            "button_text": "Buy Now",
            "upsell_title": "You might also like",
            "upsell_button_text": "Add",
            "protection_text": "Package protection included",
            "savings_text": "You save",
            "subtotal_text": "Subtotal",
            "total_text": "Total",
            "cart_footer_text": "Shipping and taxes calculated at checkout",
        },
        "delivery": {
            "today_info": "Order placed today",
            "ready_info": "Package prepared within 24h",
        },
        "settings": {
            "product_card_button_text": "View product",
            "timer_timeout_text": "Offer expired",
        },
    },
    "de": {
        "cart": {
            "button_text": "Jetzt kaufen",
            "upsell_title": "Das könnte Ihnen auch gefallen",
            "upsell_button_text": "Hinzufügen",
            "protection_text": "Paketschutz inklusive",
            "savings_text": "Sie sparen",
            "subtotal_text": "Zwischensumme",
            "total_text": "Gesamt",
            "cart_footer_text": "Versandkosten und Steuern werden an der Kasse berechnet",
        },
        "delivery": {
            "today_info": "Bestellung heute aufgegeben",
            "ready_info": "Paket innerhalb von 24 Std. vorbereitet",
        },
        "settings": {
            "product_card_button_text": "Produkt ansehen",
            "timer_timeout_text": "Angebot abgelaufen",
        },
    },
    "es": {
        "cart": {
            "button_text": "Compre ahora",
            "upsell_title": "También le puede gustar",
            "upsell_button_text": "Agregue",
            "protection_text": "Protección del paquete incluida",
            "savings_text": "Ahorras",
            "subtotal_text": "Subtotal",
            "total_text": "Total",
            "cart_footer_text": "Envío e impuestos calculados en el pago",
        },
        "delivery": {
            "today_info": "Pedido realizado hoy",
            "ready_info": "Paquete preparado en 24h",
        },
        "settings": {
            "product_card_button_text": "Ver producto",
            "timer_timeout_text": "Oferta expirada",
        },
    },
    "it": {
        "cart": {
            "button_text": "Acquisti ora",
            "upsell_title": "Potrebbe piacerle anche",
            "upsell_button_text": "Aggiunga",
            "protection_text": "Protezione pacco inclusa",
            "savings_text": "Risparmi",
            "subtotal_text": "Subtotale",
            "total_text": "Totale",
            "cart_footer_text": "Spedizione e tasse calcolate al checkout",
        },
        "delivery": {
            "today_info": "Ordine effettuato oggi",
            "ready_info": "Pacco preparato entro 24h",
        },
        "settings": {
            "product_card_button_text": "Vedi prodotto",
            "timer_timeout_text": "Offerta scaduta",
        },
    },
    "pt": {
        "cart": {
            "button_text": "Compre agora",
            "upsell_title": "Você também pode gostar",
            "upsell_button_text": "Adicione",
            "protection_text": "Proteção do pacote incluída",
            "savings_text": "Você economiza",
            "subtotal_text": "Subtotal",
            "total_text": "Total",
            "cart_footer_text": "Frete e impostos calculados no checkout",
        },
        "delivery": {
            "today_info": "Pedido feito hoje",
            "ready_info": "Pacote preparado em 24h",
        },
        "settings": {
            "product_card_button_text": "Ver produto",
            "timer_timeout_text": "Oferta expirada",
        },
    },
    "nl": {
        "cart": {
            "button_text": "Koop nu",
            "upsell_title": "Misschien vind je dit ook leuk",
            "upsell_button_text": "Toevoegen",
            "protection_text": "Pakketbescherming inbegrepen",
            "savings_text": "Je bespaart",
            "subtotal_text": "Subtotaal",
            "total_text": "Totaal",
            "cart_footer_text": "Verzending en belastingen berekend bij afrekenen",
        },
        "delivery": {
            "today_info": "Bestelling vandaag geplaatst",
            "ready_info": "Pakket binnen 24u klaargemaakt",
        },
        "settings": {
            "product_card_button_text": "Product bekijken",
            "timer_timeout_text": "Aanbieding verlopen",
        },
    },
    "da": {
        "cart": {
            "button_text": "Køb nu",
            "upsell_title": "Du vil måske også kunne lide",
            "upsell_button_text": "Tilføj",
            "protection_text": "Pakkebeskyttelse inkluderet",
            "savings_text": "Du sparer",
            "subtotal_text": "Subtotal",
            "total_text": "I alt",
            "cart_footer_text": "Fragt og moms beregnes ved kassen",
        },
        "delivery": {
            "today_info": "Ordre afgivet i dag",
            "ready_info": "Pakke forberedt inden for 24t",
        },
        "settings": {
            "product_card_button_text": "Se produkt",
            "timer_timeout_text": "Tilbud udløbet",
        },
    },
    "sv": {
        "cart": {
            "button_text": "Köp nu",
            "upsell_title": "Du kanske också gillar",
            "upsell_button_text": "Lägg till",
            "protection_text": "Paketskydd ingår",
            "savings_text": "Du sparar",
            "subtotal_text": "Delsumma",
            "total_text": "Totalt",
            "cart_footer_text": "Frakt och moms beräknas i kassan",
        },
        "delivery": {
            "today_info": "Beställning lagd idag",
            "ready_info": "Paket förberett inom 24h",
        },
        "settings": {
            "product_card_button_text": "Se produkt",
            "timer_timeout_text": "Erbjudandet har gått ut",
        },
    },
    "no": {
        "cart": {
            "button_text": "Kjøp nå",
            "upsell_title": "Du vil kanskje også like",
            "upsell_button_text": "Legg til",
            "protection_text": "Pakkebeskyttelse inkludert",
            "savings_text": "Du sparer",
            "subtotal_text": "Delsum",
            "total_text": "Totalt",
            "cart_footer_text": "Frakt og avgifter beregnes i kassen",
        },
        "delivery": {
            "today_info": "Ordre lagt i dag",
            "ready_info": "Pakke klargjort innen 24t",
        },
        "settings": {
            "product_card_button_text": "Se produkt",
            "timer_timeout_text": "Tilbudet er utløpt",
        },
    },
    "pl": {
        "cart": {
            "button_text": "Kup teraz",
            "upsell_title": "Może ci się też spodobać",
            "upsell_button_text": "Dodaj",
            "protection_text": "Ochrona paczki w zestawie",
            "savings_text": "Oszczędzasz",
            "subtotal_text": "Suma częściowa",
            "total_text": "Suma",
            "cart_footer_text": "Dostawa i podatki obliczane przy kasie",
        },
        "delivery": {
            "today_info": "Zamówienie złożone dziś",
            "ready_info": "Paczka przygotowana w ciągu 24h",
        },
        "settings": {
            "product_card_button_text": "Zobacz produkt",
            "timer_timeout_text": "Oferta wygasła",
        },
    },
    "fi": {
        "cart": {
            "button_text": "Osta nyt",
            "upsell_title": "Saatat myös pitää tästä",
            "upsell_button_text": "Lisää",
            "protection_text": "Pakettivakuutus sisältyy",
            "savings_text": "Säästät",
            "subtotal_text": "Välisumma",
            "total_text": "Yhteensä",
            "cart_footer_text": "Toimitus ja verot lasketaan kassalla",
        },
        "delivery": {
            "today_info": "Tilaus tehty tänään",
            "ready_info": "Paketti valmisteltu 24 tunnissa",
        },
        "settings": {
            "product_card_button_text": "Katso tuote",
            "timer_timeout_text": "Tarjous vanhentunut",
        },
    },
    "ru": {
        "cart": {
            "button_text": "Купите сейчас",
            "upsell_title": "Вам также может понравиться",
            "upsell_button_text": "Добавьте",
            "protection_text": "Защита посылки включена",
            "savings_text": "Вы экономите",
            "subtotal_text": "Промежуточный итог",
            "total_text": "Итого",
            "cart_footer_text": "Доставка и налоги рассчитываются при оформлении",
        },
        "delivery": {
            "today_info": "Заказ сделан сегодня",
            "ready_info": "Посылка подготовлена за 24 часа",
        },
        "settings": {
            "product_card_button_text": "Посмотреть товар",
            "timer_timeout_text": "Предложение истекло",
        },
    },
}


def get_static_ui_translations(lang: str, delivery_delay: str = "") -> dict:
    """Return static cart/delivery/settings translations for the given language.

    Falls back to English for unsupported languages.
    """
    lang2 = lang.lower()[:2]
    base = _STATIC_UI.get(lang2, _STATIC_UI["en"])
    import copy
    result = copy.deepcopy(base)
    # Inject the delivery delay into delivered_info
    if delivery_delay:
        delivered_label = {
            "fr": f"Livré en {delivery_delay}",
            "en": f"Delivered in {delivery_delay}",
            "de": f"Geliefert in {delivery_delay}",
            "es": f"Entregado en {delivery_delay}",
            "it": f"Consegnato in {delivery_delay}",
            "pt": f"Entregue em {delivery_delay}",
            "nl": f"Geleverd in {delivery_delay}",
            "da": f"Leveret om {delivery_delay}",
            "sv": f"Levereras om {delivery_delay}",
            "no": f"Levert om {delivery_delay}",
            "pl": f"Dostarczone w {delivery_delay}",
            "fi": f"Toimitettu {delivery_delay} kuluessa",
            "ru": f"Доставлено за {delivery_delay}",
        }
        result["delivery"]["delivered_info"] = delivered_label.get(lang2, f"Delivered in {delivery_delay}")
    else:
        result["delivery"]["delivered_info"] = {
            "fr": "Livré en 3-5 jours ouvrés",
            "en": "Delivered in 3-5 business days",
            "de": "Lieferung in 3-5 Werktagen",
            "es": "Entregado en 3-5 días hábiles",
            "it": "Consegnato in 3-5 giorni lavorativi",
            "pt": "Entregue em 3-5 dias úteis",
            "nl": "Geleverd in 3-5 werkdagen",
            "da": "Leveret om 3-5 hverdage",
            "sv": "Levereras om 3-5 arbetsdagar",
            "no": "Levert om 3-5 virkedager",
            "pl": "Dostarczone w 3-5 dni roboczych",
            "fi": "Toimitettu 3-5 arkipäivässä",
            "ru": "Доставлено за 3-5 рабочих дней",
        }.get(lang2, "Delivered in 3-5 business days")
    return result


# Languages with full hardcoded static-label coverage in theme_modifier.py.
# For all other languages the AI generates the ui{} labels directly.
_HARDCODED_LANGS = {"fr", "en", "de", "da", "sv", "no", "fi", "es", "pt", "it", "nl", "pl", "ru"}


# Scrolling banner at the top of the store
_RECOMMENDATION_BANNER = {
    "fr": "PLUS DE 9860 PERSONNES NOUS RECOMMANDENT",
    "en": "MORE THAN 9860 PEOPLE RECOMMEND US",
    "de": "MEHR ALS 9860 PERSONEN EMPFEHLEN UNS",
    "da": "MERE END 9860 MENNESKER ANBEFALER OS",
    "sv": "MER ÄN 9860 MÄNNISKOR REKOMMENDERAR OSS",
    "no": "MER ENN 9860 PERSONER ANBEFALER OSS",
    "fi": "YLI 9860 IHMISTÄ SUOSITTELEE MEITÄ",
    "es": "MÁS DE 9860 PERSONAS NOS RECOMIENDAN",
    "pt": "MAIS DE 9860 PESSOAS NOS RECOMENDAM",
    "it": "PIÙ DI 9860 PERSONE CI RACCOMANDANO",
    "nl": "MEER DAN 9860 MENSEN BEVELEN ONS AAN",
    "pl": "PONAD 9860 OSÓB NAS POLECA",
    "ru": "БОЛЕЕ 9860 ЧЕЛОВЕК РЕКОМЕНДУЮТ НАС",
}


def recommendation_banner(lang: str, ui: dict | None = None) -> str:
    """Text of the scrolling banner: fixed for the main languages, translated by the AI for the others."""
    return (
        _RECOMMENDATION_BANNER.get(lang[:2].lower())
        or (ui or {}).get("header_marquee")
        or _RECOMMENDATION_BANNER["en"]
    )


# Sentence under the product name
_PRODUCT_TAGLINE = {
    "fr": "Qualité Supérieure. Livraison Gratuite",
    "en": "Superior Quality. Free Shipping",
    "de": "Überlegene Qualität. Kostenloser Versand",
    "da": "Overlegen kvalitet. Gratis forsendelse",
    "sv": "Överlägsen kvalitet. Gratis frakt",
    "no": "Overlegen kvalitet. Gratis frakt",
    "fi": "Ylivoimainen laatu. Ilmainen toimitus",
    "es": "Calidad Superior. Envío Gratuito",
    "pt": "Qualidade Superior. Frete Grátis",
    "it": "Qualità Superiore. Spedizione Gratuita",
    "nl": "Superieure Kwaliteit. Gratis Verzending",
    "pl": "Wyższa Jakość. Darmowa Dostawa",
    "ru": "Превосходное Качество. Бесплатная Доставка",
}


def product_tagline(lang: str, ui: dict | None = None) -> str:
    """Sentence under the product name, "" when the AI has not translated it yet (other languages)."""
    return _PRODUCT_TAGLINE.get(lang[:2].lower()) or (ui or {}).get("product_tagline") or ""


def build_global_texts_prompt(context: dict) -> tuple[str, str]:
    """Prompt textes globaux — schéma identique à mock_generator.py / theme_modifier.py.

    Schema :
      header:   {announcement_timer, announcement_marquee}
      footer:   {trust_badges[4], brand_text, newsletter_heading, newsletter_text,
                 link_list_headings[]}
      ui:       {} for 13 fully-localised langs; full dict for all others (AI translates)
      cart:     {}  (géré par traductions fixes côté serveur)
      delivery: {}  (géré par traductions fixes côté serveur)
      settings: {}  (géré par traductions fixes côté serveur)

    POLITIQUE LANGUE :
      FR → header vide, trust_badges=[], newsletter vide (le theme Story gere nativement)
      13 langues hardcodées → ui vide (theme_modifier applique ses propres dicts)
      Toutes autres langues → header + footer + ui traduits dans la langue cible
    """

    system = f"""Tu écris les textes communs d'une boutique Shopify (bandeau du haut, pied de page).
Les trust_badges.description sont du HTML inline (<strong> uniquement, pas de <p>).
Les autres champs sont du texte simple sauf brand_text (HTML <p><strong>).
Tu réponds UNIQUEMENT en JSON valide, sans texte autour.

RÈGLE QUALITÉ LINGUISTIQUE ABSOLUE : Tous les textes générés doivent être rédigés avec une orthographe et une grammaire parfaites dans la langue demandée. Zéro faute d'orthographe, de grammaire ou d'accent. Cette règle est prioritaire sur toutes les autres.

{style_guide(context)}

Dans brand_text et trust_badges.description (champs HTML), mets en <strong>...</strong> les mots les plus importants."""

    products = ", ".join(context["product_names"])
    store = context["store_name"]

    lang = context.get("language", "fr")
    is_fr = lang.lower().startswith("fr")

    # Build language note for ALL languages
    _lang_notes = {
        "fr": "Génère TOUS les textes en FRANÇAIS parfait. Tous les accents sont obligatoires : é, è, ê, ë, à, â, ç, ù, û, î, ô, œ. Conjugaison et grammaire irréprochables.",
        "en": "Generate ALL texts in ENGLISH. Use perfect English grammar, spelling and punctuation.",
        "de": "Generate ALL texts in GERMAN. Use perfect German grammar, spelling, capitalization and all umlauts (ä, ö, ü, ß).",
        "da": "Generate ALL texts in DANISH. Use perfect Danish grammar and spelling. Do NOT write any French, German or English text.",
        "sv": "Generate ALL texts in SWEDISH. Use perfect Swedish grammar and spelling. Do NOT write any French, German or English text.",
        "no": "Generate ALL texts in NORWEGIAN. Use perfect Norwegian grammar and spelling. Do NOT write any French, German or English text.",
        "fi": "Generate ALL texts in FINNISH. Use perfect Finnish grammar and spelling. Do NOT write any French, German or English text.",
        "es": "Generate ALL texts in SPANISH. Use perfect Spanish grammar and spelling with all required accents. Do NOT write any French text.",
        "pt": "Generate ALL texts in PORTUGUESE. Use perfect Portuguese grammar, spelling and all required accents. Do NOT write any French text.",
        "it": "Generate ALL texts in ITALIAN. Use perfect Italian grammar and spelling. Do NOT write any French text.",
        "nl": "Generate ALL texts in DUTCH. Use perfect Dutch grammar and spelling. Do NOT write any French text.",
        "pl": "Generate ALL texts in POLISH. Use perfect Polish grammar, spelling and all special characters (ą, ę, ó, ś, ź, ż, ć, ń, ł). Do NOT write any French text.",
        "ru": "Generate ALL texts in RUSSIAN. Use perfect Russian grammar, spelling and Cyrillic characters. Do NOT write any French, English or other Latin text.",
    }
    lang2 = lang[:2].lower()
    lang_note = _lang_notes.get(lang2) or f"CRITICAL: Generate ALL texts in the language '{lang}' (ISO code: {lang2}). Use perfect grammar, spelling and all required accents/special characters. Do NOT write any French, English or German text — ONLY the target language."

    is_hardcoded = lang2 in _HARDCODED_LANGS

    # announcement_marquee is filled by the server (recommendation_banner)
    # Pour le français, timer, badges et newsletter restent vides (le thème Story les gère nativement)
    if is_fr:
        header_instruction = '"header": {"announcement_timer": "", "announcement_marquee": ""},'
        footer_badges_instruction = '"trust_badges": [],'
        newsletter_instruction = '"newsletter_heading": "", "newsletter_text": "",'
        link_list_instruction = '"link_list_headings": []'
        lang_constraint = "- Pour le français : laisse VIDES announcement_timer, announcement_marquee, trust_badges, newsletter_heading, newsletter_text, link_list_headings. Génère uniquement brand_text."
    else:
        delay = context.get("delivery_delay") or "3-5 business days"
        return_days = context.get("return_policy_days") or "30"
        header_instruction = '"header": {"announcement_timer": "[ALL-CAPS short promotional offer — translate to target language]", "announcement_marquee": ""},'
        footer_badges_instruction = f'''"trust_badges": [
      {{"heading": "[Fast Delivery — translate]", "description": "[Tracked shipping in <strong>{delay}</strong> — translate]"}},
      {{"heading": "[Secure Payment — translate]", "description": "[Your payment is <strong>protected</strong> — translate]"}},
      {{"heading": "[Easy Returns — translate]", "description": "[You can send it back within <strong>{return_days} days</strong> — translate]"}},
      {{"heading": "[Customer Support — translate]", "description": "[Our team <strong>answers you</strong> — translate]"}}
    ],'''
        newsletter_instruction = f'''"newsletter_heading": "[ALL-CAPS newsletter headline with store name {store.upper()} — translate to target language]",
    "newsletter_text": "[Newsletter incentive text with <strong>-10%</strong> discount offer — translate to target language]",'''
        link_list_instruction = '"link_list_headings": ["[IMPORTANT INFORMATION — translate to target language]", "[LEGAL INFORMATION — translate to target language]"]'
        lang_constraint = f"- OBLIGATION ABSOLUE : TOUS les textes doivent être dans la langue cible ({lang}). Remplace CHAQUE placeholder [...] par ton texte généré dans la langue cible. Aucun mot dans une autre langue."

    # For languages without hardcoded static labels, ask the AI to translate them.
    # For the 13 fully-localised languages, keep ui empty (theme_modifier uses its own dicts).
    if is_hardcoded:
        ui_instruction = '"ui": {},'
        ui_constraint = '- Laisse "ui" vide : les libellés statiques sont gérés côté serveur pour cette langue.'
    else:
        ui_instruction = f""""ui": {{
    "buy_button": "BUY NOW",
    "cart_button": "BUY NOW",
    "product_card_button": "Add to cart",
    "product_tagline": "Superior Quality. Free Shipping",
    "delivery_promo": "🚚 Free Shipping Today Only",
    "marquee_heading": "They talk about us:",
    "ugc_heading": "They used our product and are satisfied",
    "accordion_description": "Description",
    "accordion_how_it_works": "How does it work?",
    "delivery_heading": "Delivery information",
    "delivery_today": "Order",
    "delivery_ready": "Order Ready",
    "delivery_delivered": "Delivery",
    "cart_subtotal": "Subtotal",
    "cart_total": "Total",
    "cart_savings": "You save",
    "cart_protection": "Protect your order against damage, loss or theft.",
    "cart_upsell_title": "You will love this item",
    "cart_upsell_button": "Add",
    "cart_footer": "⭐4.8/5 Trustpilot | 🔐 Secure Payment",
    "timer_text": "Enjoy an extra 10% discount for $time",
    "timer_timeout": "Offer expired",
    "header_timer": "OUR OFFER: BUY 1, GET THE 2ND AT -50% FOR",
    "header_marquee": "MORE THAN 9860 PEOPLE RECOMMEND US",
    "reviews_heading": "Customer Reviews",
    "reviews_two_heading": "They speak better about us than we do",
    "tracking_heading": "Track my order",
    "tracking_description": "Enter your order number to find out its current location.",
    "tracking_button": "Track",
    "tracking_label": "Order tracking number",
    "contact_order_number": "Order Number",
    "contact_send": "Send",
    "delivery_body": "Our delivery times are $delay. Tracked shipping included. Satisfied or refunded within $return days."
  }},"""
        ui_constraint = f"""- TRANSLATE ALL "ui" values into perfect {lang}. Each value shown above is the English reference — replace it with the correct {lang} translation. Rules:
  * buy_button and cart_button must be ALL-CAPS
  * header_timer and header_marquee must be ALL-CAPS
  * Keep "$time", "$delay" and "$return" exactly as-is (they are placeholders, do NOT translate them)
  * Keep "🚚" and "⭐" emojis exactly as-is
  * Keep "4.8/5" and "9860" as numbers, do not change them
  * "🔐 Secure Payment" part of cart_footer: translate "Secure Payment" only"""

    user = f"""{build_product_context(context)}

{lang_note}
{image_note(context)}
Génère les textes globaux du thème Shopify. Réponds en JSON avec ce schéma EXACT :

{{
  {header_instruction}
  "footer": {{
    {footer_badges_instruction}
    "brand_text": "<p><strong>{store}</strong> [2 phrases simples : ce que la boutique vend et ce que le produit apporte au client, avec l'angle principal — dans la langue cible]</p>",
    {newsletter_instruction}
    {link_list_instruction}
  }},
  {ui_instruction}
  "cart": {{}},
  "delivery": {{}},
  "settings": {{}}
}}

CONTRAINTES :
{lang_constraint}
{ui_constraint}
- brand_text est du HTML avec <p> et <strong> sur le nom de la boutique et l'avantage principal
- trust_badges.description utilisent uniquement <strong> (pas de <p>) — chaque badge doit avoir un <strong>
- Les champs cart, delivery, settings doivent rester VIDES (objets vides {{}}) — ils sont gérés par des traductions fixes côté serveur
- Adapte le vocabulaire au produit : {products}

{final_check(context)}"""

    return system, user
