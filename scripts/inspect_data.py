import pandas as pd, pathlib, sys
d = pathlib.Path("data/vireon")
for f in sorted(d.glob("*.csv")):
    df = pd.read_csv(f)
    print(f"\n=== {f.name} {df.shape}")
    print("cols:", list(df.columns))
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 70):
        print(df.head(3).to_string())
