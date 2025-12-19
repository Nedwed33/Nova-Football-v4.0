# ui.py
import os
import sys
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
import pandas as pd

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(PROJECT_DIR, "output")
REPORT_XLSX = os.path.join(OUT_DIR, "WEEKEND_REPORT.xlsx")


def run_script(script_name: str, log: tk.Text) -> bool:
    py = sys.executable
    log.insert(tk.END, f">>> Running {script_name}\n")
    log.see(tk.END)

    r = subprocess.run(
        [py, script_name],
        cwd=PROJECT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    log.insert(tk.END, r.stdout + "\n")
    log.see(tk.END)

    if r.returncode != 0:
        messagebox.showerror("Error", f"{script_name} failed. Check log.")
        return False
    return True


def auto_generate_reports(log: tk.Text) -> bool:
    # 1) policz FORM/MARKETS/FIXTURES (twoje main.py)
    if not run_script("main.py", log):
        return False
    # 2) zbuduj WEEKEND_REPORT.xlsx
    if not run_script("build_weekend_report.py", log):
        return False
    return True


def safe_str(v) -> str:
    try:
        if pd.isna(v):
            return ""
    except Exception:
        pass
    return str(v)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("NovaFootball — Weekend Recommendations")
        self.geometry("1550x900")
        self.minsize(1200, 720)

        style = ttk.Style(self)
        for theme in ("vista", "clam"):
            try:
                style.theme_use(theme)
                break
            except Exception:
                pass
        self.option_add("*Font", ("Segoe UI", 10))

        self.excel = None
        self.sheet_names = []
        self.leagues = []

        self.df_loaded = pd.DataFrame()
        self.df_view = pd.DataFrame()
        self.sort_state = {}

        # UI labels -> internal codes used in sheet names
        self.market_map = {
            "1st Half – Over 0.5 Goals": "O05_1H",
            "2nd Half – Over 1.5 Goals": "O15_2H",
            "Both Teams To Score": "BTTS",
        }

        # Friendly column names (UI only)
        self.pretty_headers = {
            "league": "League",
            "date": "Match Date",
            "home": "Home Team",
            "away": "Away Team",
            "RECOMMENDATION": "Recommendation",
            "prob_%": "Probability (%)",
            "score": "Signal Strength",
            "note": "Comment",

            # Details / Advanced
            "home_S1H_%": "Home team scores 1H (%)",
            "home_C1H_%": "Home team concedes 1H (%)",
            "away_S1H_%": "Away team scores 1H (%)",
            "away_C1H_%": "Away team concedes 1H (%)",

            "home_S2H_%": "Home team scores 2H (%)",
            "home_C2H_%": "Home team concedes 2H (%)",
            "away_S2H_%": "Away team scores 2H (%)",
            "away_C2H_%": "Away team concedes 2H (%)",

            "home_GS_%": "Home scored FT (%)",
            "home_GC_%": "Home conceded FT (%)",
            "away_GS_%": "Away scored FT (%)",
            "away_GC_%": "Away conceded FT (%)",
        }

        # ---------------------------
        # Top header
        # ---------------------------
        header = ttk.Frame(self, padding=(14, 12))
        header.pack(fill="x")

        ttk.Label(header, text="NovaFootball", font=("Segoe UI", 16, "bold")).pack(side="left")
        self.sub_title = ttk.Label(header, text="Weekend report • Simple view", font=("Segoe UI", 10))
        self.sub_title.pack(side="left", padx=(14, 0))

        self.status_right = ttk.Label(header, text="Initializing...", font=("Segoe UI", 10))
        self.status_right.pack(side="right")

        # ---------------------------
        # Main layout: Left controls + Right table/log
        # ---------------------------
        main = ttk.Frame(self, padding=(12, 0, 12, 12))
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main, padding=(0, 10, 12, 10))
        left.pack(side="left", fill="y")

        right = ttk.Frame(main, padding=(0, 10, 0, 10))
        right.pack(side="right", fill="both", expand=True)

        # ---------------------------
        # Left: Selection
        # ---------------------------
        card_sel = ttk.Labelframe(left, text="Selection", padding=12)
        card_sel.pack(fill="x")

        ttk.Label(card_sel, text="Market").pack(anchor="w")
        self.market_label_var = tk.StringVar(value="2nd Half – Over 1.5 Goals")
        self.market_cb = ttk.Combobox(
            card_sel,
            textvariable=self.market_label_var,
            values=list(self.market_map.keys()),
            state="readonly",
            width=30,
        )
        self.market_cb.pack(fill="x", pady=(4, 10))

        ttk.Label(card_sel, text="View (ALL leagues only)").pack(anchor="w")
        self.view_var = tk.StringVar(value="TOP10")
        self.view_cb = ttk.Combobox(
            card_sel,
            textvariable=self.view_var,
            values=["TOP5", "TOP10", "GLOBAL"],
            state="readonly",
            width=30,
        )
        self.view_cb.pack(fill="x", pady=(4, 10))

        ttk.Label(card_sel, text="League").pack(anchor="w")
        self.league_var = tk.StringVar(value="ALL")
        self.league_cb = ttk.Combobox(card_sel, textvariable=self.league_var, values=["ALL"], state="readonly", width=30)
        self.league_cb.pack(fill="x", pady=(4, 0))

        # ---------------------------
        # Left: View mode (Simple/Advanced)
        # ---------------------------
        card_mode = ttk.Labelframe(left, text="View mode", padding=12)
        card_mode.pack(fill="x", pady=(12, 0))

        self.mode_var = tk.StringVar(value="SIMPLE")
        ttk.Radiobutton(card_mode, text="Simple (recommended)", value="SIMPLE", variable=self.mode_var,
                        command=self.apply_filters).pack(anchor="w")
        ttk.Radiobutton(card_mode, text="Advanced (details)", value="ADVANCED", variable=self.mode_var,
                        command=self.apply_filters).pack(anchor="w")

        # ---------------------------
        # Left: Search
        # ---------------------------
        card_search = ttk.Labelframe(left, text="Search", padding=12)
        card_search.pack(fill="x", pady=(12, 0))

        ttk.Label(card_search, text="Search (league / home / away)").pack(anchor="w")
        self.search_var = tk.StringVar(value="")
        self.search_entry = ttk.Entry(card_search, textvariable=self.search_var)
        self.search_entry.pack(fill="x", pady=(6, 8))

        btnS = ttk.Frame(card_search)
        btnS.pack(fill="x")
        ttk.Button(btnS, text="Clear", command=self.clear_search).pack(side="left", fill="x", expand=True)
        ttk.Button(btnS, text="Apply", command=self.apply_filters).pack(side="left", fill="x", expand=True, padx=(8, 0))

        # ---------------------------
        # Left: Recommendation filter
        # ---------------------------
        card_reco = ttk.Labelframe(left, text="Recommendation filter", padding=12)
        card_reco.pack(fill="x", pady=(12, 0))

        self.f_strong = tk.BooleanVar(value=True)
        self.f_ok = tk.BooleanVar(value=True)
        self.f_watch = tk.BooleanVar(value=True)
        self.f_skip = tk.BooleanVar(value=False)

        ttk.Checkbutton(card_reco, text="STRONG", variable=self.f_strong, command=self.apply_filters).pack(anchor="w")
        ttk.Checkbutton(card_reco, text="OK", variable=self.f_ok, command=self.apply_filters).pack(anchor="w")
        ttk.Checkbutton(card_reco, text="WATCH", variable=self.f_watch, command=self.apply_filters).pack(anchor="w")
        ttk.Checkbutton(card_reco, text="SKIP", variable=self.f_skip, command=self.apply_filters).pack(anchor="w")

        btns = ttk.Frame(card_reco)
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="PICKS (STRONG + OK)", command=self.set_picks_filter).pack(fill="x", pady=(0, 6))
        ttk.Button(btns, text="Show all", command=self.set_all_recos).pack(fill="x")

        # ---------------------------
        # Left: Actions
        # ---------------------------
        card_actions = ttk.Labelframe(left, text="Actions", padding=12)
        card_actions.pack(fill="x", pady=(12, 0))

        ttk.Button(card_actions, text="Refresh (recalc)", command=self.refresh_all).pack(fill="x")
        ttk.Button(card_actions, text="Reload report only", command=self.reload_only).pack(fill="x", pady=(8, 0))

        # ---------------------------
        # Left: Legend
        # ---------------------------
        card_legend = ttk.Labelframe(left, text="How to read", padding=12)
        card_legend.pack(fill="x", pady=(12, 0))

        self.legend_var = tk.StringVar(value=self.build_legend_text())
        ttk.Label(card_legend, textvariable=self.legend_var, wraplength=360, justify="left").pack(fill="x")

        # ---------------------------
        # Right: Table
        # ---------------------------
        table_card = ttk.Labelframe(right, text="Results (click a column to sort)", padding=10)
        table_card.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(table_card, show="headings")
        self.tree.pack(side="left", fill="both", expand=True)

        yscroll = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
        yscroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=yscroll.set)

        self.status_bar = ttk.Label(right, text="Ready.", anchor="w")
        self.status_bar.pack(fill="x", pady=(8, 0))

        # ---------------------------
        # Right: Log
        # ---------------------------
        log_card = ttk.Labelframe(right, text="Log", padding=10)
        log_card.pack(fill="x", pady=(10, 0))

        self.log = tk.Text(log_card, height=8, wrap="word")
        self.log.pack(fill="x")
        self.log.insert(tk.END, "UI started.\nAuto-generating reports...\n")

        # Events
        self.market_cb.bind("<<ComboboxSelected>>", lambda e: self.on_market_change())
        self.view_cb.bind("<<ComboboxSelected>>", lambda e: self.show_table())
        self.league_cb.bind("<<ComboboxSelected>>", lambda e: self.show_table())
        self.search_entry.bind("<KeyRelease>", lambda e: self.apply_filters())

        self.after(300, self.auto_start)

    # ---------------------------
    # Text / legend
    # ---------------------------
    def build_legend_text(self) -> str:
        market = self.market_label_var.get().strip()
        base = (
            "Probability (%) = estimated chance for the selected market.\n"
            "Recommendation:\n"
            "  STRONG = best picks\n"
            "  OK = playable\n"
            "  WATCH = borderline\n"
            "  SKIP = missing data / avoid\n\n"
            "Signal Strength (1–5):\n"
            "  5 = VERY STRONG\n"
            "  4 = STRONG\n"
            "  3 = OK\n"
            "  2 = WEAK\n"
            "  1 = VERY WEAK\n"
        )
        if market == "1st Half – Over 0.5 Goals":
            return base + "\nMarket: at least 1 goal in the 1st half."
        if market == "2nd Half – Over 1.5 Goals":
            return base + "\nMarket: at least 2 goals in the 2nd half."
        if market == "Both Teams To Score":
            return base + "\nMarket: both teams score (full time)."
        return base

    def on_market_change(self):
        self.legend_var.set(self.build_legend_text())
        self.show_table()

    # ---------------------------
    # Filters buttons
    # ---------------------------
    def set_picks_filter(self):
        self.f_strong.set(True)
        self.f_ok.set(True)
        self.f_watch.set(False)
        self.f_skip.set(False)
        self.apply_filters()

    def set_all_recos(self):
        self.f_strong.set(True)
        self.f_ok.set(True)
        self.f_watch.set(True)
        self.f_skip.set(True)
        self.apply_filters()

    def clear_search(self):
        self.search_var.set("")
        self.apply_filters()

    # ---------------------------
    # Load report
    # ---------------------------
    def load_report(self) -> bool:
        if not os.path.exists(REPORT_XLSX):
            messagebox.showerror("Error", "Missing output/WEEKEND_REPORT.xlsx")
            return False

        self.excel = pd.ExcelFile(REPORT_XLSX)
        self.sheet_names = self.excel.sheet_names
        self.leagues = self.detect_leagues_from_sheets(self.sheet_names)

        values = ["ALL"] + self.leagues
        self.league_cb["values"] = values
        if self.league_var.get() not in values:
            self.league_var.set("ALL")

        return True

    @staticmethod
    def detect_leagues_from_sheets(sheet_names):
        leagues = set()
        suffixes = ("_O05_1H", "_O15_2H", "_BTTS")
        for s in sheet_names:
            for suf in suffixes:
                if s.endswith(suf) and len(s) > len(suf):
                    leagues.add(s[:-len(suf)])
        return sorted(leagues)

    # ---------------------------
    # Run scripts
    # ---------------------------
    def auto_start(self):
        self.status_right.config(text="Working…")
        ok = auto_generate_reports(self.log)
        if ok and self.load_report():
            self.show_table()
        self.status_right.config(text="Ready")

    def refresh_all(self):
        self.status_right.config(text="Working…")
        self.log.insert(tk.END, "\n>>> Refresh (recalc)\n")
        self.log.see(tk.END)
        ok = auto_generate_reports(self.log)
        if ok and self.load_report():
            self.show_table()
        self.status_right.config(text="Ready")

    def reload_only(self):
        self.log.insert(tk.END, "\n>>> Reload report only\n")
        self.log.see(tk.END)
        if self.load_report():
            self.show_table()

    # ---------------------------
    # Sheet selection
    # ---------------------------
    def selected_market_code(self) -> str:
        label = self.market_label_var.get().strip()
        return self.market_map.get(label, "O15_2H")

    def sheet_name(self) -> str:
        m = self.selected_market_code()
        v = self.view_var.get().strip()
        lg = self.league_var.get().strip()

        # League selected -> full league list
        if lg != "ALL" and lg != "":
            return f"{lg}_{m}"

        # ALL leagues -> TOP / GLOBAL
        if v == "TOP5":
            return f"TOP5_{m}"
        if v == "TOP10":
            return f"TOP10_{m}"
        if v == "GLOBAL":
            return f"GLOBAL_{m}"
        return ""

    # ---------------------------
    # Data load -> render
    # ---------------------------
    def show_table(self):
        if self.excel is None:
            return

        sheet = self.sheet_name()
        if not sheet:
            self.render_info("No sheet selected.")
            return

        if sheet not in self.sheet_names:
            self.render_info(f"Missing sheet in report: {sheet}")
            return

        try:
            df = pd.read_excel(REPORT_XLSX, sheet_name=sheet)
        except Exception as e:
            messagebox.showerror("Error", f"Cannot read sheet:\n{e}")
            return

        # Parse types
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
        if "prob_%" in df.columns:
            df["prob_%"] = pd.to_numeric(df["prob_%"], errors="coerce")
        if "score" in df.columns:
            df["score"] = pd.to_numeric(df["score"], errors="coerce")

        self.df_loaded = df
        self.sort_state = {"prob_%": False}  # prob desc
        self.legend_var.set(self.build_legend_text())
        self.apply_filters()

    def apply_filters(self):
        if self.df_loaded is None or self.df_loaded.empty:
            self.render_info("No data.")
            return

        df = self.df_loaded.copy()

        # Recommendation filter
        if "RECOMMENDATION" in df.columns:
            allowed = set()
            if self.f_strong.get():
                allowed.add("STRONG")
            if self.f_ok.get():
                allowed.add("OK")
            if self.f_watch.get():
                allowed.add("WATCH")
            if self.f_skip.get():
                allowed.add("SKIP")
            df = df[df["RECOMMENDATION"].isin(allowed)].copy()

        # Search
        q = self.search_var.get().strip().lower()
        if q:
            cols = [c for c in ["league", "home", "away"] if c in df.columns]
            if cols:
                mask = False
                for c in cols:
                    mask = mask | df[c].astype(str).str.lower().str.contains(q, na=False)
                df = df[mask].copy()

        # Default sort: prob desc then date asc
        if "prob_%" in df.columns:
            df = df.sort_values(["prob_%", "date"], ascending=[False, True], na_position="last")
        elif "date" in df.columns:
            df = df.sort_values(["date"], ascending=[True], na_position="last")

        self.df_view = df.reset_index(drop=True)
        self.render(self.df_view)

        market = self.market_label_var.get()
        league = self.league_var.get()
        view = "FULL LEAGUE LIST" if league != "ALL" else self.view_var.get()
        mode = self.mode_var.get()
        self.sub_title.config(text=f"Weekend report • {mode.title()} view")
        self.status_bar.config(text=f"Mode: {mode} • Showing: {view} • League: {league} • Market: {market} • Rows: {len(self.df_view)}")

    # ---------------------------
    # Sorting by clicking headers
    # ---------------------------
    def sort_by_column(self, col: str):
        if self.df_view is None or self.df_view.empty:
            return
        if col not in self.df_view.columns:
            return

        asc = not self.sort_state.get(col, False)
        self.sort_state = {col: asc}

        df = self.df_view.copy()
        df = df.sort_values([col], ascending=[asc], na_position="last")
        self.df_view = df.reset_index(drop=True)
        self.render(self.df_view)

    # ---------------------------
    # Render helpers
    # ---------------------------
    def pretty(self, col: str) -> str:
        return self.pretty_headers.get(col, col)

    def render_info(self, msg: str):
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = ["info"]
        self.tree.heading("info", text="Info")
        self.tree.column("info", width=1450, anchor="w")
        self.tree.insert("", "end", values=(msg,))
        self.status_bar.config(text=msg)

    def render(self, df: pd.DataFrame):
        self.tree.delete(*self.tree.get_children())

        if df.empty:
            self.render_info("Empty after filters/search.")
            return

        mode = self.mode_var.get().strip()

        # SIMPLE = only human-readable essentials
        if mode == "SIMPLE":
            cols = [c for c in ["league", "date", "home", "away", "RECOMMENDATION", "prob_%", "score", "note"] if c in df.columns]
        else:
            # ADVANCED = essentials + extra details (if exist)
            preferred = ["league", "date", "home", "away", "RECOMMENDATION", "prob_%", "score", "note"]
            cols = [c for c in preferred if c in df.columns]
            extras = [c for c in df.columns if c not in cols][:12]
            cols = cols + extras

        self.tree["columns"] = cols

        for c in cols:
            self.tree.heading(c, text=self.pretty(c), command=lambda col=c: self.sort_by_column(col))

            # widths
            if c in ("home", "away"):
                self.tree.column(c, width=260, anchor="w")
            elif c == "league":
                self.tree.column(c, width=160, anchor="w")
            elif c == "date":
                self.tree.column(c, width=170, anchor="w")
            elif c == "RECOMMENDATION":
                self.tree.column(c, width=180, anchor="center")
            elif c == "prob_%":
                self.tree.column(c, width=140, anchor="center")
            elif c == "score":
                self.tree.column(c, width=140, anchor="center")
            elif c == "note":
                self.tree.column(c, width=260, anchor="w")
            else:
                self.tree.column(c, width=220, anchor="center")

        for _, r in df.iterrows():
            row = []
            for c in cols:
                v = r.get(c)
                if c == "date":
                    try:
                        if pd.isna(v):
                            row.append("")
                        else:
                            row.append(pd.to_datetime(v).strftime("%Y-%m-%d %H:%M"))
                    except Exception:
                        row.append(safe_str(v))
                else:
                    row.append(safe_str(v))
            self.tree.insert("", "end", values=row)


if __name__ == "__main__":
    App().mainloop()
