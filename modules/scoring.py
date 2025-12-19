# modules/scoring.py

import math


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _safe_get(d: dict, k: str, default=None):
    try:
        v = d.get(k, default)
        return default if v is None else v
    except Exception:
        return default


def _norm_0_100(x) -> float:
    """
    Normalizuje wejście 0..100 do 0..1, toleruje None/NaN.
    """
    try:
        if x is None:
            return float("nan")
        x = float(x)
        if math.isnan(x):
            return float("nan")
        return _clamp(x / 100.0, 0.0, 1.0)
    except Exception:
        return float("nan")


def _pct(x) -> float:
    """
    Kolumny procentowe trzymasz jako 0..100.
    """
    return _norm_0_100(x)


def _has(d: dict, k: str) -> bool:
    v = d.get(k, None)
    try:
        return v is not None and not math.isnan(float(v))
    except Exception:
        return False


# =========================
# SCORE -> PROB MAPS
# =========================
# Zamiast ręcznych map, stosujemy stabilne funkcje logistyczne.
# Dzięki temu:
# - score może być bardziej granularny,
# - a prob jest gładkie i lepiej różnicuje mecze.
#
# Parametry dobrane konserwatywnie i tak, by nie rozwalić Twojej skali UI.
def _logistic(score: float, mid: float, k: float, lo: float, hi: float) -> float:
    """
    lo..hi w %
    """
    s = float(score)
    p = 1.0 / (1.0 + math.exp(-k * (s - mid)))
    return lo + (hi - lo) * p


def score_to_prob(score: int | float, market: str) -> float:
    """
    market: 'O05_1H' / 'O15_2H' / 'BTTS'
    """
    try:
        s = float(score)
        if math.isnan(s):
            return 0.0
    except Exception:
        return 0.0

    # clamp rozsądny
    s = _clamp(s, -5.0, 12.0)

    if market == "O05_1H":
        # typowo łatwiejszy rynek: sensowny zakres ~35..86
        return float(round(_logistic(s, mid=4.2, k=0.85, lo=34, hi=86), 1))

    if market == "O15_2H":
        # trudniejszy: ~20..78
        return float(round(_logistic(s, mid=4.8, k=0.85, lo=20, hi=78), 1))

    if market == "BTTS":
        # selektywny: ~22..80
        return float(round(_logistic(s, mid=5.0, k=0.80, lo=22, hi=80), 1))

    return 0.0


# =========================
# CORE: FEATURE BLENDING
# =========================
def _blend_goal_base_with_pro(base: float, pressure: float, quality: float, chaos: float,
                              w_pressure: float, w_quality: float, w_chaos: float) -> float:
    """
    base, pressure, quality, chaos: 0..1 (NaN możliwe)
    Zwraca wynik 0..1.
    """
    base = float(base)

    w_sum = 1.0
    s = base

    if not math.isnan(pressure):
        s += w_pressure * pressure
        w_sum += w_pressure
    if not math.isnan(quality):
        s += w_quality * quality
        w_sum += w_quality
    if not math.isnan(chaos):
        s += w_chaos * chaos
        w_sum += w_chaos

    out = s / w_sum
    return _clamp(out, 0.0, 1.0)


def _beton_penalty(concede_pct_1: float, concede_pct_2: float, hard: float, mid: float) -> float:
    """
    concede_pct_*: 0..1
    Zwraca karę 0..1
    """
    c1 = concede_pct_1
    c2 = concede_pct_2

    # hard beton: bardzo niskie tracenie -> duża kara
    if c1 <= hard and c2 <= hard:
        return 0.22
    if c1 <= hard or c2 <= hard:
        return 0.12

    # mid beton: umiarkowanie niskie tracenie -> mała kara
    if c1 <= mid and c2 <= mid:
        return 0.10
    if c1 <= mid or c2 <= mid:
        return 0.05

    return 0.0


# =========================
# MARKET SCORING
# =========================
def score_o05_1h(home_row: dict, away_row: dict) -> float:
    """
    O0.5 1H (PRO):
    - baza: S1H vs C1H (obie strony)
    - dopalacz: PRESSURE + SHOT_QUALITY (bo tempo i jakość zwykle budują wczesne gole)
    - chaos ma mały wpływ (kartki mniej ważne w 1H)
    - beton kary zostają, ale płynne (nie tylko progi)
    """

    # goal-based base (0..1)
    h_s = _pct(_safe_get(home_row, "S1H_%", float("nan")))
    a_s = _pct(_safe_get(away_row, "S1H_%", float("nan")))
    h_c = _pct(_safe_get(home_row, "C1H_%", float("nan")))
    a_c = _pct(_safe_get(away_row, "C1H_%", float("nan")))

    # pro indices (0..1)
    h_p = _pct(_safe_get(home_row, "PRESSURE_idx", float("nan")))
    a_p = _pct(_safe_get(away_row, "PRESSURE_idx", float("nan")))
    h_q = _pct(_safe_get(home_row, "SHOT_QUALITY_idx", float("nan")))
    a_q = _pct(_safe_get(away_row, "SHOT_QUALITY_idx", float("nan")))
    h_z = _pct(_safe_get(home_row, "CHAOS_idx", float("nan")))
    a_z = _pct(_safe_get(away_row, "CHAOS_idx", float("nan")))

    # baza: średnia z (atak jednej strony + podatność drugiej)
    base_ha = _clamp((h_s + a_c) / 2.0, 0.0, 1.0)
    base_ah = _clamp((a_s + h_c) / 2.0, 0.0, 1.0)
    base = _clamp((base_ha + base_ah) / 2.0, 0.0, 1.0)

    # pro blend: bierzemy średnie indexy zespołów
    pressure = _clamp((h_p + a_p) / 2.0, 0.0, 1.0) if (not math.isnan(h_p) and not math.isnan(a_p)) else (h_p if not math.isnan(h_p) else a_p)
    quality = _clamp((h_q + a_q) / 2.0, 0.0, 1.0) if (not math.isnan(h_q) and not math.isnan(a_q)) else (h_q if not math.isnan(h_q) else a_q)
    chaos = _clamp((h_z + a_z) / 2.0, 0.0, 1.0) if (not math.isnan(h_z) and not math.isnan(a_z)) else (h_z if not math.isnan(h_z) else a_z)

    # 1H: pressure i quality mają większe wagi, chaos mały
    blended = _blend_goal_base_with_pro(
        base=base,
        pressure=pressure,
        quality=quality,
        chaos=chaos,
        w_pressure=0.70,
        w_quality=0.55,
        w_chaos=0.15
    )

    # beton penalty (płynnie)
    pen = _beton_penalty(h_c, a_c, hard=0.30, mid=0.40)
    blended = _clamp(blended - pen, 0.0, 1.0)

    # final score (0..10)
    return round(10.0 * blended, 3)


def score_o15_2h(home_row: dict, away_row: dict) -> float:
    """
    O1.5 2H (PRO):
    - baza: P_O15_2H_% obu drużyn (to jest wprost rynek) + wspierająco S2H/C2H
    - dopalacz: CHAOS + PRESSURE (2H częściej eskaluje przy chaosie i wysokim tempie)
    - quality średnio ważna
    """

    # wprost rynek na poziomie team (0..1)
    h_p15 = _pct(_safe_get(home_row, "P_O15_2H_%", float("nan")))
    a_p15 = _pct(_safe_get(away_row, "P_O15_2H_%", float("nan")))

    # wsparcie S2H/C2H
    h_s2 = _pct(_safe_get(home_row, "S2H_%", float("nan")))
    a_s2 = _pct(_safe_get(away_row, "S2H_%", float("nan")))
    h_c2 = _pct(_safe_get(home_row, "C2H_%", float("nan")))
    a_c2 = _pct(_safe_get(away_row, "C2H_%", float("nan")))

    # pro indices
    h_p = _pct(_safe_get(home_row, "PRESSURE_idx", float("nan")))
    a_p = _pct(_safe_get(away_row, "PRESSURE_idx", float("nan")))
    h_q = _pct(_safe_get(home_row, "SHOT_QUALITY_idx", float("nan")))
    a_q = _pct(_safe_get(away_row, "SHOT_QUALITY_idx", float("nan")))
    h_z = _pct(_safe_get(home_row, "CHAOS_idx", float("nan")))
    a_z = _pct(_safe_get(away_row, "CHAOS_idx", float("nan")))

    # baza A: direct P_O15_2H (średnia)
    base_direct = None
    if not math.isnan(h_p15) and not math.isnan(a_p15):
        base_direct = _clamp((h_p15 + a_p15) / 2.0, 0.0, 1.0)
    else:
        base_direct = h_p15 if not math.isnan(h_p15) else a_p15

    if math.isnan(base_direct):
        base_direct = 0.0

    # baza B: “czy będą gole” z S2H/C2H
    base_ha = _clamp((h_s2 + a_c2) / 2.0, 0.0, 1.0)
    base_ah = _clamp((a_s2 + h_c2) / 2.0, 0.0, 1.0)
    base_support = _clamp((base_ha + base_ah) / 2.0, 0.0, 1.0)

    # final base (direct ma większą wagę, bo jest definicyjnie bliżej rynku)
    base = _clamp(0.65 * base_direct + 0.35 * base_support, 0.0, 1.0)

    pressure = _clamp((h_p + a_p) / 2.0, 0.0, 1.0) if (not math.isnan(h_p) and not math.isnan(a_p)) else (h_p if not math.isnan(h_p) else a_p)
    quality = _clamp((h_q + a_q) / 2.0, 0.0, 1.0) if (not math.isnan(h_q) and not math.isnan(a_q)) else (h_q if not math.isnan(h_q) else a_q)
    chaos = _clamp((h_z + a_z) / 2.0, 0.0, 1.0) if (not math.isnan(h_z) and not math.isnan(a_z)) else (h_z if not math.isnan(h_z) else a_z)

    # 2H: chaos i pressure mocniej
    blended = _blend_goal_base_with_pro(
        base=base,
        pressure=pressure,
        quality=quality,
        chaos=chaos,
        w_pressure=0.60,
        w_quality=0.35,
        w_chaos=0.70
    )

    # mała kara za “super beton 2H” (jeśli obie bardzo rzadko tracą w 2H)
    pen = _beton_penalty(h_c2, a_c2, hard=0.28, mid=0.38)
    blended = _clamp(blended - 0.6 * pen, 0.0, 1.0)

    return round(10.0 * blended, 3)


def score_btts(home_row: dict, away_row: dict) -> float:
    """
    BTTS (PRO):
    - twardy filtr betonu: GC_% < 35 u którejkolwiek -> skip (jak u Ciebie)
    - baza: GS_% + GC_% obu drużyn
    - dopalacz: pressure + quality (obie muszą mieć narzędzia do tworzenia sytuacji)
    - chaos: umiarkowanie
    """

    h_gs = _pct(_safe_get(home_row, "GS_%", float("nan")))
    h_gc = _pct(_safe_get(home_row, "GC_%", float("nan")))
    a_gs = _pct(_safe_get(away_row, "GS_%", float("nan")))
    a_gc = _pct(_safe_get(away_row, "GC_%", float("nan")))

    # hard skip beton (Twoja zasada)
    if (not math.isnan(h_gc) and h_gc < 0.35) or (not math.isnan(a_gc) and a_gc < 0.35):
        return -999

    # base: każda strona musi umieć strzelić i mieć podatność
    base_h = _clamp((h_gs + h_gc) / 2.0, 0.0, 1.0)
    base_a = _clamp((a_gs + a_gc) / 2.0, 0.0, 1.0)
    base = _clamp((base_h + base_a) / 2.0, 0.0, 1.0)

    h_p = _pct(_safe_get(home_row, "PRESSURE_idx", float("nan")))
    a_p = _pct(_safe_get(away_row, "PRESSURE_idx", float("nan")))
    h_q = _pct(_safe_get(home_row, "SHOT_QUALITY_idx", float("nan")))
    a_q = _pct(_safe_get(away_row, "SHOT_QUALITY_idx", float("nan")))
    h_z = _pct(_safe_get(home_row, "CHAOS_idx", float("nan")))
    a_z = _pct(_safe_get(away_row, "CHAOS_idx", float("nan")))

    pressure = _clamp((h_p + a_p) / 2.0, 0.0, 1.0) if (not math.isnan(h_p) and not math.isnan(a_p)) else (h_p if not math.isnan(h_p) else a_p)
    quality = _clamp((h_q + a_q) / 2.0, 0.0, 1.0) if (not math.isnan(h_q) and not math.isnan(a_q)) else (h_q if not math.isnan(h_q) else a_q)
    chaos = _clamp((h_z + a_z) / 2.0, 0.0, 1.0) if (not math.isnan(h_z) and not math.isnan(a_z)) else (h_z if not math.isnan(h_z) else a_z)

    blended = _blend_goal_base_with_pro(
        base=base,
        pressure=pressure,
        quality=quality,
        chaos=chaos,
        w_pressure=0.55,
        w_quality=0.55,
        w_chaos=0.35
    )

    # lekki beton penalty, jeśli obie nisko tracą (ale >35%)
    pen = _beton_penalty(h_gc, a_gc, hard=0.40, mid=0.50)
    blended = _clamp(blended - 0.45 * pen, 0.0, 1.0)

    return round(10.0 * blended, 3)
