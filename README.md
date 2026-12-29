# Nautical chart file: New York Harbor, the Hudson to Newburgh and Beacon, Long Island Sound to Stamford (v10, test)

Test branch. Never merged: it holds the chart file for the test build on `change/hudson-chart` and the scripts that made it.

- `mwt-enc-nyc-hudson-sound-v10.pmtiles`: 75 NOAA harbor charts with NOAA's updates applied. It adds western Long Island Sound, to Stamford and Oyster Bay (73.425 W). Not for navigation.
- `mwt-enc-nyc-hudson-v9.pmtiles`: the version before it, 60 NOAA harbor charts, 40.425 to 41.55 N, with NOAA's updates applied. Not for navigation.
- `tools/enc/make_chart.sh`: makes it from NOAA's zipped charts. `tools/cells.py` lists the charts.

The app's current chart, v8 (45 charts, to 40.95 N), is unchanged and stays where it is.


Try-out photos in tools/sat_tiles: contains modified Copernicus Sentinel data 2024.

# Even photo for Satellite (v1, test)

- `mwt-even-photo-nyc-hudson-sound-v1.pmtiles`: one cloud-free Sentinel-2 photo of September 3, 2024, zoom 10 to 13, from north of Beacon to the ocean south of Sandy Hook to Bridgeport. At zoom 14 it holds only what lies over the federal aerial photos up close: the blue-tinted square near Stamford, open water, and a soft edge around the gaps. Contains modified Copernicus Sentinel data 2024.
- `tools/photo/fetch.py`, `land.py`, then `build.py <file> 72`: make it from the open copy of the photo. Used by the test build on `change/satellite-photo`.
