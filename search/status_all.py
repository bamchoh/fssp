"""長時間の germ 反証の進み具合を表示する。  使い方: python search/status.py"""
import glob, json, os, re, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8")

here = os.path.dirname(os.path.abspath(__file__))
logs = os.path.join(here, 'logs')
runs = {
    'c15_g569_L15.log': ('germ 5,6,9 / 長さ2-15 / CaDiCaL 1.9.5', [5, 6, 9]),
    'c15_g8_L17.log': ('germ 8 / 長さ2-17 / CaDiCaL 1.9.5', [8]),
}
for f in sorted(glob.glob(os.path.join(logs, 'pf_g*_L*_*.log'))):
    m = re.match(r'pf_g(\d+)_L(\d+)_(\w+)\.log', os.path.basename(f))
    runs[os.path.basename(f)] = (f'germ {m[1]} / 長さ2-{m[2]} / {m[3]}', [int(m[1])])

STOPPED = {'pf_g5_L15_glucose4.log', 'pf_g5_L15_maplechrono.log'}
decided = {}
for name, (desc, germs) in runs.items():
    path = os.path.join(logs, name)
    if not os.path.exists(path):
        continue
    started = os.path.getctime(path)
    hours = (time.time() - started) / 3600
    text = open(path, encoding='utf-8', errors='replace').read()
    res = re.findall(r'germ (\d+): (\S+) ([\d.]+)s', text)
    done = ', '.join(f'germ {germs[int(j)]}: {r}（{float(s)/3600:.1f}時間）' for j, r, s in res)
    if not done and name in STOPPED:
        done = '（停止済み: 同じ germ が他のソルバーで決着）'
    elif not done:
        done = '（停止済み 2026-11-25: 新しい符号化に切り替え）'
    print(f'{desc:40s} 開始から {hours:5.1f} 時間  {done or "計算中"}')
    for j, r, s in res:
        decided[germs[int(j)]] = r

print()
decided[8] = '反証済み（左端の補題、長さ2310）'
for g in (5, 6, 9, 8):
    print(f'germ {g}: {decided.get(g, "旧方式では未決着（新方式で計算中）")}')
out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq python.exe'], capture_output=True, text=True, errors='replace').stdout
print(f'\nPython プロセス数: {out.count("python.exe")}')
sat = glob.glob(os.path.join(logs, 'c15_*.sat*.json')) + glob.glob(os.path.join(logs, 'pf_*.sat*.json'))
if sat:
    print('見つかったルール:', *sat, sep='\n  ')

# 新しい符号化（germsat.py）と分割方式（cubesolve.py）の実行
print('\n--- 新方式 ---')
bench = os.path.join(logs, 'bench_new_L15.log')
if os.path.exists(bench):
    text = open(bench, encoding='utf-8', errors='replace').read()
    res = {int(j): (r, float(s)) for j, r, s in re.findall(r'germ (\d+): (\S+) ([\d.]+)s', text)}
    hours = (time.time() - os.path.getctime(bench)) / 3600
    items = ', '.join(f'germ {j}: {res[j][0]}（{res[j][1]/60:.1f}分）' for j in sorted(res))
    left = [j for j in (0, 1, 2, 3, 4, 5, 7, 8) if j not in res]
    print(f'新しい符号化・1本ずつ（長さ2-15、開始から {hours:.1f} 時間）: {items}')
    if left:
        print(f'  計算中: germ {", ".join(map(str, left))}')
for name, desc in (('new_g69_L15.log', 'germ 6,9 長さ2-15'), ('new_g8_L17.log', 'germ 8 長さ2-17')):
    f = os.path.join(logs, name)
    if os.path.exists(f):
        text = open(f, encoding='utf-8', errors='replace').read()
        res = ', '.join(f'germ {j}: {r}（{float(s)/3600:.1f}時間）' for j, r, s in re.findall(r'germ (\d+): (\S+) ([\d.]+)s', text))
        hours = (time.time() - os.path.getctime(f)) / 3600
        if not res and 'g8' in name:
            res = '停止済み（germ 8 は左端の補題で反証できたため）'
        print(f'新しい符号化・1本ずつ {desc}（開始から {hours:.1f} 時間）: {res or "計算中"}')
for f in sorted(glob.glob(os.path.join(logs, 'cube_g*_L*.log'))):
    m = re.match(r'cube_g(\d+)_L(\d+)\.log', os.path.basename(f))
    text = open(f, encoding='utf-8', errors='replace').read().strip().splitlines()
    hours = (time.time() - os.path.getctime(f)) / 3600
    lastline = text[-1] if text else ''
    print(f'分割方式 germ {m[1]} 長さ2-{m[2]}（開始から {hours:.1f} 時間）: {lastline.strip()}')

# 絞り込み（pipeline.py）: 複雑度16以下の germ を長さ 2..12 → 14 → 16 → 17
pl = os.path.join(logs, 'pipeline_c16.log')
if os.path.exists(pl):
    print('\n--- 絞り込み（複雑度16以下の germ 113個、長さ 2-12 → 2-14 → 2-16 → 2-17）---')
    for L in (12, 14, 16, 17):
        f = os.path.join(logs, f'ex_c16_L{L}.jsonl')
        if os.path.exists(f):
            rows = [json.loads(l) for l in open(f, encoding='utf-8') if l.strip()]
            sat = sum(r['result'] == 'SAT' for r in rows)
            print(f'長さ2-{L}: 完了 {len(rows)} 個（同期する完成形あり {sat}、反証 {len(rows)-sat}）')
    stars = [l.strip() for l in open(pl, encoding='utf-8', errors='replace') if '★' in l]
    for s in stars:
        print(s)
    lines = [l.strip() for l in open(pl, encoding='utf-8', errors='replace') if l.startswith('[')]
    if lines:
        print('最新の段階:', lines[-1])

# B を出さない germ（複雑度17・18）の絞り込み
pl = os.path.join(logs, 'pipeline_b0.log')
if os.path.exists(pl):
    print()
    print('--- 絞り込み（半直線で B を出さない germ、複雑度17・18の56,057個、長さ 2-10 → 12 → 14 → 16 → 17）---')
    for L in (10, 12, 14, 16, 17):
        f = os.path.join(logs, f'ex_b0_L{L}.jsonl')
        if os.path.exists(f):
            rows = [json.loads(l) for l in open(f, encoding='utf-8') if l.strip()]
            sat = sum(r['result'] == 'SAT' for r in rows)
            print(f'長さ2-{L}: 完了 {len(rows)} 個（同期する完成形あり {sat}、反証 {len(rows)-sat}）')
    for s in [l.strip() for l in open(pl, encoding='utf-8', errors='replace') if '★' in l]:
        print(s)

# Kissat（WSL）での germ 6・9・8
ks = sorted(glob.glob(os.path.join(logs, 'kissat_g*_L*.log')))
if ks:
    print()
    print('--- Kissat 4.0.4（WSL）---')
    for f in ks:
        m = re.match(r'kissat_g(\d+)_L(\d+)\.log', os.path.basename(f))
        text = open(f, encoding='utf-8', errors='replace').read()
        hours = (time.time() - os.path.getctime(f)) / 3600
        if 'UNSATISFIABLE' in text:
            res = '解なし（反証）'
        elif 'SATISFIABLE' in text:
            res = '解あり'
        elif 'stopped' in text:
            res = '停止済み（germ 8 は左端の補題で反証できたため）'
        else:
            res = '計算中'
        print(f'germ {m[1]} 長さ2-{m[2]}（開始から {hours:.1f} 時間）: {res}')

# Kissat: 軽い条件（長いラインの反射後の数行）を足した版
ks = sorted(glob.glob(os.path.join(logs, 'kissat_g*_e*.log')))
if ks:
    print()
    print('--- Kissat ＋ 長いラインの反射後の条件（e12: 全体2-12＋長さ13-60の12行、e13: 全体2-13＋長さ14-100の20行）---')
    for f in ks:
        m = re.match(r'kissat_g(\d+)_(e\d+)\.log', os.path.basename(f))
        text = open(f, encoding='utf-8', errors='replace').read()
        hours = (time.time() - os.path.getctime(f)) / 3600
        if 'UNSATISFIABLE' in text:
            res = '解なし（反証）'
        elif 'SATISFIABLE' in text:
            res = '解あり（この条件では反証できない）'
        else:
            res = '計算中'
        print(f'germ {m[1]} {m[2]}（開始から {hours:.1f} 時間）: {res}')
