# modules/form.py
import pandas as pd

def _points(gf: float, ga: float) -> int:
    if gf > ga:
        return 3
    if gf == ga:
        return 1
    return 0

def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))

def compute_form(
    team_matches: pd.DataFrame,
    last_n: int,
    weight_old: float,
    weight_last3: float,
    ppg_weight: float,
    gd_weight: float,
    gd_clamp_min: float,
    gd_clamp_max: float
) -> pd.DataFrame:
    tm = team_matches.copy()

    tm["gd"] = tm["gf"] - tm["ga"]
    tm["pts"] = tm.apply(lambda r: _points(r["gf"], r["ga"]), axis=1)

    rows = []

    for team, g in tm.groupby("team"):
        last = g.tail(last_n).copy()
        m = len(last)

        # wagi: starsze = 1.0, ostatnie 3 = 1.5 (momentum)
        last["w"] = weight_old
        if m > 0:
            last.loc[last.tail(3).index, "w"] = weight_last3

        w_sum = float(last["w"].sum()) if m > 0 else 0.0

        pts_w = float((last["pts"] * last["w"]).sum()) if w_sum > 0 else 0.0
        gd_w = float((last["gd"] * last["w"]).sum()) if w_sum > 0 else 0.0

        ppg_w = (pts_w / w_sum) if w_sum > 0 else 0.0
        gdpm_w = (gd_w / w_sum) if w_sum > 0 else 0.0

        # normalizacja do 0..100
        ppg_norm = ppg_w / 3.0  # 0..1
        gdpm_clamped = _clamp(gdpm_w, gd_clamp_min, gd_clamp_max)
        gd_norm = (gdpm_clamped - gd_clamp_min) / (gd_clamp_max - gd_clamp_min)  # 0..1

        score = 100.0 * (ppg_weight * ppg_norm + gd_weight * gd_norm)

        rows.append({
            "team": team,
            "matches_used": m,
            "PPG_weighted": round(ppg_w, 3),
            "GD_per_match_weighted": round(gdpm_w, 3),
            "FORM_0_100": round(score, 2)
        })

    out = pd.DataFrame(rows).sort_values("FORM_0_100", ascending=False).reset_index(drop=True)
    return out
