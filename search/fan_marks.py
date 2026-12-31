"""既知の扇の印を1つ以上（例: マゾエールの扇の G と Q の位置）課した半直線が、5状態で作れるかを SAT で1回解く。

長さ 3..L の同期、反斜線 2M までの半直線、印の条件（セル w 以降）を課す。写しは仮定しない。
使い方: python fan_marks.py 扇:印[,扇:印...] w L M 秒 pump|nopump SOLVER（kissat または cadical の実行ファイル）
例: python fan_marks.py mazoyer:G,mazoyerQ:Q 20 6 80 120 nopump kissat
    python fan_marks.py mazoyer:G-B 30 6 60 120 nopump kissat      （-B: セル w 以降で B を使わない）
"""
import os, subprocess, sys, tempfile, time
from selfcopy_free import Enc, PFUN

fans, w, L, M, T, pump, solver = sys.argv[1:8]
w, L, M = int(w), int(L), int(M)
e = Enc(4, PFUN['half'], 3, 10 ** 9, L, M, chain=False, sym='-' not in fans, first=3, pump=pump == 'pump')
for f in fans.split(','):
    name, marks = f.split(':')
    e.fan(name, w, marks)
fd, p = tempfile.mkstemp(suffix='.cnf')
os.close(fd)
e.write(p)
t = time.time()
opt = ['-n', '-t', T] if 'cadical' in os.path.basename(solver) else ['-q', '-n', f'--time={T}']
r = subprocess.run([solver, *opt, p], capture_output=True, text=True).returncode
os.remove(p)
print(fans, f'w={w} L={L} M={M} {pump}', {10: 'SAT', 20: 'UNSAT', 0: '未決'}.get(r, f'エラー {r}'), f'{time.time() - t:.1f}s', flush=True)
