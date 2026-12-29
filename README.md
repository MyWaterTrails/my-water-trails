# Nautical chart file, New York Harbor and the Hudson to Newburgh and Beacon (v9, test)

Test branch. Never merged: it holds the chart file for the test build on `change/hudson-chart` and the scripts that made it.

- `mwt-enc-nyc-hudson-v9.pmtiles`: 60 NOAA harbor charts, 40.425 to 41.55 N, with NOAA's updates applied. Not for navigation.
- `tools/enc/make_chart.sh`: makes it from NOAA's zipped charts. `tools/cells.py` lists the charts.

The app's current chart, v8 (45 charts, to 40.95 N), is unchanged and stays where it is.
