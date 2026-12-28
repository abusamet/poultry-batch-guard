# Automation workflow — weekly batch check

1. Export or type the week's notebook rows into `daily.csv` (one row per
   batch per day) and keep `batches.csv` current.
2. Run:
   `python -m poultry_batch_guard audit --batches batches.csv --daily daily.csv --format json --strict`
3. If the exit code is 2, a batch is CRITICAL: read its flags before any
   sale, and resolve balance mismatches against a physical bird count.
4. Send the text report (`--lang bn` for Bangla labels) to the farm owner.
5. Archive the CSVs by month so batch history stays comparable.
