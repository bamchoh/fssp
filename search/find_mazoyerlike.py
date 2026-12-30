"""Mazoyer 型に近い候補を探す: 1/2 波か 1/3 波があり、かつ半直線の左端が周期的でないもの。

使い方: python find_mazoyerlike.py   → 一覧を表示し、logs/half_mazoyerlike.png に先頭12個の半直線を描く
"""
import glob, os, sys
from PIL import Image, ImageDraw
import leftwedge as lw, waves as wv, division as dv

sys.stdout.reconfigure(encoding='utf-8')
files = sorted(glob.glob('logs/ex_c16_L1[24].sat*.json')) + sorted(glob.glob('logs/ex_b0_L1[24].sat*.json'))
pick = []
for f in files:
    rule = lw.load(f)
    res, reach = lw.left_wedge(rule)
    if res is None or not any(o is None for i, o, p in res):
        continue
    w, _ = wv.waves(rule)
    if any(1.8 <= r <= 2.2 or 2.7 <= r <= 3.3 for r in w):
        pick.append((f, [round(r, 2) for r in w]))
print('1/2波か1/3波があり、左端が周期的でない候補:', len(pick))
for f, w in pick:
    print('  ', f, w)

col = {0: (235, 235, 240), 1: (242, 169, 59), 2: (91, 141, 239), 3: (70, 179, 123)}
T, s, pad, cols = 200, 2, 16, 4
cw, ch = (T + 2) * s, (T + 1) * s + pad
if pick:
    n = len(pick[:12])
    rn = (n + cols - 1) // cols
    img = Image.new('RGB', (cols * (cw + 8), rn * (ch + 8)), (255, 255, 255))
    d = ImageDraw.Draw(img)
    px = img.load()
    for k, (f, w) in enumerate(pick[:12]):
        rows, _ = dv.half(lw.load(f), T)
        ox, oy = (k % cols) * (cw + 8), (k // cols) * (ch + 8)
        d.text((ox + 2, oy + 2), os.path.basename(f), fill=(0, 0, 0))
        for t in range(len(rows)):
            for i in range(1, T + 2):
                c = col.get(rows[t][i], (0, 0, 0))
                for a in range(s):
                    for b in range(s):
                        px[ox + (i - 1) * s + a, oy + pad + t * s + b] = c
    img.save('logs/half_mazoyerlike.png')
    print('saved', img.size)
