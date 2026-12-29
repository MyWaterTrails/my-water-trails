"""NOAA's list of electronic charts: every harbor-scale chart (US5) and approach chart (US4) that touches a wide box, with its
edition, date, size on NOAA's server and outline."""
import json, re, sys, urllib.request, xml.etree.ElementTree as E
raw = open(sys.argv[1], 'rb').read(); W, S, X, N = -75.0, 39.9, -71.5, 43.2
root = E.fromstring(raw); out = []
strip = lambda t: t.split('}')[-1]
for c in root.iter():
    if strip(c.tag) != 'cell': continue
    d = {strip(k.tag): (k.text or '').strip() for k in c if len(k) == 0}
    if not d.get('name', '').startswith(('US4', 'US5', 'US6')): continue
    pts = [(float(v.find('./{*}long').text), float(v.find('./{*}lat').text)) for v in c.iter() if strip(v.tag) == 'vertex']
    if not pts: continue
    b = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
    if b[2] < W or b[0] > X or b[3] < S or b[1] > N: continue
    out.append({**d, 'box': b})
json.dump(out, open(sys.argv[2], 'w'), indent=0); print(len(out), 'charts'); print(out[0] if out else raw[:800])
