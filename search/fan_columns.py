"""既知の扇の G の配置を保つ5状態の半直線を、先頭から数えて K 列目までの縞で場合分けして SAT で解く（写しは仮定しない）。

先頭から k 列目（時刻 t、セル t+2-k）は、自分の直前の値と、前の2列の値だけで決まる。前の2列が周期的なら必ず周期的になる。
扇の G の配置（時刻 120..240 で周期的な部分）に合う周期の列を、先頭から順に全部数え上げ、使う遷移の組のうち包含関係で最小のものを場合とする。
A と B の入れ替えは同じとみなす。どの場合にも、長さ first..L の同期、セル w 以降・反斜線 2M までの扇の配置、PUMP を課す。
使い方: python fan_columns.py 扇 w K L M first KISSAT workers 1件の秒 全体の秒 名前
  名前.jsonl に1件ずつ追記し、同じ名前で再実行すると、UNSAT でないものだけを続ける。
"""
import collections,json,os,sys,time
from concurrent.futures import ThreadPoolExecutor
from math import lcm
from fan_cubes import Job
from selfcopy_free import Enc,PFUN
MK=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'logs','fan_masks.json'),encoding='utf-8'))
def per(nm,K):
    G=MK[nm]['G']; out=[]
    for k in range(1,K+1):
        s=[G[t][t+1-k]=='1' for t in range(120,240)]
        out.append(next(tuple(s[:p]) for p in range(1,60) if all(s[i]==s[i+p] for i in range(len(s)-p))))
    return out           # out[k-1][τ%p]、τ=0 は偶数時刻（120 は各周期の倍数）
def red(s):
    for p in range(1,len(s)+1):
        if len(s)%p==0 and s==s[:p]*(len(s)//p): return s[:p]
SW=str.maketrans('AB','BA')
def canon(T,cols):
    a=(tuple(sorted(T.items())),cols); b=(tuple(sorted((k.translate(SW),v.translate(SW)) for k,v in T.items())),tuple(c.translate(SW) for c in cols))
    return min(a,b)
def cycles(T,cols,pat):
    """次の列の周期列を全部。cols[-1]=1つ前、cols[-2]=2つ前"""
    a,b=cols[-1],cols[-2]; P=lcm(len(a),len(b),len(pat))
    def al(x,tau): return (x=='G')==pat[tau%len(pat)]
    def go(T,x0,x,seq,tau):
        if tau and tau%P==0:
            if x==x0: yield T,red(seq); return
            if x in seq[::P]: return
        k=x+a[tau%len(a)]+b[tau%len(b)]
        for v in ([T[k]] if k in T else 'QGAB'):
            if al(v,tau+1): yield from go(T if k in T else {**T,k:v},x0,v,seq+x,tau+1)
    for x0 in 'QGAB':
        if al(x0,0): yield from go(T,x0,x0,'',0)
def levels(nm,K,cap):
    p=per(nm,K); lev={canon({'QQQ':'Q'},('Q','Q'))}; res=[]
    for k in range(1,K+1):
        new=set()
        for T,cols in lev:
            for U,s in cycles(dict(T),cols,p[k-1]): new.add(canon(U,(cols[-1],s)))
            if len(new)>cap: break
        lev=new; Ts={T for T,_ in lev}
        print(nm,'列',k,'状態',len(lev),'遷移の組',len(Ts),'遷移数',sorted({len(T)-1 for T in Ts}),flush=True); res.append(lev)
        if len(new)>cap: break
    return res


def main():
    nm,w,K,L,M,first,kis,W,TL,TOT,name=sys.argv[1],*map(int,sys.argv[2:7]),sys.argv[7],*map(int,sys.argv[8:11]),sys.argv[11]
    lev=levels(nm,K,10**6)[-1]
    Ts=[frozenset(T) for T in {T for T,_ in lev}]; cubes=sorted((u for u in Ts if not any(v<u for v in Ts)),key=sorted)
    print('場合',len(cubes),{k:sum(len(u)-1==k for u in cubes) for k in sorted({len(u)-1 for u in cubes})},flush=True)
    e=Enc(4,PFUN['half'],3,999,L,M,chain=False,sym=False,first=first); e.fan(nm,w,'G'); J=Job(e,kis)
    done={}
    if os.path.exists(name+'.jsonl'):
        for l in open(name+'.jsonl'):
            d=json.loads(l); k=frozenset(map(tuple,d['cube'])); done[k]=-1 if d['結果']=='UNSAT' else max(done.get(k,0),d['上限'])
    todo=sorted((u for u in cubes if done.get(u)!=-1),key=lambda u:(done.get(u,0),-len(u))); f=open(name+'.jsonl','a'); t0=time.time()
    def go(u):
        if time.time()-t0>TOT: return None
        s,t,r=J({k:v for k,v in u if k!='QQQ'},TL); f.write(json.dumps({'cube':sorted(u),'結果':s,'秒':round(t,1),'上限':TL,**({'rule':r} if r else {})},ensure_ascii=False)+'\n'); f.flush(); return len(u)-1,s,round(t)
    with ThreadPoolExecutor(W) as ex: r=[x for x in ex.map(go,todo) if x]
    print('済み',len(cubes)-len(todo),'今回',sorted(collections.Counter(x[:2] for x in r).items()),'UNSAT最長',max([x[2] for x in r if x[1]=='UNSAT'],default=None),flush=True)


if __name__=='__main__':
    main()
