"""中点の出会いで、5状態では描けない部分を UNSAT コアで突き止める（mirrorfan.py の続き）。

長さ n のラインで、半直線は元の解の G 配置（セル imin 以降）を保ち --forbid の状態を使わない。反射後は τ <= TA まで G 配置を固い条件、
TA < τ <= TB の各セルの「G かどうか」の条件を、セルごとの仮定リテラルにして解く。UNSAT なら、矛盾に関わる仮定（セル）の組を
取り出して縮め（削れるものを1つずつ削る）、元の解の同期図の上に印を付けて描く。

使い方: python meetcore.py --src ../docs/ccvf/json/sol_634.json --n 60 --TA 31 --TB 33 [--png logs/meetcore_634.png]
"""
import argparse, json, sys, time
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--n', type=int, default=60)
    ap.add_argument('--TA', type=int, default=31)
    ap.add_argument('--TB', type=int, default=33)
    ap.add_argument('--imin', type=int, default=3)
    ap.add_argument('--forbid', default='B')
    ap.add_argument('--png', default=None)
    a = ap.parse_args()
    r = json.load(open(a.src, encoding='utf-8'))['rules']
    n = a.n
    rows = [['G'] + ['Q'] * (n - 1)]
    for t in range(1, 2 * n - 1):
        p = ['#'] + rows[-1] + ['#']
        rows.append([r[p[i - 1] + p[i] + p[i + 1]] for i in range(1, n + 1)])
    ss.set_states(5)
    e = ss.Enc('cadical195')
    forb = [ss.NAME.index(x) for x in a.forbid]

    def gcl(c, orig):
        if c[0] == 'const':
            return None if (c[1] == ss.G) == (orig == 'G') else []
        return [c[1][ss.G]] if orig == 'G' else [-c[1][ss.G]]

    for s in range(2, 2 * n - 1):
        for t in range(1, s):
            i = s - t
            if t + 1 < i or i > n or t > n - 1 + a.TB:
                continue
            c = e.half_cell(t, i)
            for v in forb:
                if c[0] == 'const':
                    if c[1] == v:
                        e.add([])
                else:
                    e.add([-c[1][v]])
            if i >= a.imin:
                cl = gcl(c, rows[t][i - 1])
                if cl is not None:
                    e.add(cl)
    sel = {}
    for tau in range(0, a.TB + 1):
        for k in range(0, tau + 1):
            t, i = n - 1 + tau, n - k
            if t + i <= 2 * n - 2 or i < a.imin:
                continue
            c = e.line_cell(n, t, i)
            cl = gcl(c, rows[t][i - 1])
            if cl is None:
                continue
            if tau <= a.TA:
                e.add(cl)
            else:
                e.nv += 1
                x = e.nv
                sel[x] = (tau, k, t, i)
                e.add([-x] + cl)
    st = time.time()
    ok = e.s.solve(assumptions=list(sel))
    print(f"τ <= {a.TA} を固定し、τ = {a.TA+1}..{a.TB} の {len(sel)} セルを仮定にして解く: {'両立する' if ok else '両立しない'}（{time.time()-st:.1f}秒）", flush=True)
    if ok:
        return
    core = list(e.s.get_core())
    print(f"  最初のコア: {len(core)} セル", flush=True)
    # 縮める
    i = 0
    while i < len(core):
        trial = core[:i] + core[i + 1:]
        if not e.s.solve(assumptions=trial):
            core = list(e.s.get_core())
        else:
            i += 1
    cells = sorted(sel[x] for x in core)
    print(f"  縮めたコア: {len(cells)} セル（反射からの時刻 τ、右端からの距離 κ、時刻 t、セル i、元の解の状態）:")
    for tau, k, t, i in cells:
        print(f"    τ={tau} κ={k}  (t={t}, i={i})  元の解: {rows[t][i-1]}")
    if a.png:
        from PIL import Image, ImageDraw
        pal = {'Q': (240, 240, 244), 'G': (242, 169, 59), 'A': (91, 141, 239), 'B': (70, 179, 123), 'C': (200, 90, 200), 'F': (30, 30, 30)}
        s = 7
        t0, t1 = n - 1 + max(0, a.TA - 25), n - 1 + a.TB + 6
        img = Image.new('RGB', (n * s + 10, (t1 - t0 + 1) * s + 20), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.text((4, 2), f'{a.src.split("/")[-1]} n={n}, t={t0}..{t1}; black frame = core cells', fill=(0, 0, 0))
        for t in range(t0, t1 + 1):
            for i in range(1, n + 1):
                x, y = 4 + (i - 1) * s, 16 + (t - t0) * s
                d.rectangle([x, y, x + s - 2, y + s - 2], fill=pal[rows[t][i - 1]])
        for tau, k, t, i in cells:
            x, y = 4 + (i - 1) * s, 16 + (t - t0) * s
            d.rectangle([x - 1, y - 1, x + s - 1, y + s - 1], outline=(0, 0, 0), width=2)
        y = 16 + (n - 1 + a.TA - t0) * s + s - 1
        for x in range(4, 4 + n * s, 3):
            d.point((x, y), fill=(220, 0, 0))
        img.save(a.png)
        print('図:', a.png)


if __name__ == '__main__':
    main()
