# modules/team_aliases.py
# Jedno źródło prawdy dla nazw drużyn (fixtures / history / markets)

import unicodedata


def _norm(name: str) -> str:
    if not isinstance(name, str):
        return name
    # usunięcie akcentów + normalizacja
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    return (
        name.lower()
        .replace(".", "")
        .replace("'", "")
        .replace("’", "")
        .replace("-", " ")
        .replace("_", " ")
        .replace("  ", " ")
        .strip()
    )


# KLUCZ = nazwa z Terminarza (po _norm)
# WARTOŚĆ = nazwa kanoniczna z Football_Data
TEAM_ALIASES = {
    # ===== LA LIGA =====
    "rayo vallecano": "Vallecano",
    "valencia cf": "Valencia",
    "real oviedo": "Oviedo",
    "levante ud": "Levante",
    "ca osasuna": "Osasuna",
    "athletic club": "Ath Bilbao",
    "girona fc": "Girona",
    "villarreal cf": "Villarreal",
    "elche cf": "Elche",
    "real betis": "Betis",
    "atletico de madrid": "Ath Madrid",
    "rcd espanyol de barcelona": "Espanol",
    "sevilla fc": "Sevilla",
    "deportivo alaves": "Alaves",
    "rcd mallorca": "Mallorca",
    "real sociedad": "Sociedad",
    "fc barcelona": "Barcelona",
    "getafe cf": "Getafe",

    # ===== BUNDESLIGA =====
    "borussia dortmund": "Dortmund",
    "hamburger sv": "Hamburg",
    "1 fc koln": "FC Koln",
    "fc augsburg": "Augsburg",
    "vfl wolfsburg": "Wolfsburg",
    "vfb stuttgart": "Stuttgart",
    "rb leipzig": "RB Leipzig",
    "1 fsv mainz 05": "Mainz",
    "borussia monchengladbach": "M'gladbach",
    "eintracht frankfurt": "Ein Frankfurt",
    "fc st pauli": "St Pauli",
    "1 fc union berlin": "Union Berlin",
    "sv werder bremen": "Werder Bremen",
    "sport club freiburg": "Freiburg",
    "bayer 04 leverkusen": "Leverkusen",
    "fc bayern munchen": "Bayern Munich",
    "tsg hoffenheim": "Hoffenheim",

    # ===== LIGUE 1 =====
    "toulouse fc": "Toulouse",
    "as monaco": "Monaco",
    "ogc nice": "Nice",
    "losc lille": "Lille",
    "olympique de marseille": "Marseille",
    "stade brestois 29": "Brest",
    "havre athletic club": "Le Havre",
    "fc lorient": "Lorient",
    "paris saint germain": "Paris SG",
    "rc lens": "Lens",
    "angers sco": "Angers",
    "rc strasbourg alsace": "Strasbourg",
    "olympique lyonnais": "Lyon",
    "fc nantes": "Nantes",
    "stade rennais fc": "Rennes",
    "aj auxerre": "Auxerre",
    "fc metz": "Metz",

    # ===== EREDIVISIE =====
    "heracles almelo": "Heracles",
    "excelsior rotterdam": "Excelsior",
    "nec nijmegen": "Nijmegen",
    "nac breda": "NAC Breda",
    "fc utrecht": "Utrecht",
    "pec zwolle": "Zwolle",
    "go ahead eagles": "Go Ahead Eagles",
    "az": "AZ Alkmaar",
    "fc volendam": "Volendam",
    "fc twente": "Twente",
    "psv": "PSV Eindhoven",
    "fc groningen": "Groningen",
    "sc heerenveen": "Heerenveen",
    "sparta rotterdam": "Sparta Rotterdam",
    "ajax": "Ajax",

    # ===== SERIE A =====
    "hellas verona": "Verona",

    # ===== PREMIERA LIGA (PORTUGALIA) =====
    "sporting cp": "Sp Lisbon",
    "vitoria sc": "Guimaraes",
    "rio ave fc": "Rio Ave",
    "fc famalicao": "Famalicao",

    # ===== PREMIER LEAGUE =====
    "man utd": "Man United",
    "manchester united": "Man United",
    "man city": "Man City",
    "manchester city": "Man City",
    "spurs": "Tottenham",
    "nottm forest": "Nott'm Forest",
}


def canon_team(name: str) -> str:
    """
    Zwraca nazwę kanoniczną drużyny.
    Jeśli nie ma aliasu – zwraca nazwę po strip().
    """
    if not isinstance(name, str):
        return name
    key = _norm(name)
    return TEAM_ALIASES.get(key, name.strip())
