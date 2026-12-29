"""Prints the first pictures of a start, small, into the log."""
import base64, glob, io, subprocess, sys
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'pillow'])
from PIL import Image
fs = sorted(glob.glob('tests/out/arrows/first-*.jpg'))[:28]
W = 196; o = Image.new('RGB', (W * 14, 425 * 2))
for i, f in enumerate(fs): o.paste(Image.open(f).resize((W, 425)), ((i % 14) * W, (i // 14) * 425))
b = io.BytesIO(); o.save(b, 'JPEG', quality=70); d = base64.b64encode(b.getvalue()).decode(); print('PICTURE strip', len(d))
for i in range(0, len(d), 4000): print('P|' + d[i:i + 4000])
