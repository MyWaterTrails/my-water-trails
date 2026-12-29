#!/bin/bash
# preview.sh <built index.html>: the test page. With ?hudson or ?sound in its address it opens at Bear Mountain or off Greenwich in the Nautical Chart; the app itself has no such step.
python3 - "$1" <<'P'
import sys
s = open(sys.argv[1]).read(); i = s.rindex('</body>')
s = s[:i] + """<script>if(/^\\?(hudson|sound)$/.test(location.search)){const t=setInterval(()=>{const w=window.__mwt,m=w&&w.getMap&&w.getMap();if(!m||!m.getLayer('sup'))return;clearInterval(t);w.set({base:'chart'});m.easeTo({center:location.search==='?sound'?[-73.612,40.992]:[-73.982,41.318],zoom:location.search==='?sound'?12.6:13.2,duration:400},{originalEvent:{}})},300)}</script>""" + s[i:]
s = s.replace('<head>', "<head><script>if(/^\\?(hudson|sound)$/.test(location.search))try{localStorage.setItem('mwt14-intro','1')}catch(e){}</script>", 1)
open('preview/index.html', 'w').write(s)
P
