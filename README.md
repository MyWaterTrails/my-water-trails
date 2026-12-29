# Nautical chart file: New York Harbor, the Hudson to Newburgh and Beacon, Long Island Sound to Stamford (v10, test)

Test branch. Never merged: it holds the chart file for the test build on `change/hudson-chart` and the scripts that made it.

- `mwt-enc-nyc-hudson-sound-v10.pmtiles`: 75 NOAA harbor charts with NOAA's updates applied. It adds western Long Island Sound, to Stamford and Oyster Bay (73.425 W). Not for navigation.
- `mwt-enc-nyc-hudson-v9.pmtiles`: the version before it, 60 NOAA harbor charts, 40.425 to 41.55 N, with NOAA's updates applied. Not for navigation.
- `tools/enc/make_chart.sh`: makes it from NOAA's zipped charts. `tools/cells.py` lists the charts.

The app's current chart, v8 (45 charts, to 40.95 N), is unchanged and stays where it is.


Try-out photos in tools/sat_tiles: contains modified Copernicus Sentinel data 2024.
