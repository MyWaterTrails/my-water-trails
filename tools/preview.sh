#!/bin/bash
# preview.sh <built index.html>: the test page. With ?hudson in its address it opens at Bear Mountain in the Nautical Chart; the app itself has no such step.
python3 - "$1" <<'P'
import sys
s = open(sys.argv[1]).read(); i = s.rindex('</body>')
s = s[:i] + """<script>if(location.search==='?hudson'){const t=setInterval(()=>{const w=window.__mwt,m=w&&w.getMap&&w.getMap();if(!m||!m.getLayer('sup'))return;clearInterval(t);w.set({base:'chart'});m.easeTo({center:[-73.982,41.318],zoom:13.2,duration:400},{originalEvent:{}})},300)}</script>""" + s[i:]
s = s.replace('<head>', "<head><script>if(location.search==='?hudson')try{localStorage.setItem('mwt14-intro','1')}catch(e){}</script>", 1)
open('preview/index.html', 'w').write(s)
P
