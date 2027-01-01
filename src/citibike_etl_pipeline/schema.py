"""Raw CSV input schema contract for NYC Citi Bike trip files.

Kept in its own small file so extract.py, tests, and notebooks all share one
Single Source of Truth when reading raw CSVs.
"""

import polars as pl

# Explicit types passed to pl.scan_csv() so Polars never guesses types wrongly:
# - ride_id: String prevents 64-bit integer overflow and handles legacy hex IDs.
# - station IDs: String preserves trailing zeros ('6233.10') and NJ IDs ('JC003', 'HB612').
# - timestamps: String here so transform.py parses them explicitly and catches bad dates.
# - coordinates: Float64 for NYC/NJ latitude and longitude values.
RAW_SCHEMA: dict[str, pl.DataType] = {
    "ride_id": pl.String,
    "rideable_type": pl.String,
    "started_at": pl.String,
    "ended_at": pl.String,
    "start_station_name": pl.String,
    "start_station_id": pl.String,
    "end_station_name": pl.String,
    "end_station_id": pl.String,
    "start_lat": pl.Float64,
    "start_lng": pl.Float64,
    "end_lat": pl.Float64,
    "end_lng": pl.Float64,
    "member_casual": pl.String,
}
