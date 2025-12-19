import os
import pandas as pd
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from config import OUT_MARKETS_XLSX, OUT_FIXTURES_XLSX
from modules.scoring import score_o05_1h, score_o15_2h, score_btts, score_to_prob

OUT_WEEKEND_REPORT = r"output\WEEKEND_REPORT.xlsx"
TOPS = [5, 10]  # TOP5 i TOP10 globalnie (wszystkie ligi)


def ensure_output_dir(path: str) -> None:
    d = os.path.dirname(path)
    if d and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)


def get_next_weekend_range_ams_naive():
    tz = ZoneInfo("Europe/Amsterdam")
    now_ams = datetime.now(tz)

    # Mon=0 ... Sun=6, Fri=4
    if now_ams.weekday() in (4, 5, 6):
        days_since_fri = now_ams.weekday() - 4
        fri_date = now_ams.date() - timedelta(days=days_since_fri)
    else:
        days_until_fri = (4 - now_ams.weekday()) % 7
        fri_date = now_ams.date() + timedelta(days=days_until_fri)

    start_naive = datetime.combine(fri_date, time(0, 0))
    end_naive = start_naive + timedelta(days=3)  # pon 00:00
    return now_ams, start_naive, end_naive


def filter_weekend(fixtures: pd.DataFrame, start_naive: datetime, end_naive: datetime) -> pd.DataFrame:
    df = fixtures.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date", "home", "away"])
    return df[(df["date"] >= start_naive) & (df["date"] < end_naive)].sort_values("date").reset_index(drop=True)


def normalize(s: str) -> str:
    return str(s).strip()


def make_recommendation(prob, score) -> str:
    """
    Prosta, czytelna klasyfikacja:
    STRONG - najlepsze mecze
    OK     - dobre do rozważenia
    WATCH  - średnie, tylko przy dobrym kursie / potwierdzeniu
    SKIP   - pomijamy
    """
    try:
        if prob is None or score is None or (pd.isna(prob) or pd.isna(score)):
            return "SKIP"
        prob = float(prob)
        score = float(score)
    except Exception:
        return "SKIP"

    if prob >= 62 and score >= 5:
        return "STRONG"
    if prob >= 58 and score >= 4:
        return "STRONG"
    if prob >= 54 and score >= 3:
        return "OK"
    if prob >= 50 and score >= 2:
        return "WATCH"
    return "SKIP"


def add_recommendation(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    out["RECOMMENDATION"] = out.apply(lambda r: make_recommendation(r.get("prob_%"), r.get("score")), axis=1)

    # sortowanie: STRONG -> OK -> WATCH -> SKIP, potem prob desc, score desc, date asc
    order = {"STRONG": 0, "OK": 1, "WATCH": 2, "SKIP": 3}
    out["_reco_rank"] = out["RECOMMENDATION"].map(order).fillna(99)

    out["_has_prob"] = out["prob_%"].notna()
    out = out.sort_values(
        ["_reco_rank", "_has_prob", "prob_%", "score", "date"],
        ascending=[True, False, False, False, True],
    ).drop(columns=["_reco_rank", "_has_prob"])

    return out.reset_index(drop=True)


def top_n_global(df: pd.DataFrame, n: int) -> pd.DataFrame:
    if df.empty:
        return df

    d = df.copy()
    d["_has_prob"] = d["prob_%"].notna()
    d = d[d["_has_prob"]].copy()
    d = d.sort_values(["prob_%", "score", "date"], ascending=[False, False, True]).drop(columns=["_has_prob"])
    return d.head(n).reset_index(drop=True)


def build_for_league_all_matches(league: str, fix_wk: pd.DataFrame, mk: pd.DataFrame):
    """
    Zwraca:
    - df1: O05 1H dla wszystkich meczów weekendu (także bez dopasowania -> z powodem)
    - df2: O15 2H jw.
    - dfb: BTTS jw. (tu część może być 'SKIP_BETON')
    - skipped_matches: lista meczów, które nie mogły być policzone (brak nazw w MARKETS)
    """

    mk2 = mk.copy()
    mk2["team"] = mk2["team"].map(normalize)
    prof = mk2.drop_duplicates(subset=["team"]).set_index("team")

    rows_1h, rows_2h, rows_btts = [], [], []
    skipped_matches = []

    for _, r in fix_wk.iterrows():
        dt = r["date"]
        home = normalize(r["home"])
        away = normalize(r["away"])

        home_ok = home in prof.index
        away_ok = away in prof.index

        if not home_ok or not away_ok:
            skipped_matches.append({
                "league": league,
                "date": dt,
                "home": home,
                "away": away,
                "reason": f"NO_TEAM_IN_MARKETS: home_ok={home_ok}, away_ok={away_ok}"
            })

            # żeby liga nie znikała — dodajemy wiersz bez wyniku
            rows_1h.append({"league": league, "date": dt, "home": home, "away": away,
                            "score": None, "prob_%": None, "note": "NO_MARKETS_MATCH"})
            rows_2h.append({"league": league, "date": dt, "home": home, "away": away,
                            "score": None, "prob_%": None, "note": "NO_MARKETS_MATCH"})
            rows_btts.append({"league": league, "date": dt, "home": home, "away": away,
                              "score": None, "prob_%": None, "note": "NO_MARKETS_MATCH"})
            continue

        h = prof.loc[home].to_dict()
        a = prof.loc[away].to_dict()

        # 1H
        s1 = score_o05_1h(h, a)
        p1 = score_to_prob(s1, "O05_1H")
        rows_1h.append({
            "league": league, "date": dt, "home": home, "away": away,
            "score": s1, "prob_%": round(p1, 1),
            "home_S1H_%": h.get("S1H_%"), "away_C1H_%": a.get("C1H_%"),
            "away_S1H_%": a.get("S1H_%"), "home_C1H_%": h.get("C1H_%"),
            "note": ""
        })

        # 2H
        s2 = score_o15_2h(h, a)
        p2 = score_to_prob(s2, "O15_2H")
        rows_2h.append({
            "league": league, "date": dt, "home": home, "away": away,
            "score": s2, "prob_%": round(p2, 1),
            "home_S2H_%": h.get("S2H_%"), "away_C2H_%": a.get("C2H_%"),
            "away_S2H_%": a.get("S2H_%"), "home_C2H_%": h.get("C2H_%"),
            "note": ""
        })

        # BTTS
        sb = score_btts(h, a)
        if sb == -999:
            rows_btts.append({
                "league": league, "date": dt, "home": home, "away": away,
                "score": None, "prob_%": None,
                "home_GS_%": h.get("GS_%"), "home_GC_%": h.get("GC_%"),
                "away_GS_%": a.get("GS_%"), "away_GC_%": a.get("GC_%"),
                "note": "SKIP_BETON (GC_% < 35)"
            })
        else:
            pb = score_to_prob(sb, "BTTS")
            rows_btts.append({
                "league": league, "date": dt, "home": home, "away": away,
                "score": sb, "prob_%": round(pb, 1),
                "home_GS_%": h.get("GS_%"), "home_GC_%": h.get("GC_%"),
                "away_GS_%": a.get("GS_%"), "away_GC_%": a.get("GC_%"),
                "note": ""
            })

    df1 = pd.DataFrame(rows_1h)
    df2 = pd.DataFrame(rows_2h)
    dfb = pd.DataFrame(rows_btts)

    # dodaj RECOMMENDATION + sensowne sortowanie
    df1 = add_recommendation(df1)
    df2 = add_recommendation(df2)
    dfb = add_recommendation(dfb)

    return df1, df2, dfb, pd.DataFrame(skipped_matches)


def safe_sheet(name: str) -> str:
    # Excel: max 31 znaków
    return name[:31]


def main():
    print("=== BUILD WEEKEND REPORT (ALL MATCHES + RECOMMENDATION + TOPS) ===")
    ensure_output_dir(OUT_WEEKEND_REPORT)

    now_ams, wk_start, wk_end = get_next_weekend_range_ams_naive()
    print("Czas AMS:", now_ams.strftime("%Y-%m-%d %H:%M:%S"))
    print("Weekend:", wk_start.strftime("%Y-%m-%d %H:%M"), "->", (wk_end - timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M"))

    leagues = pd.ExcelFile(OUT_FIXTURES_XLSX).sheet_names
    print("Ligi (FIXTURES.xlsx):", leagues)

    global_1h, global_2h, global_btts = [], [], []
    all_skipped_matches = []

    meta = pd.DataFrame([{
        "generated_at_ams": now_ams.strftime("%Y-%m-%d %H:%M:%S"),
        "weekend_start": wk_start.strftime("%Y-%m-%d %H:%M:%S"),
        "weekend_end": wk_end.strftime("%Y-%m-%d %H:%M:%S"),
        "markets_source": OUT_MARKETS_XLSX,
        "fixtures_source": OUT_FIXTURES_XLSX,
        "leagues_total": len(leagues),
        "tops": str(TOPS),
    }])

    with pd.ExcelWriter(OUT_WEEKEND_REPORT, engine="openpyxl") as w:
        meta.to_excel(w, sheet_name="META", index=False)

        for league in leagues:
            fix = pd.read_excel(OUT_FIXTURES_XLSX, sheet_name=league)
            mk = pd.read_excel(OUT_MARKETS_XLSX, sheet_name=league)

            fix_wk = filter_weekend(fix, wk_start, wk_end)

            df1, df2, dfb, skipped_m = build_for_league_all_matches(league, fix_wk, mk)

            # zapis per liga (pełna lista meczów weekendu)
            df1.to_excel(w, sheet_name=safe_sheet(f"{league}_O05_1H"), index=False)
            df2.to_excel(w, sheet_name=safe_sheet(f"{league}_O15_2H"), index=False)
            dfb.to_excel(w, sheet_name=safe_sheet(f"{league}_BTTS"), index=False)

            # do globalnych
            if not df1.empty:
                global_1h.append(df1)
            if not df2.empty:
                global_2h.append(df2)
            if not dfb.empty:
                global_btts.append(dfb)

            if not skipped_m.empty:
                all_skipped_matches.append(skipped_m)

        # global full
        g1 = pd.concat(global_1h, ignore_index=True) if global_1h else pd.DataFrame()
        g2 = pd.concat(global_2h, ignore_index=True) if global_2h else pd.DataFrame()
        gb = pd.concat(global_btts, ignore_index=True) if global_btts else pd.DataFrame()

        g1 = add_recommendation(g1) if not g1.empty else g1
        g2 = add_recommendation(g2) if not g2.empty else g2
        gb = add_recommendation(gb) if not gb.empty else gb

        g1.to_excel(w, sheet_name="GLOBAL_O05_1H", index=False)
        g2.to_excel(w, sheet_name="GLOBAL_O15_2H", index=False)
        gb.to_excel(w, sheet_name="GLOBAL_BTTS", index=False)

        # TOP5 / TOP10 globalnie
        for n in TOPS:
            top1 = top_n_global(g1, n) if not g1.empty else pd.DataFrame()
            top2 = top_n_global(g2, n) if not g2.empty else pd.DataFrame()
            topb = top_n_global(gb, n) if not gb.empty else pd.DataFrame()

            top1.to_excel(w, sheet_name=safe_sheet(f"TOP{n}_O05_1H"), index=False)
            top2.to_excel(w, sheet_name=safe_sheet(f"TOP{n}_O15_2H"), index=False)
            topb.to_excel(w, sheet_name=safe_sheet(f"TOP{n}_BTTS"), index=False)

        skipped_all = (
            pd.concat(all_skipped_matches, ignore_index=True)
            if all_skipped_matches
            else pd.DataFrame(columns=["league", "date", "home", "away", "reason"])
        )
        skipped_all.to_excel(w, sheet_name="SKIPPED_MATCHES", index=False)

    print("ZAPISANO:", OUT_WEEKEND_REPORT)
    print("=== KONIEC ===")


if __name__ == "__main__":
    main()
