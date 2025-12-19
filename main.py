import os
import pandas as pd

from config import (
    INPUT_XLSX, FIXTURES_XLSX,
    LAST_N, WEIGHT_OLD, WEIGHT_LAST3,
    PPG_WEIGHT, GD_WEIGHT, GD_CLAMP_MIN, GD_CLAMP_MAX,
    OUT_FORM_XLSX, OUT_MARKETS_XLSX, OUT_FIXTURES_XLSX
)

from modules.loader_xlsx import list_leagues, load_league_played, to_team_long_format
from modules.form import compute_form
from modules.schedule import load_league_schedule

# markets.py musi istnieć (tak jak ostatnio dodaliśmy)
from modules.markets import compute_team_markets


def ensure_output_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)


print("=== START ===")
print("Historia:", INPUT_XLSX)
print("Terminarz:", FIXTURES_XLSX)

ensure_output_dir(OUT_FORM_XLSX)
ensure_output_dir(OUT_MARKETS_XLSX)
ensure_output_dir(OUT_FIXTURES_XLSX)

leagues = list_leagues(INPUT_XLSX)
print("Ligi:", leagues)

# Przechowujemy osobno
form_by_league = {}
markets_by_league = {}
fixtures_by_league = {}

for league in leagues:
    print(f"\n--- {league} ---")
    try:
        # 1) HISTORIA -> FORM / MARKETS
        played = load_league_played(INPUT_XLSX, league)
        team_matches = to_team_long_format(played)

        form_df = compute_form(
            team_matches=team_matches,
            last_n=LAST_N,
            weight_old=WEIGHT_OLD,
            weight_last3=WEIGHT_LAST3,
            ppg_weight=PPG_WEIGHT,
            gd_weight=GD_WEIGHT,
            gd_clamp_min=GD_CLAMP_MIN,
            gd_clamp_max=GD_CLAMP_MAX
        )

        markets_df = compute_team_markets(team_matches, last_n=LAST_N)

        # 2) FIXTURES -> tylko wczytanie i zapis
        fixtures_df = load_league_schedule(FIXTURES_XLSX, league)

        form_by_league[league] = form_df
        markets_by_league[league] = markets_df
        fixtures_by_league[league] = fixtures_df

        print("Rozegrane:", len(played))
        print("Druzyn:", len(form_df))
        print("Fixtures:", len(fixtures_df))

    except Exception as e:
        print(f"UWAGA: {league} pominięta ({e})")

# ZAPIS: FORM.xlsx
with pd.ExcelWriter(OUT_FORM_XLSX, engine="openpyxl") as w:
    for league, df in form_by_league.items():
        df.to_excel(w, sheet_name=league[:31], index=False)
print("ZAPISANO:", OUT_FORM_XLSX)

# ZAPIS: MARKETS.xlsx
with pd.ExcelWriter(OUT_MARKETS_XLSX, engine="openpyxl") as w:
    for league, df in markets_by_league.items():
        df.to_excel(w, sheet_name=league[:31], index=False)
print("ZAPISANO:", OUT_MARKETS_XLSX)

# ZAPIS: FIXTURES.xlsx
with pd.ExcelWriter(OUT_FIXTURES_XLSX, engine="openpyxl") as w:
    for league, df in fixtures_by_league.items():
        df.to_excel(w, sheet_name=league[:31], index=False)
print("ZAPISANO:", OUT_FIXTURES_XLSX)

print("=== KONIEC ===")
