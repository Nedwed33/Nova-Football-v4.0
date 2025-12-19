# modules/markets.py
import pandas as pd
from modules.team_aliases import canon_team


def _safe_mean(series: pd.Series) -> float:
    s = pd.to_numeric(series, errors="coerce")
    if s.dropna().empty:
        return float("nan")
    return float(s.mean())


def _safe_div(a: float, b: float) -> float:
    if b is None or b == 0 or pd.isna(b):
        return float("nan")
    if a is None or pd.isna(a):
        return float("nan")
    return float(a) / float(b)


def compute_team_markets(team_matches: pd.DataFrame, last_n: int = 10) -> pd.DataFrame:
    required = {"team", "date", "gf", "ga", "ht_gf", "ht_ga"}
    missing = required - set(team_matches.columns)
    if missing:
        raise ValueError(f"Brakuje kolumn: {sorted(missing)}")

    tm = team_matches.copy()
    tm["team"] = tm["team"].astype(str).apply(canon_team)
    tm = tm.sort_values(["team", "date"])
    rows = []

    has_shots = {"shots_for", "shots_against"}.issubset(tm.columns)
    has_sot = {"sot_for", "sot_against"}.issubset(tm.columns)
    has_corners = {"corners_for", "corners_against"}.issubset(tm.columns)
    has_yellows = {"yellows_for", "yellows_against"}.issubset(tm.columns)
    has_reds = {"reds_for", "reds_against"}.issubset(tm.columns)

    for team, g in tm.groupby("team"):
        last = g.tail(last_n).copy()
        m = len(last)
        if m == 0:
            continue

        # 1H
        s1h = (last["ht_gf"] > 0).mean()
        c1h = (last["ht_ga"] > 0).mean()
        ht_total = last["ht_gf"] + last["ht_ga"]
        p_o05_1h = (ht_total >= 1).mean()

        # 2H
        sh_gf = last["gf"] - last["ht_gf"]
        sh_ga = last["ga"] - last["ht_ga"]
        s2h = (sh_gf > 0).mean()
        c2h = (sh_ga > 0).mean()
        sh_total = sh_gf + sh_ga
        p_o15_2h = (sh_total >= 2).mean()

        # FT
        gs = (last["gf"] > 0).mean()
        gc = (last["ga"] > 0).mean()
        p_btts = ((last["gf"] > 0) & (last["ga"] > 0)).mean()

        out = {
            "team": team,
            "matches_used": m,

            "S1H_%": round(100 * s1h, 1),
            "C1H_%": round(100 * c1h, 1),

            "S2H_%": round(100 * s2h, 1),
            "C2H_%": round(100 * c2h, 1),

            "GS_%": round(100 * gs, 1),
            "GC_%": round(100 * gc, 1),

            "P_O05_1H_%": round(100 * p_o05_1h, 1),
            "P_O15_2H_%": round(100 * p_o15_2h, 1),
            "P_BTTS_%": round(100 * p_btts, 1),

            "AVG_1H_goals": round(float(ht_total.mean()), 3),
            "AVG_2H_goals": round(float(sh_total.mean()), 3),
            "AVG_FT_goals": round(float((last["gf"] + last["ga"]).mean()), 3),
        }

        # PRO: shots/sot/corners/cards
        out["Shots_for_avg"] = round(_safe_mean(last["shots_for"]), 3) if has_shots else float("nan")
        out["Shots_against_avg"] = round(_safe_mean(last["shots_against"]), 3) if has_shots else float("nan")

        out["SOT_for_avg"] = round(_safe_mean(last["sot_for"]), 3) if has_sot else float("nan")
        out["SOT_against_avg"] = round(_safe_mean(last["sot_against"]), 3) if has_sot else float("nan")

        out["Corners_for_avg"] = round(_safe_mean(last["corners_for"]), 3) if has_corners else float("nan")
        out["Corners_against_avg"] = round(_safe_mean(last["corners_against"]), 3) if has_corners else float("nan")

        out["Yellows_for_avg"] = round(_safe_mean(last["yellows_for"]), 3) if has_yellows else float("nan")
        out["Yellows_against_avg"] = round(_safe_mean(last["yellows_against"]), 3) if has_yellows else float("nan")

        if has_reds:
            reds_for = pd.to_numeric(last["reds_for"], errors="coerce").fillna(0)
            reds_against = pd.to_numeric(last["reds_against"], errors="coerce").fillna(0)
            out["Reds_for_avg"] = round(float(reds_for.mean()), 3)
            out["Reds_against_avg"] = round(float(reds_against.mean()), 3)
            out["Red_any_rate_%"] = round(100 * float(((reds_for + reds_against) > 0).mean()), 1)
        else:
            out["Reds_for_avg"] = float("nan")
            out["Reds_against_avg"] = float("nan")
            out["Red_any_rate_%"] = float("nan")

        # --- Indeksy (0..100) ---
        sf = out["Shots_for_avg"]
        sa = out["Shots_against_avg"]
        cf = out["Corners_for_avg"]
        ca = out["Corners_against_avg"]

        pressure_raw = 0.0
        if not pd.isna(sf): pressure_raw += 2.0 * sf
        if not pd.isna(cf): pressure_raw += 1.2 * cf
        if not pd.isna(sa): pressure_raw -= 1.5 * sa
        if not pd.isna(ca): pressure_raw -= 0.8 * ca

        pressure_norm = (pressure_raw + 20.0) / 50.0
        pressure_norm = max(0.0, min(1.0, pressure_norm))
        out["PRESSURE_idx"] = round(100 * pressure_norm, 1)

        sotf = out["SOT_for_avg"]
        sot_rate = _safe_div(sotf, sf)  # SOT/SH
        if pd.isna(sot_rate):
            out["SHOT_QUALITY_idx"] = float("nan")
        else:
            sr = max(0.15, min(0.55, sot_rate))
            quality_norm = (sr - 0.15) / (0.55 - 0.15)
            out["SHOT_QUALITY_idx"] = round(100 * quality_norm, 1)

        yf = out["Yellows_for_avg"]
        ya = out["Yellows_against_avg"]
        red_rate = out["Red_any_rate_%"]

        chaos_raw = 0.0
        if not pd.isna(yf): chaos_raw += 1.0 * yf
        if not pd.isna(ya): chaos_raw += 0.7 * ya
        if not pd.isna(red_rate): chaos_raw += 0.05 * red_rate

        chaos_norm = (chaos_raw - 2.0) / 10.0
        chaos_norm = max(0.0, min(1.0, chaos_norm))
        out["CHAOS_idx"] = round(100 * chaos_norm, 1)

        rows.append(out)

    return pd.DataFrame(rows).sort_values("team").reset_index(drop=True)
