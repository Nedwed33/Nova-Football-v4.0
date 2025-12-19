# run_all.py
import subprocess
import sys


def run_step(cmd: list[str], title: str) -> None:
    print("")
    print("=" * 60)
    print(title)
    print("=" * 60)
    result = subprocess.run(cmd, text=True)
    if result.returncode != 0:
        print("")
        print("!!! STOP: krok zakończony błędem.")
        sys.exit(result.returncode)


def main():
    py = sys.executable  # używa Pythona z aktywnego venv (.venv)

    run_step([py, "main.py"], "KROK 1/2: Generowanie FORM / MARKETS / FIXTURES (main.py)")
    run_step([py, "build_weekend_report.py"], "KROK 2/2: Generowanie WEEKEND_REPORT (build_weekend_report.py)")

    print("")
    print("=== GOTOWE ===")
    print("Sprawdź folder output/ : FORM.xlsx, MARKETS.xlsx, FIXTURES.xlsx, WEEKEND_REPORT.xlsx")


if __name__ == "__main__":
    main()
