# modules/schedule.py
import pandas as pd
from modules.team_aliases import canon_team  # <-- DODANE

REQUIRED_COLS = ["Date", "Home Team", "Away Team"]


def list_fixtures_leagues(fixtures_path: str) -> list[str]:
    xl = pd.ExcelFile(fixtures_path)
    return xl.sheet_names


def load_league_schedule(fixtures_path: str, sheet_name: str) -> pd.DataFrame:
    df = pd.read_excel(fixtures_path, sheet_name=sheet_name)

    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"[FIXTURES:{sheet_name}] Brakuje kolumn: {missing}")

    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")

    out = df[["Date", "Home Team", "Away Team"]].copy()
    out.columns = ["date", "home", "away"]
    out = out.dropna(subset=["date", "home", "away"]).sort_values("date").reset_index(drop=True)

    # ===== NAJWAŻNIEJSZE: KANONIZACJA NAZW =====
    out["home"] = out["home"].astype(str).apply(canon_team)
    out["away"] = out["away"].astype(str).apply(canon_team)
    # ===========================================

    return out
