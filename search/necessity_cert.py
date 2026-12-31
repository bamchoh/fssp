"""半直線が最終的に規則的で、左端に周期的な楔があることの有限の証明書を探す。
行(t0) を「周期的な長い区間」と「残り」に分け、TT 時刻後の行が、残りは同じ・各区間は周期の整数倍だけ伸びたものになれば成立。
区間の長さがすべて 2TT+周期 以上なら、CA の局所性から同じことが何度でも繰り返される。
使い方: python autocert.py 規則の表 左の時間周期 [t0] [TT の上限]"""
import sys, numpy as np
from necessity_view import load
def main(fn,lt,t0=6000,mx=1500):
    T=load(fn);A=np.full(512,99,np.uint8)
    for (a,b,c),v in T.items():A[a*64+b*8+c]=v
    def step(c):
        q=np.zeros(len(c)+3,int);q[0]=7;q[1:len(c)+1]=c
        n=A[q[:-2]*64+q[1:-1]*8+q[2:]];assert (n!=99).all(),'未定義の近傍';return n
    c=np.array([1],np.uint8)
    for _ in range(t0):c=step(c)
    G=[c]
    for _ in range(mx):G.append(step(G[-1]))
    def runs(s,Lm,ps):
        free=np.ones(len(s),bool);out=[]
        for p in ps:
            e=np.concatenate([[0],(s[:-p]==s[p:]).astype(int),[0]]);d=np.diff(e);st=np.nonzero(d==1)[0];en=np.nonzero(d==-1)[0]
            for x,y in zip(st,en):
                y+=p
                if y-x>=Lm+2*p and free[x+p:y-p].all():
                    # 既に使った区間と重なる端は切る
                    while not free[x]:x+=1
                    while not free[y-1]:y-=1
                    out.append((int(x),int(y),p));free[x:y]=False
        return sorted(out)
    PS=range(1,800)
    for TT in range(lt,mx+1,lt):
        ra=runs(G[0],2*TT,PS)
        if not ra or ra[0][0]>400: continue
        rd=runs(G[TT],2*TT,PS)
        if [r[2] for r in ra]!=[r[2] for r in rd]:continue
        a,d=G[0],G[TT];pa=pd=0;ok=True;grow=[]
        for (x,y,p),(X,Y,_) in zip(ra,rd):
            ok&=x-pa==X-pd and (a[pa:x]==d[pd:X]).all() and (a[x:x+p]==d[X:X+p]).all() and (Y-X-(y-x))%p==0 and Y-X>=y-x and y-x>=2*TT+p
            grow.append((Y-X-(y-x))//p if ok else None);pa,pd=y,Y
            if not ok:break
        ok=ok and len(a)-pa==len(d)-pd and (a[pa:]==d[pd:]).all() and ra[0][0]==rd[0][0] and grow[0]>0
        if ok:
            print(fn,'証明書あり: t0',t0,'TT',TT,'区間(始,終,周期)',ra,'伸び(周期の個数)',grow,flush=True);return
    print(fn,'見つからず',flush=True)
a=sys.argv[1:];main(a[0],*map(int,a[1:]))
