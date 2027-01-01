"""マゾエールの扇の G の配置を保つ5状態の半直線を、先頭のすぐ後ろの列で場合分けして SAT で解く。写しは n0 > M なら仮定しない。

先頭のセル（時刻 t、セル t+1）は t が3の倍数のときだけ G なので、遷移は GQQ→A、AQQ→B、BQQ→G に決まる（A と B の入れ替えを除く）。
その1つ後ろの列 c(t)（セル t）は、t > 3 で G にならず、c(t) = f(c(t-1), 先頭, Q) で決まる。先頭は周期3なので、c は必ず周期的になる。
その周期で使う遷移の組を全部数え上げると207通り（包含関係で最小のもの）で、どの半直線もこのどれかを含む。
長さ 3..L の同期、反斜線 2M までの扇の配置、PUMP を課す。
使い方: python fan_stripes.py n0 L M half|twothirds KISSAT workers 1件の秒 全体の秒 名前 [--w セル]
  名前.jsonl に1件ずつ追記し、同じ名前で再実行すると、UNSAT でないものだけを続ける。
"""
import json,os,sys,time
from concurrent.futures import ThreadPoolExecutor
from selfcopy_free import Enc,PFUN
from fan_cubes import Job
def cyc(T,c1,c2,S):
    P=len(c1)
    def go(T,x0,x,seq,tau):
        if tau and tau%P==0:
            if x==x0: yield T; return
            if x in seq[::P]: return
        k=x+c1[tau%P]+c2[tau%P]
        for v in ([T[k]] if k in T else S):
            if v in S: yield from go(T if k in T else {**T,k:v},x0,v,seq+x,tau+1)
    for x0 in S: yield from go(T,x0,x0,'',0)
base={'QQQ':'Q','GQQ':'A','AQQ':'B','BQQ':'G'}
new={frozenset(U.items()) for U in cyc(base,'GAB','QQQ','QAB')}
new=sorted((u for u in new if not any(v<u for v in new)),key=sorted)
def job(n0,L,M,c,kis,w=1):
    e=Enc(4,PFUN[c],3,n0,L,M,chain=False,sym=False,first=3); e.fan('mazoyer',w,'G'); return Job(e,kis)
def main():
    n0,L,M=map(int,sys.argv[1:4]); c,kis=sys.argv[4:6]; W,TL,TOT=map(int,sys.argv[6:9]); name=sys.argv[9]
    w=int(sys.argv[sys.argv.index('--w')+1]) if '--w' in sys.argv else 1      # 扇の配置を課すのはセル w 以降
    J=job(n0,L,M,c,kis,w); done={}
    if os.path.exists(name+'.jsonl'):
        for l in open(name+'.jsonl'): d=json.loads(l); done[tuple(sorted(d['cube'].items()))]=max(done.get(tuple(sorted(d['cube'].items())),('',0)),(d['結果'],d['上限'])) if d['結果']!='UNSAT' else ('UNSAT',0)
    todo=[dict(u) for u in new if done.get(tuple(sorted(u)),('',0))[0]!='UNSAT']
    todo.sort(key=lambda u: done.get(tuple(sorted(u.items())),('',0))[1])
    t0=time.time(); f=open(name+'.jsonl','a')
    def go(u):
        if time.time()-t0>TOT: return None
        s,t,r=J({k:v for k,v in u.items() if k!='QQQ'},TL)
        f.write(json.dumps({'cube':u,'結果':s,'秒':round(t,1),'上限':TL,**({'rule':r} if r else {})},ensure_ascii=False)+'\n'); f.flush(); return s
    with ThreadPoolExecutor(W) as ex: r=list(ex.map(go,todo))
    print('縞',len(new),'前に済み',len(new)-len(todo),{s:r.count(s) for s in set(r)},f'{time.time()-t0:.0f}s',flush=True)
if __name__ == '__main__':
    main()
