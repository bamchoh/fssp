"""今動いている計算の進み具合を表示する。  使い方: python D:/dev/new-fssp/search/status.py
（止めた実行も含む以前の詳しい表示は status_all.py）
"""
import glob, os, re, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8")
here = os.path.dirname(os.path.abspath(__file__))
logs = os.path.join(here, 'logs')


def read(name):
    p = os.path.join(logs, name)
    if not os.path.exists(p):
        return None, 0.0
    return open(p, encoding='utf-8', errors='replace').read(), (time.time() - os.path.getctime(p)) / 3600


def kissat_result(text):
    if text is None:
        return None
    if 'UNSATISFIABLE' in text:
        return '解なし（反証）'
    if 'SATISFIABLE' in text:
        return '解あり'
    return '計算中'


print(time.strftime('%m-%d %H:%M'), '時点')
print()
print('=== 複雑度15の germ（1,635個中 1,633個を反証済み。残りは germ 6 と 9）===')
for g in (6, 9):
    print(f'germ {g}:')
    text, h = read('new_g69_L15.log')
    m = re.search(rf'germ {g}: (\S+) ([\d.]+)s', text or '')
    res = f'{m[1]}（{float(m[2])/3600:.1f}時間で決着）' if m else '約86時間で未決のまま、11/28 15:00 に中止（cube-and-conquer に切り替え）'
    print(f'  長さ2-15の全体・CaDiCaL 1.9.5: {res}')
    print('  反射後12行・20行を足した Kissat 2本: 約45時間で未決のまま、11/28 20:00 に中止（CPU 節約）')
    print('  長さ2-15の全体・Kissat: 約60時間で未決のまま、11/29 に中止（germ の反証は本題への寄与が小さいため）')

print()
print('=== その他の実験 ===')
import glob
for fp in sorted(glob.glob(os.path.join(logs, 'fixfan*_long.log'))):
    name = os.path.basename(fp)
    text, h = read(name)
    if text is None:
        continue
    m = re.match(r'fixfan(\d+)(?:_i(\d+))?_long', name)
    steps = re.findall(r'長さ 2\.\.(\d+): .*?→ (ある|ない)', text)
    last = f'長さ 2..{steps[-1][0]} → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'扇の内側を固定（{m.group(1)}番の扇、セル{m.group(2) or 3}以降を固定）（{h:.1f} 時間経過）: 最新 = {last}')
p2 = os.path.join(logs, 'skeleton_G.jsonl')
if os.path.exists(p2):
    import json, collections
    rows = [json.loads(l) for l in open(p2, encoding='utf-8') if l.strip()]
    c = collections.Counter(d['unsat_at'] for d in rows)
    dist = ', '.join(f'長さ{k}: {v}個' for k, v in sorted((k, v) for k, v in c.items() if k is not None))
    und = sum(v for k, v in c.items() if k is None)
    print(f'波の骨組み（G の配置）を保てるかの一括試験: {len(rows)}/718 個完了。保てなくなる長さ → {dist}' + (f'、決着せず {und}個' if und else ''))

p3 = os.path.join(logs, 'skeleton_G_sample30.jsonl')
if os.path.exists(p3):
    import json, collections
    rows = [json.loads(l) for l in open(p3, encoding='utf-8') if l.strip()]
    c = collections.Counter(d['unsat_at'] for d in rows)
    dist = ', '.join(f'長さ{k}: {v}個' for k, v in sorted((k, v) for k, v in c.items() if k is not None))
    und = sum(v for k, v in c.items() if k is None)
    print(f'  └ 決着しなかった解から無作為に選んだ30個（1個1時間まで）: {len(rows)}/30 個完了。保てなくなる長さ → {dist}' + (f'、決着せず {und}個' if und else ''))

p4 = os.path.join(logs, 'wall_tri.log')
if os.path.exists(p4):
    text, h = read('wall_tri.log')
    steps = re.findall(r'長さ 2\.\.(\d+)（.*?）: (ある|ない)', text)
    last = f'長さ 2..{steps[-1][0]} → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'右端が壁の5状態ルール（Mazoyer 型）: 最新 = {last}。11/28 23:45 に中止（条件が長さ15未満で空だったため）')

p5 = os.path.join(logs, 'mirror582_n120.log')
if os.path.exists(p5):
    text, h = read('mirror582_n120.log')
    steps = re.findall(r'τ <= (\d+)）: (両立する|両立しない)', text)
    last = f'τ <= {steps[-1][0]} → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'582番の扇＋右端の左向きの扇（5状態、半直線 Q・G・A、長さ120、目標 τ=90）（{h:.1f} 時間経過）: 最新 = {last}')

import json as _json, collections as _col
for _g in ('6', '9'):
    _p = os.path.join(logs, f'conquer69_g{_g}_L15.jsonl')
    _lg = os.path.join(logs, f'conquer69_g{_g}.log')
    if os.path.exists(_p):
        _rows = [_json.loads(l) for l in open(_p, encoding='utf-8') if l.strip()]
        _c = _col.Counter(r['res'] for r in _rows)
        _last = open(_lg, encoding='utf-8').read().strip().splitlines()[-1] if os.path.exists(_lg) else ''
        print(f'germ {_g} の cube-and-conquer（長さ2-15）: 解いた cube {len(_rows)}（UNSAT {_c["UNSAT"]}、打ち切り {_c["budget"]}、SAT {_c["SAT"]}）。germ 6 の難しい cube 42個を衝突2000万で解き直したが、最初の8個がすべて約3.5時間で打ち切り。11/29 03:25 に中止')

p6 = os.path.join(logs, 'lemma_g110_n6500000.log')
if os.path.exists(p6):
    text, h = read('lemma_g110_n6500000.log')
    res = text.strip().splitlines()[-1] if text and text.strip() else 'GPU で計算中（30分〜1時間の見込み）'
    print(f'rule_len17 の germ（複雑度16の germ 110）に左端の補題を長さ650万で適用（{h:.1f} 時間経過）: {res}')

for fp in sorted(glob.glob(os.path.join(logs, 'maxlen_*.log'))):
    text, h = read(os.path.basename(fp))
    steps = re.findall(r'長さ 2\.\.(\d+): (ある|ない)', text or '')
    last = f'長さ 2..{steps[-1][0]} → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'カオス型 {os.path.basename(fp)[7:-4]} 番の germ で同期できる最大の長さ（{h:.1f} 時間経過）: 最新 = {last}')
for fp in sorted(glob.glob(os.path.join(logs, 'ratiofan3_*.log'))):
    text, h = read(os.path.basename(fp))
    steps = re.findall(r'時刻 (\d+) まで: (描ける|描けない)', text or '')
    last = f'時刻 {steps[-1][0]} まで → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'比 {os.path.basename(fp)[10:-4].replace("_","/")} の扇を Q・G・A で描けるか（{h:.1f} 時間経過）: 最新 = {last}')

for fp in sorted(glob.glob(os.path.join(logs, 'fansync*.log'))):
    text, h = read(os.path.basename(fp))
    steps = re.findall(r'長さ 2\.\.(\d+): (ある|ない)', text or '')
    last = f'長さ 2..{steps[-1][0]} → {steps[-1][1]}' if steps else 'まだ結果なし'
    print(f'{os.path.basename(fp)[7:-4]}番の扇（G の配置、半直線の内側は Q・G・A）＋同期（{h:.1f} 時間経過）: 最新 = {last}')

print()
out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe'], capture_output=True, text=True, errors='replace').stdout
print(f'Python プロセス数: {out.count("python.exe")}（この表示のぶんを含む）')
try:
    free = subprocess.run(['powershell', '-NoProfile', '-Command', '[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)'],
                          capture_output=True, text=True).stdout.strip()
    print(f'空きメモリ: 約 {int(free)/1024:.1f} GB')
except Exception:
    pass
