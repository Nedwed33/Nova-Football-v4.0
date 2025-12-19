# modules/halves.py
import pandas as pd

def compute_halves_stats(team_matches: pd.DataFrame, last_n: int = 10) -> pd.DataFrame:
    """
    Liczy statystyki 1H i 2H z ostatnich N meczów dla każdej drużyny
    Wymaga kolumn:
    - team, date
    - ht_gf, ht_ga
    - gf, ga
    """

    required = {"team", "date", "gf", "ga", "ht_gf", "ht_ga"}
    missing = required - set(team_matches.columns)
    if missing:
        raise ValueError(f"Brakuje kolumn: {sorted(missing)}")

    rows = []

    tm = team_matches.sort_values(["team", "date"]).copy()

    for team, g in tm.groupby("team"):
        last = g.tail(last_n).copy()
        m = len(last)
        if m == 0:
            continue

        # 1H
        ht_scored = (last["ht_gf"] > 0).sum()
        ht_conceded = (last["ht_ga"] > 0).sum()
        ht_over = ((last["ht_gf"] + last["ht_ga"]) > 0).sum()

        # 2H
        sh_gf = last["gf"] - last["ht_gf"]
        sh_ga = last["ga"] - last["ht_ga"]

        sh_scored = (sh_gf > 0).sum()
        sh_conceded = (sh_ga > 0).sum()
        sh_over = ((sh_gf + sh_ga) > 0).sum()

        rows.append({
            "team": team,
            "matches_used": m,

            # 1H
            "1H_scored_%": round(100 * ht_scored / m, 1),
            "1H_conceded_%": round(100 * ht_conceded / m, 1),
            "1H_over0_5_%": round(100 * ht_over / m, 1),
            "1H_GF_avg": round(last["ht_gf"].mean(), 3),
            "1H_GA_avg": round(last["ht_ga"].mean(), 3),

            # 2H
            "2H_scored_%": round(100 * sh_scored / m, 1),
            "2H_conceded_%": round(100 * sh_conceded / m, 1),
            "2H_over0_5_%": round(100 * sh_over / m, 1),
            "2H_GF_avg": round(sh_gf.mean(), 3),
            "2H_GA_avg": round(sh_ga.mean(), 3),
        })

    df = pd.DataFrame(rows)

    df = df.sort_values(
        ["1H_over0_5_%", "2H_over0_5_%"],
        ascending=False
    ).reset_index(drop=True)

    return df
