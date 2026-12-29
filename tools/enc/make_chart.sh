#!/bin/bash
# The whole chart file from NOAA's zipped charts. Every update file (.001, .002 ...) sits beside its base chart, so GDAL applies NOAA's
# corrections: chart v8 was built from the base files alone and lacks them.
# Usage: make_chart.sh <folder with the .zip charts> <work folder> <output.pmtiles> chart names...
set -e
Z=$1; W=$2; O=$3; shift 3; T=$(cd "$(dirname "$0")" && pwd); mkdir -p "$W/cells"
for c in "$@"; do unzip -q -o -j "$Z/$c.zip" "*$c.0*" -d "$W/cells"; done
python3 "$T/convert.py" "$W/cells" "$W" > "$W/convert.log"
"${PY:-python3}" "$T/labels.py" "$W" "$W/LABELS.geojson"; python3 "$T/buoy_numbers.py" "$W"; python3 "$T/light_text.py" "$W"; python3 "$T/zones.py" "$W"
bash "$T/build_pmtiles.sh" "$W" "$O"
