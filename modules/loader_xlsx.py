# modules/loader_xlsx.py
import re
import pandas as pd
from modules.team_aliases import canon_team

REQUIRED_COLS = [
    "Date", "Time",
    "HomeTeam", "AwayTeam",
    "FTHG", "FTAG",
    "HTHG", "HTAG",
]

PRO_STAT_COLS = [
    "HS", "AS", "HST", "AST",
    "HC", "AC",
    "HF", "AF",
    "HY", "AY",
    "HR", "AR",
]

PRO_ODDS_COLS_CANDIDATES = [
    # 1X2 close/avg/max
    "AvgCH", "AvgCD", "AvgCA",
    "MaxCH", "MaxCD", "MaxCA",

    # O/U 2.5 close/avg/max
    "AvgC>2.5", "AvgC<2.5",
    "MaxC>2.5", "MaxC<2.5",

    # fallback
    "Avg>2.5", "Avg<2.5", "Max>2.5", "Max<2.5",
]

PL_MONTH = {
    "sty": 1, "lut": 2, "mar": 3, "kwi": 4, "maj": 5, "cze": 6,
    "lip": 7, "sie": 8, "wrz": 9, "paz": 10, "paź": 10, "lis": 11, "gru": 12,
}

_RE_ODDS_A = re.compile(r"^\s*(?P<m>sty|lut|mar|kwi|maj|cze|lip|sie|wrz|paź|paz|lis|gru)\.(?P<d>\d{1,2})\s*$", re.IGNORECASE)
_RE_ODDS_B = re.compile(r"^\s*(?P<d>\d{1,2})\.(?P<m>sty|lut|mar|kwi|maj|cze|lip|sie|wrz|paź|paz|lis|gru)\s*$", re.IGNORECASE)


def list_leagues(path: str) -> list[str]:
    xl = pd.ExcelFile(path)
    return xl.sheet_names


def _parse_odds_value(x) -> float | None:
    """
    Naprawia kursy, które Excel potrafi zamienić na daty/teksty w stylu:
    - Timestamp(1900-01-29) -> 1.29
    - "sty.29" -> 1.29
    - "03.maj" -> 3.05
    Zwraca float albo None.
    """
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None

    if isinstance(x, (int, float)) and not pd.isna(x):
        v = float(x)
        if 1.0 <= v <= 200.0:
            return v
        return None

    if isinstance(x, (pd.Timestamp,)) and not pd.isna(x):
        m = int(x.month)
        d = int(x.day)
        return float(f"{m}.{d:02d}")

    s = str(x).strip()
    if not s or s.lower() in {"nan", "none", "null", "-"}:
        return None

    s2 = s.replace(",", ".")
    try:
        v = float(s2)
        if 1.0 <= v <= 200.0:
            return v
    except Exception:
        pass

    m1 = _RE_ODDS_A.match(s.lower())
    if m1:
        mm = PL_MONTH.get(m1.group("m").lower())
        dd = int(m1.group("d"))
        if mm:
            return float(f"{mm}.{dd:02d}")

    m2 = _RE_ODDS_B.match(s.lower())
    if m2:
        dd = int(m2.group("d"))
        mm = PL_MONTH.get(m2.group("m").lower())
        if mm:
            return float(f"{dd}.{mm:02d}")

    return None


def _coerce_numeric(df: pd.DataFrame, cols: list[str]) -> None:
    for c in cols:
        if c not in df.columns:
            continue

        is_odds_like = (
            ">" in c or "<" in c or
            c.lower().startswith(("avg", "max", "b365", "ps", "cl", "lb", "bf", "bmgm", "bwh", "bv"))
        )

        if is_odds_like:
            df[c] = df[c].apply(_parse_odds_value)
        else:
            df[c] = pd.to_numeric(df[c], errors="coerce")


def load_league_played(path: str, sheet_name: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=sheet_name)

    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"[{sheet_name}] Brakuje kolumn: {missing}")

    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")

    t = df["Time"].astype(str).str.strip()
    dt = pd.to_datetime(
        df["Date"].dt.strftime("%Y-%m-%d") + " " + t,
        errors="coerce"
    )

    df["match_datetime"] = dt
    df.loc[df["match_datetime"].isna(), "match_datetime"] = df.loc[
        df["match_datetime"].isna(), "Date"
    ]

    _coerce_numeric(df, ["FTHG", "FTAG", "HTHG", "HTAG"])
    _coerce_numeric(df, PRO_STAT_COLS)

    present_odds = [c for c in PRO_ODDS_COLS_CANDIDATES if c in df.columns]
    _coerce_numeric(df, present_odds)

    played = df.dropna(subset=["FTHG", "FTAG", "HTHG", "HTAG"]).copy()

    played["HomeTeam"] = played["HomeTeam"].astype(str).apply(canon_team)
    played["AwayTeam"] = played["AwayTeam"].astype(str).apply(canon_team)

    played = played.sort_values("match_datetime").reset_index(drop=True)
    return played


def to_team_long_format(played: pd.DataFrame) -> pd.DataFrame:
    stat_cols = [c for c in PRO_STAT_COLS if c in played.columns]
    odds_cols = [c for c in PRO_ODDS_COLS_CANDIDATES if c in played.columns]

    base = ["match_datetime", "HomeTeam", "AwayTeam", "FTHG", "FTAG", "HTHG", "HTAG"]
    cols = base + stat_cols + odds_cols

    home = played[cols].copy()
    home.rename(columns={
        "match_datetime": "date",
        "HomeTeam": "team",
        "AwayTeam": "opponent",
        "FTHG": "gf",
        "FTAG": "ga",
        "HTHG": "ht_gf",
        "HTAG": "ht_ga",
    }, inplace=True)
    home["venue"] = "H"

    if "HS" in home.columns:  home["shots_for"] = home["HS"]
    if "AS" in home.columns:  home["shots_against"] = home["AS"]
    if "HST" in home.columns: home["sot_for"] = home["HST"]
    if "AST" in home.columns: home["sot_against"] = home["AST"]
    if "HC" in home.columns:  home["corners_for"] = home["HC"]
    if "AC" in home.columns:  home["corners_against"] = home["AC"]
    if "HF" in home.columns:  home["fouls_for"] = home["HF"]
    if "AF" in home.columns:  home["fouls_against"] = home["AF"]
    if "HY" in home.columns:  home["yellows_for"] = home["HY"]
    if "AY" in home.columns:  home["yellows_against"] = home["AY"]
    if "HR" in home.columns:  home["reds_for"] = home["HR"]
    if "AR" in home.columns:  home["reds_against"] = home["AR"]

    away = played[cols].copy()
    away.rename(columns={
        "match_datetime": "date",
        "HomeTeam": "opponent",
        "AwayTeam": "team",
        "FTHG": "ga",
        "FTAG": "gf",
        "HTHG": "ht_ga",
        "HTAG": "ht_gf",
    }, inplace=True)
    away["venue"] = "A"

    if "HS" in away.columns:  away["shots_against"] = away["HS"]
    if "AS" in away.columns:  away["shots_for"] = away["AS"]
    if "HST" in away.columns: away["sot_against"] = away["HST"]
    if "AST" in away.columns: away["sot_for"] = away["AST"]
    if "HC" in away.columns:  away["corners_against"] = away["HC"]
    if "AC" in away.columns:  away["corners_for"] = away["AC"]
    if "HF" in away.columns:  away["fouls_against"] = away["HF"]
    if "AF" in away.columns:  away["fouls_for"] = away["AF"]
    if "HY" in away.columns:  away["yellows_against"] = away["HY"]
    if "AY" in away.columns:  away["yellows_for"] = away["AY"]
    if "HR" in away.columns:  away["reds_against"] = away["HR"]
    if "AR" in away.columns:  away["reds_for"] = away["AR"]

    tm = pd.concat([home, away], ignore_index=True)

    tm["team"] = tm["team"].astype(str).apply(canon_team)
    tm["opponent"] = tm["opponent"].astype(str).apply(canon_team)

    tm = tm.sort_values(["team", "date"]).reset_index(drop=True)
    return tm
