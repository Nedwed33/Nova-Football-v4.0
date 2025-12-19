# config.py

# historia (wyniki)
INPUT_XLSX = r"data\Football_Data_Pro.xlsx"

# terminarz (fixtures)
FIXTURES_XLSX = r"data\Terminarz.xlsx"

# parametry
LAST_N = 10
WEIGHT_OLD = 1.0
WEIGHT_LAST3 = 1.5

PPG_WEIGHT = 0.7
GD_WEIGHT = 0.3
GD_CLAMP_MIN = -2.0
GD_CLAMP_MAX = 2.0

# outputy (osobne pliki)
OUT_FORM_XLSX = r"output\FORM.xlsx"
OUT_MARKETS_XLSX = r"output\MARKETS.xlsx"
OUT_FIXTURES_XLSX = r"output\FIXTURES.xlsx"
