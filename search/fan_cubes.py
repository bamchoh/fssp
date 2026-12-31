"""既知の扇の印を持つ半直線について、1/2 型の写しを仮定した SAT を、時間切れの枝だけ分けながら Kissat で解く。

CNF は selfcopy_free.py と同じ（扇の配置、長さ 2..L の同期、長さ n0 以上の写し（幅3）、長さ M まで）。
枝は、半直線を計算して最初に出会う未定義の遷移の値（Q・G・A・B）で分ける。必ず使われる遷移なので、F の場合は考えなくてよい。
使い方: python fan_cubes.py run 扇 w 印の状態 n0 L M KISSAT workers 1件の秒 全体の秒 名前 [--first 枝の数] [--from 同期を課す最短の長さ] [--copy half|twothirds]
        python fan_cubes.py est 扇 w 印の状態 n0 L M KISSAT workers 1件の秒 全体の秒 名前
  run: 名前.jsonl に1件ずつ結果を追記し、同じ名前で再実行すると続きから始める。SAT が出たら止めずに記録する。
  est: 無作為に枝をたどり、run にかかる計算時間（1コア）を見積もる。
"""
import json, os, random, subprocess, sys, tempfile, time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from selfcopy_free import Enc, PFUN, ST

NM = 'QGAB'


def setup(fan, w, marks, n0, L, M, first=2, copy='half'):
    e = Enc(4, PFUN[copy], 3, n0, L, M, chain=False, sym='-' not in marks, first=first)
    e.fan(fan, w, marks)
    return e


def first_undefined(cube, D):
    """cube: {'GQQ': 'A', ...}。(近傍, None)、矛盾（F）は起きない。反斜線 D まで決まれば None。"""
    r = dict(cube); r['QQQ'] = 'Q'
    a, b = {}, {1: 'G'}
    for d in range(2, D + 1):
        c = {}
        for i in range((d + 1) // 2, 0, -1):
            k = ('#' if i == 1 else a.get(i - 1, 'Q')) + b.get(i, 'Q') + c.get(i + 1, 'Q')
            if k not in r:
                return k
            c[i] = r[k]
        a, b = b, c
    return None


class Job:
    def __init__(self, e, kissat):
        self.e, self.kissat, self.nv, self.nc = e, kissat, e.nv, len(e.cl)
        self.body = '\n'.join(' '.join(map(str, c)) + ' 0' for c in e.cl).encode() + b'\n'

    def __call__(self, cube, T):
        c = lambda x: 4 if x == '#' else ST[x]
        u = ''.join(f'{self.e.T[tuple(map(c, k))][ST[v]]} 0\n' for k, v in cube.items())
        fd, p = tempfile.mkstemp(suffix='.cnf')
        with os.fdopen(fd, 'wb') as f:
            f.write(f'p cnf {self.nv} {self.nc + len(cube)}\n'.encode() + self.body + u.encode())
        t = time.time()
        try:
            r = subprocess.run([self.kissat, '-q', f'--time={T}', p], capture_output=True, text=True)
        finally:
            os.remove(p)
        s = {20: 'UNSAT', 10: 'SAT', 0: 'TIMEOUT'}.get(r.returncode, f'ERROR {r.returncode}')
        rule = self.e.rule([int(x) for l in r.stdout.split('\n') if l[:1] == 'v' for x in l.split()[1:]]) if s == 'SAT' else None
        return s, time.time() - t, rule


def split(cube, D):
    k = first_undefined(cube, D)
    return None if k is None else [{**cube, k: v} for v in NM]


def main():
    mode, fan, w, marks, n0, L, M, kissat, workers, T, total, name = sys.argv[1:13]
    w, n0, L, M, workers, T, total = map(int, (w, n0, L, M, workers, T, total))
    f2 = int(sys.argv[sys.argv.index('--from') + 1]) if '--from' in sys.argv else 2
    copy = sys.argv[sys.argv.index('--copy') + 1] if '--copy' in sys.argv else 'half'
    job = Job(setup(fan, w, marks, n0, L, M, f2, copy), kissat)
    t0 = time.time()
    if mode == 'est':
        def probe(seed):
            rng, out = random.Random(seed), []
            while time.time() - t0 < total:
                cube, wt, cost, path = {}, 1.0, 0.0, []
                while time.time() - t0 < total * 1.5:
                    if len(cube) >= 8:
                        s, t, _ = job(cube, T)
                        cost += wt * t; path.append((len(cube), s, round(t)))
                        if s != 'TIMEOUT':
                            break
                    ks = split(cube, 2 * M)
                    if ks is None:
                        path.append('決まった半直線'); break
                    ks = [k for k in ks if job(k, 4)[0] == 'TIMEOUT']      # 4秒で決まる枝は数えない
                    if not ks:
                        break
                    cube = rng.choice(ks); wt *= len(ks)
                else:
                    break                                                 # 途中で切れた1本は捨てる
                path.insert(0, f'重み{wt:.0f}')
                out.append(cost)
                print(f'{cost / 3600:.3g} コア時間', path, flush=True)
            return out
        with ThreadPoolExecutor(workers) as ex:
            c = [x for y in ex.map(probe, range(workers)) for x in y]
        print(' '.join(sys.argv[2:8]), f'平均 {sum(c) / len(c) / 3600:.3g} コア時間（{len(c)}本）', flush=True)
        return
    done = {}
    if os.path.exists(name + '.jsonl'):
        with open(name + '.jsonl', encoding='utf-8') as f:
            for l in f:
                d = json.loads(l); done[json.dumps(d['cube'], sort_keys=True)] = d['結果']
    first = int(sys.argv[sys.argv.index('--first') + 1]) if '--first' in sys.argv else 64
    todo, cnt, busy = [{}], {}, {}
    while len(todo) < first and (ks := split(todo[0], 2 * M)):
        todo = todo[1:] + ks
    with ThreadPoolExecutor(workers) as ex, open(name + '.jsonl', 'a', encoding='utf-8') as f:
        def finish(cube, s):
            cnt[s] = cnt.get(s, 0) + 1
            if s == 'TIMEOUT':
                ks = split(cube, 2 * M)
                if ks:
                    todo.extend(ks)
                else:
                    cnt['決まった半直線で未決'] = cnt.get('決まった半直線で未決', 0) + 1
        while busy or (todo and time.time() - t0 < total):
            while todo and len(busy) < workers and time.time() - t0 < total:
                cube = todo.pop(); s = done.get(json.dumps(cube, sort_keys=True))
                if s:
                    finish(cube, s)
                else:
                    busy[ex.submit(job, cube, T)] = cube
            if not busy:
                continue
            for x in wait(busy, return_when=FIRST_COMPLETED)[0]:
                cube = busy.pop(x); s, t, rule = x.result()
                f.write(json.dumps({'cube': cube, '結果': s, '秒': round(t, 1), **({'rule': rule} if rule else {})}, ensure_ascii=False) + '\n'); f.flush()
                finish(cube, s)
    print('全部解いた' if not todo else f'途中（残り {len(todo)} 枝以上）', ' '.join(sys.argv[2:8]), f'同期は{f2}から', copy, cnt, f'{time.time() - t0:.0f}s', flush=True)


if __name__ == '__main__':
    main()
