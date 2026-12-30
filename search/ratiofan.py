"""分割比 r の扇を、半直線の上で少ない状態数で描けるかを SAT で調べる（既知の解は借りない）。

比 r で分ける型の扇の k 本目の速さ: s_k = r^k / (2 − r^k)（r=1/2 で 1/3, 1/7, …、r=2/3 で 1/2, 2/7, 4/23, …）。
条件（時刻 t <= T の半直線のセル (t, i)、imin <= i <= t−1）:
  - 波 k ごとにずれ c_k ∈ [−w, w] を1つ選ぶ（SAT が選ぶ）。各時刻 t で、窓 floor(s_k t) + c_k ± h（--h）の中に G が少なくとも1つある
    （実際の解の波は幅1〜2セルで左右に揺れるため。634番では h=1 で波の位置を覆える）。
  - どの波の窓にも入らないセルは G でない。
  - 左端の imin−1 セルと先頭の front セル（i >= t − front）は自由。--forbid の状態は半直線のどこにも出さない。
  - 半直線に F は出ない（符号化で保証）。
T を --step ずつ増やし、どこで描けなくなるかを調べる。

使い方: python ratiofan.py --r 3/5 [--forbid B] [--T 200] [--step 20] [--w 2] [--imin 3]
"""
import argparse, json, math, sys, time
from fractions import Fraction
import sat_search as ss


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--r', required=True)
    ap.add_argument('--forbid', default='')
    ap.add_argument('--T', type=int, default=200)
    ap.add_argument('--step', type=int, default=20)
    ap.add_argument('--w', type=int, default=2)
    ap.add_argument('--imin', type=int, default=3)
    ap.add_argument('--h', type=int, default=1)
    ap.add_argument('--front', type=int, default=3)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()
    r = Fraction(a.r)
    speeds = []
    k = 1
    while True:
        s = r ** k / (2 - r ** k)
        if s * a.T < a.imin + a.w + 1:
            break
        speeds.append(s)
        k += 1
    print(f"r = {r}：波の速さ {', '.join(f'{float(s):.4f}' for s in speeds)}（時刻 {a.T} までに位置 {a.imin} を越える {len(speeds)} 本）"
          f"、使える状態 {''.join(x for x in 'QGAB' if x not in a.forbid)}", flush=True)
    ss.set_states(5)
    e = ss.Enc('cadical195')
    sel = {}
    for kk, s in enumerate(speeds):
        vs = [e.new_var() if hasattr(e, 'new_var') else None for _ in range(2 * a.w + 1)]
        sel[kk] = vs
    # Enc に変数を作る口がない場合に備えて、ソルバーの変数番号を直接増やす
    if any(v is None for vs in sel.values() for v in vs):
        for kk in sel:
            sel[kk] = []
            for _ in range(2 * a.w + 1):
                e.nv += 1
                sel[kk].append(e.nv)
    for vs in sel.values():
        e.add(list(vs))
        for i in range(len(vs)):
            for j in range(i + 1, len(vs)):
                e.add([-vs[i], -vs[j]])
    forb = [ss.NAME.index(x) for x in a.forbid]
    done = 0
    for T in list(range(a.step, a.T + 1, a.step)) + ([a.T] if a.T % a.step else []):
        for t in range(done + 1, T + 1):
            for i in range(1, t + 2):
                c = e.half_cell(t, i)
                for v in forb:
                    if c[0] == 'const':
                        if c[1] == v:
                            e.add([])
                    else:
                        e.add([-c[1][v]])
                if i < a.imin or i >= t - a.front:
                    continue
                # このセルを窓に含みうる (波, ずれ)
                cand = []
                for kk, sp in enumerate(speeds):
                    base = math.floor(sp * t)
                    for off in range(-a.w, a.w + 1):
                        if abs(i - (base + off)) <= a.h:
                            cand.append(sel[kk][off + a.w])
                g = None if c[0] == 'const' else c[1][ss.G]
                if c[0] == 'const':
                    if c[1] == ss.G:
                        e.add(cand)
                else:
                    e.add([-g] + cand)          # G なら、どれかの波の窓の中
            # 各波の窓に G が少なくとも1つ
            for kk, sp in enumerate(speeds):
                base = math.floor(sp * t)
                for off in range(-a.w, a.w + 1):
                    cells = [base + off + d for d in range(-a.h, a.h + 1)]
                    if min(cells) < a.imin or max(cells) >= t - a.front:
                        continue
                    lits = []
                    always = False
                    for i in cells:
                        c = e.half_cell(t, i)
                        if c[0] == 'const':
                            if c[1] == ss.G:
                                always = True
                        else:
                            lits.append(c[1][ss.G])
                    if not always:
                        e.add([-sel[kk][off + a.w]] + lits)
        done = T
        st = time.time()
        ok = e.s.solve()
        print(f"  時刻 {T} まで: {'描ける（SAT）' if ok else '描けない（UNSAT）'}（{time.time()-st:.1f}秒）", flush=True)
        if not ok:
            return
        if a.out:
            m = set(x for x in e.s.get_model() if x > 0)
            offs = {kk: [o - a.w for o, v in enumerate(vs) if v in m] for kk, vs in sel.items()}
            json.dump({'r': a.r, 'T': T, 'offsets': offs, 'rules': dict(sorted(e.model_rule().items()))}, open(a.out, 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
