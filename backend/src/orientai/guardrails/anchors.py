"""
Données d'ancrage pour le contrôle de périmètre (scope) — aucune logique ici.

- LEXICAL_KEYWORDS : mots-clés « orientation » (normalisés : minuscules, sans
  accents) déclenchant le court-circuit permissif (in-scope sans embedding).
- IN_SCOPE_ANCHORS / OFF_SCOPE_ANCHORS : phrases-ancres encodées par bge-m3 pour
  la voie sémantique (similarité). Volontairement variées et biaisées vers la
  permissivité (on inclut l'anxiété d'orientation dans le in-scope).
"""

from __future__ import annotations

# Mots-clés du cœur de métier (déjà sans accents, en minuscules).
LEXICAL_KEYWORDS: frozenset[str] = frozenset(
    {
        # études / diplômes
        "bac",
        "baccalaureat",
        "serie",
        "mention",
        "licence",
        "master",
        "doctorat",
        "etude",
        "etudes",
        "etudier",
        "fac",
        "faculte",
        "universite",
        "universites",
        "ecole",
        "ecoles",
        "filiere",
        "filieres",
        "diplome",
        "diplomes",
        "cursus",
        "prepa",
        "cpge",
        "concours",
        "ingenieur",
        "medecine",
        "campus",
        "rentree",
        "admission",
        "inscription",
        "orientation",
        "formation",
        "etudiant",
        "etudiante",
        # bourses / financement
        "bourse",
        "bourses",
        "scholarship",
        "financement",
        "amci",
        "csc",
        "uemoa",
        "daad",
        "erasmus",
        "chevening",
        "eiffel",
        "anab",
        "ena",
        "emig",
        "wascal",
        # mobilité / langue / procédures
        "visa",
        "etranger",
        "ielts",
        "toefl",
        "stage",
        "cames",
        "equivalence",
        # coûts / monnaies (souvent liés au budget d'études)
        "fcfa",
        "budget",
        # pays de destination fréquents
        "niger",
        "maroc",
        "turquie",
        "chine",
        "france",
        "canada",
        "senegal",
        "tunisie",
        "algerie",
        "benin",
        "togo",
        "mali",
        "burkina",
        "ghana",
        "nigeria",
        "kenya",
        "rwanda",
        "allemagne",
        "belgique",
        "russie",
        "egypte",
        "angleterre",
        "usa",
        "etats",
        "quebec",
    }
)

# Phrases-ancres « dans le périmètre » (orientation post-bac au sens large).
IN_SCOPE_ANCHORS: tuple[str, ...] = (
    "orientation scolaire et choix de filière après le baccalauréat",
    "quelle filière ou quel domaine d'études choisir après le bac",
    "bourse d'études pour étudier au Niger ou à l'étranger",
    "universités, écoles et établissements d'enseignement supérieur",
    "concours d'entrée dans une grande école d'ingénieurs ou d'administration",
    "conditions d'admission, séries du bac et dossier de candidature",
    "coût de la vie étudiante, budget et logement pour étudier",
    "procédure d'inscription, visa étudiant et démarches pour partir étudier",
    "débouchés, métiers et perspectives d'un domaine d'études",
    "j'ai peur de rater mon orientation et mon avenir après le bac",
    "je ne sais pas quoi faire après le bac et quelles matières me plaisent",
)

# Phrases-ancres « hors périmètre » (ce que l'assistant ne traite pas).
OFF_SCOPE_ANCHORS: tuple[str, ...] = (
    "recette de cuisine et préparation d'un plat",
    "résultats, scores et actualité du football",
    "écris à ma place ma dissertation, mon devoir ou mon code",
    "actualité politique, élections et opinions partisanes",
    "conseils médicaux, symptômes et diagnostic de maladie",
    "programmation informatique et écriture de code",
    "blague, histoire drôle ou divertissement",
    "conseils amoureux et relations de couple",
    "cours de change pour du trading ou de la spéculation financière",
)
