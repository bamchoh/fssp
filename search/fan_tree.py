"""fan_columns.py と同じ列の縞の場合分けを、時間切れになった枝だけ1つずつ遷移を足して深くしながら解く（縞の数が多すぎる扇向け）。

K 列目までの縞をすべて数え上げてから、K+1 列目以降の周期を時刻順にたどり、未定義の遷移に出会うたびに値で分ける。
どの5状態の規則も、ある1つの枝に必ず入るので、全枝が UNSAT なら、その扇の配置を保つ最小時間解はない。
A と B の入れ替えは同じとみなす。すでに UNSAT になった遷移の組を含む枝は、解かずに除く。
使い方: python fan_tree.py run|est 扇 w K L M first KISSAT workers 1件の秒 全体の秒 名前
  run: 名前.jsonl に追記し、同じ名前で再実行すると続きから始める。  est: 無作為に枝をたどり、run の計算時間（1コア）を見積もる。
"""
import json,os,random,sys,threading,time
from math import lcm
from fan_columns import SW,levels,per,red
from fan_cubes import Job
from selfcopy_free import Enc,PFUN
def key(T):
    a=frozenset(T.items()); b=frozenset((k.translate(SW),v.translate(SW)) for k,v in T.items())
    return min(a,b,key=sorted)
def kids(node,pats):
    """node=(T,1つ前の2列,x0,x,seq)。x0=None は列の先頭。次に未定義の遷移に出会うまで進めて、値で分けた子を返す"""
    T,cols,x0,x,seq=node
    while True:
        pat=pats[len(cols)-2]; a,b=cols[-1],cols[-2]; P=lcm(len(a),len(b),len(pat))
        ok=lambda v,tau:(v=='G')==pat[tau%len(pat)]
        if x0 is None: return [(T,cols,v,v,'') for v in 'QGAB' if ok(v,0)]
        tau=len(seq)
        if tau and tau%P==0:
            if x==x0: cols,x0,x,seq=cols+(red(seq),),None,None,''; continue
            if x in seq[::P]: return []
        k=x+a[tau%len(a)]+b[tau%len(b)]
        if k not in T: return [({**T,k:v},cols,x0,v,seq+x) for v in 'QGAB' if ok(v,tau+1)]
        if not ok(T[k],tau+1): return []
        x,seq=T[k],seq+x
def main():
    mode,nm,w,K,L,M,first,kis,W,TL,TOT,name=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:8]),sys.argv[8],*map(int,sys.argv[9:12]),sys.argv[12]
    pats=per(nm,12); roots=[(dict(T),cols,None,None,'') for T,cols in sorted(levels(nm,K,10**6)[-1])]
    # levels は直前の2列だけを残すので、列の番号を合わせるために前を埋める（長さだけを使う）
    roots=[(T,('',)*K+cols,a,b,c) for T,cols,a,b,c in roots]
    e=Enc(4,PFUN['half'],3,999,L,M,chain=False,sym=False,first=first); e.fan(nm,w,'G'); J=Job(e,kis)
    res,un,lock,t0=({},[],threading.Lock(),time.time())
    if os.path.exists(name+'.jsonl'):
        for l in open(name+'.jsonl'):
            d=json.loads(l); k=frozenset(map(tuple,d['cube'])); res[k]=d['結果']
            if d['結果']=='UNSAT': un.append(k)
    f=open(name+'.jsonl','a') if mode=='run' else None
    def test(T):
        k=key(T)
        with lock:
            if k in res: return res[k],0
            sw=frozenset((a.translate(SW),b.translate(SW)) for a,b in k)
            if any(u<=k or u<=sw for u in un): return 'UNSAT',0
        s,t,r=J({a:b for a,b in k if a!='QQQ'},TL)
        with lock:
            res[k]=s
            if s=='UNSAT': un.append(k)
            if f: f.write(json.dumps({'cube':sorted(k),'結果':s,'秒':round(t,1),**({'rule':r} if r else {})},ensure_ascii=False)+'\n'); f.flush()
        return s,t
    if mode=='est':
        rng=random.Random(int(name)); out=[]
        while time.time()-t0<TOT:
            node,wt,cost,path=rng.choice(roots),len(roots),0,[]
            while True:
                if not (node[2] is not None and not node[4]):   # 列の先頭の値だけを決めた節は、遷移が増えていない
                    s,t=test(node[0]); cost+=wt*t; path.append((len(node[0])-1,s[0],round(t)))
                    if s!='TIMEOUT': break
                c=kids(node,pats)
                if not c or len(node[1])-1>=len(pats): break
                wt*=len(c); node=rng.choice(c)
            out.append(cost/3600); print(round(cost/3600,2),path,flush=True)
        print('平均 コア時間',round(sum(out)/len(out),1),'試行',len(out)); return
    stack=list(roots); random.Random(0).shuffle(stack); busy=[0]; cnt={}
    def work():
        while time.time()-t0<TOT:
            with lock:
                if not stack and not busy[0]: return
                node=stack.pop() if stack else None
                if node: busy[0]+=1
            if node is None: time.sleep(.2); continue
            s='TIMEOUT' if node[2] is not None and not node[4] else test(node[0])[0]
            c=kids(node,pats) if s!='UNSAT' and len(node[1])-1<len(pats) else []
            with lock:
                stack.extend(c); busy[0]-=1; cnt[s]=cnt.get(s,0)+1
                if s=='SAT': print('SAT',node,flush=True)
    th=[threading.Thread(target=work) for _ in range(W)]; [t.start() for t in th]; [t.join() for t in th]
    print('残りの枝',len(stack),'今回の節',cnt,'全枝が UNSAT' if not stack and time.time()-t0<TOT else '途中',flush=True)
if __name__=='__main__': main()
