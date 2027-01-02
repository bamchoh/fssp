"""先頭側の縞と、短い長さの発火までの動きを交互に使って場合分けし、扇の G の配置（セル1から）を保つ5状態の最小時間解が無いことを調べる。

段階の並びは「c3,n2,c4,n3」のように書く。cK は K 列目までの縞の周期（fan_columns.py）、nN は長さ 2..N を 2n-2 で一斉に発火させるまでの動きを、
それぞれ全部数え上げて枝を分ける。どの規則も、どの段階でもどれかの枝に入る。各段階で時間切れの枝だけを次へ進める。
同期は長さ 2..L に課す（長さ2から同期する、ふつうの意味の解だけが対象）。A と B の入れ替えは同じとみなす。
使い方: python fan_short.py 扇 L M SOLVER workers 段階ごとの秒(例 20,8,8,20) 全体の秒 段階 名前
  名前.jsonl に1件ずつ追記し、同じ名前で再実行すると、解いた枝は飛ばす。
"""
import collections,json,os,sys,threading,time
from concurrent.futures import ThreadPoolExecutor
from fan_columns import MK,SW,cycles,levels,per
from fan_cubes import Job
from selfcopy_free import Enc,PFUN
def short(R,n,G):
    """長さ n の動きをたどり、最初の未定義の遷移と取れる値を返す。矛盾は False、最後まで正しければ None"""
    row=['G']+['Q']*(n-1)
    for t in range(1,2*n-1):
        p=['#']+row+['#']; row=[]; last=t==2*n-2
        for i in range(1,n+1):
            k=p[i-1]+p[i]+p[i+1]; half=t+i<=2*n-2; m=half and i<=t+1 and G[t][i-1]=='1'
            if k not in R: return k,'F' if last else 'G' if m else 'QAB' if half else 'QGAB'
            v=R[k]
            if (v=='F')!=last or (half and (v=='G')!=m): return False
            row.append(v)
def shorts(R,N,G):
    for n in range(2,N+1):
        r=short(R,n,G)
        if r is False: return
        if r:
            for v in r[1]: yield from shorts({**R,r[0]:v},N,G)
            return
    yield R
def key(T):
    a=tuple(sorted(T.items())); return min(a,tuple(sorted((k.translate(SW),v.translate(SW)) for k,v in a)))
def main():
    nm,L,M,sol,W,TLs,TOT,st,name=sys.argv[1:10]; L,M,W,TOT=map(int,(L,M,W,TOT)); st=st.split(','); TLs=list(map(int,TLs.split(',')))
    G=MK[nm]['G']; K=int(st[0][1:]); pat=per(nm,12)
    nodes=[({**dict(T),'QQ#':'Q'},cols) for T,cols in levels(nm,K,10**6)[-1]]
    e=Enc(4,PFUN['half'],3,999,L,M,chain=False,sym=False,first=2); e.fan(nm,1,'G'); J=Job(e,sol)
    done={}; t0=time.time(); lock=threading.Lock()
    if os.path.exists(name+'.jsonl'):
        for l in open(name+'.jsonl'):
            d=json.loads(l); k=tuple(map(tuple,d['cube'])); done[k]=(d['結果'],d['上限'])
    f=open(name+'.jsonl','a')
    for j,(s,TL) in enumerate(zip(st,TLs)):
        if j:
            if s[0]=='n': nodes=[(R,c) for T,c in nodes for R in shorts(T,int(s[1:]),G)]
            else: nodes=[(U,(c[-1],q)) for T,c in nodes for U,q in cycles(T,c,pat[int(s[1:])-1])]
        cs=sorted({key(T) for T,_ in nodes},key=lambda u:(-len(u),u)); todo=[u for u in cs if not(done.get(u,('',0))[0]=='UNSAT' or done.get(u,('',0))[1]>=TL)]
        print('段階',s,'枝',len(nodes),'遷移の組',len(cs),'解く',len(todo),flush=True)
        def go(u):
            if time.time()-t0>TOT: return
            r,t,rule=J({k:v for k,v in u if k!='QQQ' and v!='F'},TL)
            if r.startswith('ERROR'): print('ソルバーの異常終了',r,flush=True); os._exit(1)
            with lock: done[u]=(r,TL); f.write(json.dumps({'段階':s,'cube':u,'結果':r,'秒':round(t,1),'上限':TL,**({'rule':rule} if rule else {})},ensure_ascii=False)+'\n'); f.flush()
        with ThreadPoolExecutor(W) as ex: list(ex.map(go,todo))
        print('  結果',dict(collections.Counter(done.get(u,('未',))[0] for u in cs)),round(time.time()-t0),'秒',flush=True)
        nodes=[(T,c) for T,c in nodes if done.get(key(T),('未',))[0]!='UNSAT']
        if not nodes: print('全部 UNSAT'); return
        if time.time()-t0>TOT: print('時間切れで中断'); return
if __name__=='__main__': main()
