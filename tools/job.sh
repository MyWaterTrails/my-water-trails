mkdir -p out/cells; cd out
curl -sS --retry 3 -o /dev/null https://charts.noaa.gov/ENCs/US5NYCOG.zip -w '%{http_code}\n'
python ../tools/cells.py 41.625 -q | xargs -P 6 -I{} sh -c 'curl -sS --fail -L --retry 3 -o cells/{}.zip https://charts.noaa.gov/ENCs/{}.zip || echo MISSING {}'
ls cells | wc -l; du -sh cells
E=https://encdirect.noaa.gov/arcgis/rest/services/encdirect
curl -sS -m 60 "$E?f=json"; echo; curl -sS -m 60 "$E/enc_harbour/MapServer?f=json" | python -c "import json,sys; [print(l['id'],l['name']) for l in json.load(sys.stdin).get('layers',[]) if any(k in l['name'].lower() for k in ('sound','depth','dredged','land_area','unsurv','coverage'))]"
curl -sS -m 60 "https://tiles.openfreemap.org/planet"  | head -c 600; echo
curl -sS -m 60 "https://gis.charttools.noaa.gov/arcgis/rest/services/MCS/NOAAChartDisplay/MapServer/exts/MaritimeChartService/WMSServer?service=WMS&request=GetCapabilities" | head -c 1500
exit 0
