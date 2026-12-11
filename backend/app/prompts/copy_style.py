"""Règles d'écriture partagées par tous les textes marketing du thème.

Un seul endroit décrit COMMENT on écrit (mots simples, angles marketing, produit au
centre). Chaque prompt de page ne décrit plus que QUOI écrire (son schéma JSON).
"""
from app.languages import language_name

_STYLE_GUIDE = """RÈGLE N°1 — UN ENFANT DE 7 ANS DOIT TOUT COMPRENDRE
- Lis chaque phrase comme si tu parlais à un enfant de 7 ans. S'il doit demander « ça veut dire quoi ? », réécris-la.
- Phrases courtes : 12 mots maximum. Une seule idée par phrase.
- Uniquement des mots de tous les jours. Si un mot technique est obligatoire, explique-le tout de suite avec des mots simples.
- Dis les choses directement : qui fait quoi, quand, et ce que ça change.
- Simple ne veut pas dire bébé : le ton reste adulte, propre, poli (vouvoiement) et professionnel. Pas d'argot, pas d'emoji.

RÈGLE N°2 — LES ANGLES MARKETING GUIDENT LES TEXTES
- Les angles du vendeur passent en premier, puis ceux de la recherche marché.
- La plus grande partie des titres et des textes porte clairement un angle. Le reste explique le produit.
- Un angle n'est pas un mot à répéter : c'est la raison pour laquelle le client achète. Montre-la avec une scène de sa vie.
- Chaque section utilise une idée différente. Ne répète pas deux fois la même phrase ou le même argument.

RÈGLE N°3 — LE PRODUIT EST AU CENTRE
En lisant la page, le client doit trouver facilement :
1. ce que le produit fait ;
2. le problème qu'il règle ;
3. ce que ça change pour lui (avantages et bénéfices) ;
{usage_points}
Pour chaque caractéristique, dis toujours à quoi elle sert : « caractéristique, donc avantage ».

RÈGLE N°4 — DONNER ENVIE SANS MENTIR
- Donne envie avec du concret : {concrete}.
- N'invente JAMAIS un chiffre, un pourcentage, une durée, un prix, une étude, un médecin, un label, une certification, une récompense ou un nombre de clients. Un chiffre n'est permis que s'il est écrit dans les informations du vendeur ou visible sur les photos.
- Ne promets jamais de guérir ou de soigner une maladie.
- Si une information manque, ne l'invente pas : parle de l'usage et de ce que le client ressent.

RÈGLE N°5 — PAS DE PHRASES TOUTES FAITES
- Pas de gabarit répété. Les titres ne commencent pas tous par un verbe à l'impératif et n'ont pas tous la même forme.
- Pas de majuscule à chaque mot dans les titres (sauf les titres de spécifications en 2 mots, et les règles propres à la langue, comme l'allemand).
- Mots et formules interdits, et leurs équivalents dans toutes les langues : révélez, sublimez, libérez, transformez votre quotidien, rayonnez, boostez, optimisez, rituel, expérience unique, solution innovante, révolutionnaire, technologie avancée, formule avancée, haute performance, synergie, allié, incontournable, inégalé, d'exception, premium, ultime, optimal, qualité supérieure, conçu pour, grâce à sa formule unique, n'attendez plus.

EXEMPLES POUR MONTRER LE TON (ne jamais les recopier, ce ne sont pas tes produits) :
{examples}"""

_WITH_USAGE = {
    "usage_points": """4. comment il marche, étape par étape ;
5. ses caractéristiques (matière, taille, contenu, utilisation) ;
6. pourquoi le choisir plutôt qu'un autre.""",
    "concrete": "une scène vécue, un geste facile, un petit problème qui disparaît",
    "examples": """- Mauvais : « Optez pour une technologie d'éclairage adaptative. » → Bon : « La lampe s'allume toute seule quand vous passez. »
- Mauvais : « Un confort inégalé au service de votre posture. » → Bon : « Le coussin tient votre dos. Vous restez bien assis, même longtemps. »
- Mauvais : « Sublimez vos préparations culinaires. » → Bon : « Vous appuyez, et les légumes sont coupés. »
- Mauvais : « Un design ergonomique et nomade. » → Bon : « Elle est petite. Elle rentre dans votre sac. »""",
}

_WITHOUT_USAGE = {
    "usage_points": """4. ses caractéristiques (matière, taille, style, couleur, contenu) ;
5. pourquoi le choisir plutôt qu'un autre.

PRODUIT DE TOUS LES JOURS — RÈGLE ABSOLUE : tout le monde sait s'en servir.
- N'explique JAMAIS comment il marche, comment l'utiliser, le porter, l'ouvrir, le mettre ou le ranger. Aucune étape, aucun mode d'emploi, aucune question « comment ça marche ? » ou « comment l'utiliser ? ».
- Toute la place va aux AVANTAGES et aux BÉNÉFICES : ce qu'il apporte, le style, le confort, la solidité, la place, la matière, les moments où il fait plaisir, ce que le client ressent.""",
    "concrete": "une scène vécue, un détail qui plaît, un petit souci qui disparaît",
    "examples": """- Mauvais : « Une maille d'exception pour sublimer votre hiver. » → Bon : « L'écharpe tient chaud et ne gratte pas. »
- Mauvais : « Un classique intemporel au design épuré. » → Bon : « La montre va avec toutes vos tenues. »
- Mauvais : « Un confort optimal pour vos journées actives. » → Bon : « Vous marchez toute la journée et vos pieds sont bien. »
- Mauvais : « Offrez une nouvelle dimension à votre intérieur. » → Bon : « Le tapis rend le salon plus chaleureux. »""",
}


def explains_usage(context: dict) -> bool:
    """False for everyday products (bag, clothes, jewellery...): their use is never explained."""
    return context.get("needs_how_to") is not False


def style_guide(context: dict) -> str:
    return _STYLE_GUIDE.format(**(_WITH_USAGE if explains_usage(context) else _WITHOUT_USAGE))


# Title of the specifications section, on the homepage and on the product page
_SPECS_TITLE_FORMAT = {
    "fr": "Le [nom court du produit] qu'il vous faut",
    "en": "The [short product name] you need",
    "de": "Das [Kurzproduktname], das Sie brauchen",
    "es": "El [nombre corto] que necesita",
    "it": "Il [nome breve] di cui ha bisogno",
    "pt": "O [nome curto] que você precisa",
    "nl": "De [korte productnaam] die u nodig hebt",
    "da": "Den [korte produktnavn] du har brug for",
    "sv": "Den [korta produktnamn] du behöver",
    "no": "Den [korte produktnavn] du trenger",
    "fi": "Se [lyhyt tuotenimi], jonka tarvitset",
    "pl": "Ten [krótka nazwa produktu], którego potrzebujesz",
    "ru": "Тот [краткое название продукта], который вам нужен",
}


def specs_title_format(context: dict) -> str:
    lang2 = context.get("language", "fr")[:2].lower()
    example = _SPECS_TITLE_FORMAT.get(lang2)
    if not example:
        example = f"{_SPECS_TITLE_FORMAT['en']} — traduit dans la langue cible"
    return (
        f"Titre court et simple qui nomme le produit, dans l'esprit de : {example} "
        "(inspire-toi, la formule peut changer ; accord correct avec le produit)"
    )


SPEC_TITLES_RULE = """TITRES DES SPÉCIFICATIONS (items[].title) — RÈGLE STRICTE :
- EXACTEMENT 2 MOTS dans la langue cible, qui veulent dire quelque chose ensemble. Jamais 1 mot, jamais 3.
- Les 2 mots présentent un AVANTAGE PRÉCIS de CE produit : le client comprend ce qu'il y gagne rien qu'en lisant le titre.
- Majuscule au début des 2 mots, orthographe et accords parfaits.
- Sois précis : dis exactement QUEL avantage. Pas de titre qui irait à n'importe quel produit (Confort Supérieur, Entretien Facile, Bonne Qualité, Design Élégant, Résultat Visible).
- Les 4 titres parlent de 4 avantages différents, et chaque titre correspond exactement à la description écrite en dessous.
- Exemples de forme, à ne jamais recopier : pour un parapluie « Séchage Rapide », « Toile Solide » ; pour une poêle « Cuisson Douce », « Manche Froid »."""


_FINAL_CHECK = """AVANT DE RÉPONDRE, RELIS CHAQUE TEXTE ET VÉRIFIE :
- un enfant de 7 ans comprend sans explication ;
- aucune phrase ne dépasse 12 mots ;
- le texte parle de CE produit et porte {subject} ;
- aucun chiffre ni label inventé, aucun mot interdit, aucune phrase répétée ailleurs.
Si un texte échoue, réécris-le. Puis réponds uniquement avec le JSON valide."""


def final_check(context: dict) -> str:
    if explains_usage(context):
        return _FINAL_CHECK.format(subject="un angle marketing, un avantage, son fonctionnement ou une caractéristique")
    return _FINAL_CHECK.format(
        subject="un angle marketing, un avantage ou une caractéristique ;\n"
                "- AUCUN texte n'explique comment marche le produit ni comment s'en servir"
    )


_LANGUAGE_RULES: dict[str, tuple[str, str]] = {
    "fr": (
        "RÈGLE QUALITÉ LINGUISTIQUE ABSOLUE : tous les textes sont en français parfait : tous les accents obligatoires (é, è, ê, ë, à, â, ç, ù, û, î, ô, œ), conjugaison correcte, accords parfaits, orthographe sans faute. Zéro mot écrit sans son accent. Cette règle est prioritaire.",
        "Génère TOUS les textes en FRANÇAIS parfait. Tous les accents sont obligatoires : é, è, ê, ë, à, â, ç, ù, û, î, ô, œ. Conjugaison et grammaire irréprochables.",
    ),
    "en": (
        "ABSOLUTE LANGUAGE QUALITY RULE: All generated texts must be written in perfect English — correct grammar, spelling, punctuation. Zero errors. HIGHEST PRIORITY.",
        "Generate ALL texts in ENGLISH. Use perfect English grammar, spelling and punctuation.",
    ),
    "de": (
        "ABSOLUTE LANGUAGE QUALITY RULE: All generated texts must be written in perfect German — correct grammar, all umlauts (ä, ö, ü, ß), capitalization of nouns. Zero errors. HIGHEST PRIORITY.",
        "Generate ALL texts in GERMAN. Use perfect German grammar, spelling, capitalization of nouns and all umlauts (ä, ö, ü, ß).",
    ),
}


def language_rules(lang: str) -> tuple[str, str]:
    """Return (quality_rule, lang_note) for the target language."""
    lang2 = lang.lower()[:2]
    name = language_name(lang)
    if lang2 in _LANGUAGE_RULES:
        quality_rule, lang_note = _LANGUAGE_RULES[lang2]
        if lang2 != "fr":
            lang_note += f" The instructions are in French, but EVERY word you write must be in {name}: titles, texts and buttons. Not a single French word."
        return quality_rule, lang_note
    return (
        f"ABSOLUTE LANGUAGE QUALITY RULE: ALL texts must be in {name} (ISO code: '{lang}'). Perfect grammar and spelling with all required special characters. Zero words in French, English or any other language. HIGHEST PRIORITY — overrides everything else.",
        f"CRITICAL: Generate ALL texts in {name} (ISO code '{lang}'). The instructions are in French, but every word you write must be in {name}. Use perfect grammar, spelling and all required accents/special characters for that language. Do NOT write any French. Every single word must be in that language.",
    )


def _lines(title: str, values) -> str:
    items = [str(v).strip() for v in (values or []) if str(v).strip()]
    return f"{title} :\n" + "\n".join(f"- {v}" for v in items) if items else ""


def build_product_context(context: dict) -> str:
    """Everything the writer may rely on: seller facts, seller angles, market research."""
    parts = [
        f"BOUTIQUE : {context['store_name']}",
        f"PRODUIT(S) : {', '.join(context['product_names'])}",
        f"PUBLIC : {context.get('target_gender', 'femme')}",
    ]
    if context.get("product_price"):
        parts.append(f"PRIX : {context['product_price']}")

    description = (context.get("product_description") or "").strip()
    if description:
        parts.append(
            "DESCRIPTION DU VENDEUR (seule source pour les faits : matière, taille, chiffres, contenu) :\n"
            + description
        )

    angles = (context.get("marketing_angles") or "").strip()
    if angles:
        parts.append("ANGLES MARKETING DU VENDEUR (priorité absolue, le cœur de tous les textes) :\n" + angles)

    offer = (context.get("marketing_offer") or "").strip()
    if offer:
        parts.append("OFFRE MARKETING DU VENDEUR (les seules offres et les seuls prix à citer ; n'en invente pas d'autres) :\n"
                     + offer)

    brief = context.get("market_brief") or {}
    if brief:
        found_angles = [
            " — ".join(p for p in (a.get("name", ""), a.get("idea", "")) if p)
            for a in brief.get("angles", [])
        ]
        questions = [
            f"{q.get('question', '')} → {q.get('answer', '')}" for q in brief.get("questions", [])
        ]
        research = [
            f"En une phrase : {brief['summary']}" if brief.get("summary") else "",
            f"Le problème du client : {brief['problem']}" if brief.get("problem") else "",
            _lines("Angles qui font acheter ce produit", found_angles),
            _lines("Avantages recherchés par les clients", brief.get("benefits")),
            _lines("Comment il marche", brief.get("how_it_works")) if explains_usage(context) else "",
            _lines("Mots que les clients utilisent", brief.get("customer_words")),
            _lines("Questions avant d'acheter", questions),
        ]
        parts.append(
            "RECHERCHE MARCHÉ (idées pour trouver les bons arguments ; ne copie aucune phrase. "
            "Ce ne sont pas des faits sur CE produit : n'en reprends ni chiffre, ni label, ni matière) :\n"
            + "\n".join(r for r in research if r)
        )

    return "\n\n".join(parts)


IMAGE_NOTE = """
Des photos du produit sont jointes. Regarde-les bien : forme, couleur, matière, taille, façon de s'en servir.
Décris seulement ce que tu vois, avec des mots simples. Les textes doivent correspondre à CE produit exact.
"""


def image_note(context: dict) -> str:
    return IMAGE_NOTE if context.get("has_images") else ""
