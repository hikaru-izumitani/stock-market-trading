"""Sample 2: add new days to a CSV file without duplicating dates.

Used in final_project/data_store.py -> merge_prices() / update_ticker()
No keys or internet needed. Writes a small file in a temporary folder.

References (for further study):
- pandas.concat: https://pandas.pydata.org/docs/reference/api/pandas.concat.html
- DataFrame.drop_duplicates: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.drop_duplicates.html
- pandas.read_csv: https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html
- DataFrame.to_csv: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.to_csv.html
"""

import tempfile
from pathlib import Path

import pandas as pd

csv_file = Path(tempfile.gettempdir()) / "sample_prices.csv"

# Day 1: the file holds three days.
saved = pd.DataFrame({"date": ["2026-12-01", "2026-12-02", "2026-12-03"],
                      "close": [100.0, 101.0, 102.0]})
saved.to_csv(csv_file, index=False)
print("Saved file:\n", pd.read_csv(csv_file), "\n")

# Day 2: the download overlaps one old day (12-03, with a corrected price) and adds two new days.
downloaded = pd.DataFrame({"date": ["2026-12-03", "2026-12-04", "2026-12-07"],
                           "close": [102.5, 103.0, 104.0]})

old = pd.read_csv(csv_file)
combined = pd.concat([old, downloaded], ignore_index=True)
# keep="last": when a date appears twice, keep the newly downloaded row.
combined = combined.drop_duplicates(subset="date", keep="last")
combined = combined.sort_values("date").reset_index(drop=True)
combined.to_csv(csv_file, index=False)

print("After update:\n", pd.read_csv(csv_file))
print(f"\nRows: {len(old)} -> {len(combined)} (+{len(combined) - len(old)} new)")
