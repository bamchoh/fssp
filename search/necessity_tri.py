"""germ を固定し、長さ 2..L の全体の同期と、長いラインの左端の三角形（セル 1..I、発火まで）の条件を CNF にする。
左端の三角形: u_tau(y)=C_n(2n-2-y+tau,y)。入力 u_-1,u_0 は半直線（germ で決まる）、右の列 y=I+1 は自由（F でないだけ）。
解があれば必ず満たされる条件だけなので、UNSAT なら germ は反証。
usage: tri.py rule(数字の表) k L I NMAX WORDS out.cnf [--first n]"""
import sys, itertools, random
from necessity_view import load
def main(a):
    T=load(a[0]);k,L,I,NM,W=map(int,a[1:6]);out=a[6]
    F=k-1  # 発火の番号 (0..k-2 が非発火)
    nv=0;cl=[]
    def new():
        nonlocal nv;nv+=1;return nv
    D={}
    for x in [*range(F),7]:
        for y in range(F):
            for z in [*range(F),7]:
                if x==7==z: continue
                if (x,y,z) in T: D[x,y,z]=T[x,y,z]
                elif (x,y,z)==(0,0,7): D[x,y,z]=0
                else:
                    v=[new() for _ in range(k)];cl.append(v);cl.extend([-p,-q] for p,q in itertools.combinations(v,2));D[x,y,z]=v
    def cell(): # 非発火のセル
        v=[new() for _ in range(F)];cl.append(v);cl.extend([-p,-q] for p,q in itertools.combinations(v,2));return v
    def opts(c): return [(c,None)] if isinstance(c,int) else [(s,c[s]) for s in range(F)]
    memo={}
    def app(x,y,z,forbidF=True):
        """次の状態のセル。値が決まれば整数"""
        key=tuple(c if isinstance(c,int) else tuple(c) for c in (x,y,z))
        if key in memo: return memo[key]
        if all(isinstance(c,int) for c in (x,y,z)):
            d=D[x,y,z]
            if isinstance(d,int): memo[key]=d;return d
            cl.append([-d[F]]);r=d[:F];memo[key]=r;return r
        r=cell()
        for (p,lp),(q,lq),(s,ls) in itertools.product(opts(x),opts(y),opts(z)):
            if p==7==s: continue
            pre=[-l for l in (lp,lq,ls) if l]
            d=D[p,q,s]
            if isinstance(d,int): cl.append(pre+[r[d]])
            else:
                cl.append(pre+[-d[F]])
                for v in range(F): cl.append(pre+[-d[v],r[v]])
        memo[key]=r;return r
    def fire(x,y,z):
        for (p,lp),(q,lq),(s,ls) in itertools.product(opts(x),opts(y),opts(z)):
            if p==7==s: continue
            pre=[-l for l in (lp,lq,ls) if l];d=D[p,q,s]
            cl.append(pre if isinstance(d,int) else pre+[d[F]])
    def differ(x,v):
        if isinstance(x,int):
            if x==v: cl.append([])
        else: cl.append([-x[v]])
    # 半直線の反斜線
    C=2*NM+2;prev2=[7];prev=[7,1];dg={0:[7],1:[7,1]};words={}
    g=lambda d,i:d[i] if i<len(d) else 0
    keep={}
    rnd=random.Random(1)
    for c in range(2,C+1):
        m=(c+1)//2;z=[0]*(m+2);z[0]=7
        for i in range(m,0,-1): z[i]=T[g(prev2,i-1),g(prev,i),z[i+1]]
        z=z[:m+1]
        if c<=2*L+2: dg[c]=z
        if c%2==1:
            n=(c+1)//2   # c=2n-1
            if n>L and n>2*I+2:
                b0=tuple(prev[i] for i in range(I+2));e0=tuple(z[i] for i in range(I+2))
                w=(tuple(prev2[:I+2]),b0,e0[:I+1]);words.setdefault(w,n)
        dgp=prev2;prev2,prev=prev,z
    H=lambda c,i:g(dg[c],i)
    first=2
    for n in range(first,L+1):
        u={}
        for i in range(0,n+2):
            u[-1,i]=7 if i in(0,n+1) else H(2*n-3,i);u[0,i]=7 if i in(0,n+1) else H(2*n-2,i)
        # t>=0 のみ使う。n>=2
        for tau in range(1,n+1):
            u[tau,0]=u[tau,n+1]=7
            for y in range(n,tau-1,-1):
                x=(u[tau-2,y-1],u[tau-1,y],u[tau,y+1])
                if tau==y: fire(*x)
                else:
                    u[tau,y]=app(*x)
                    if tau==1: differ(u[1,y],H(2*n-1,y))
    ws=list(words.items());print('左端の語の種類',len(ws))
    # 多様に: 右から見て区別されにくいものを優先せず、出現順の先頭と無作為
    if len(ws)>W: ws=ws[:W//2]+rnd.sample(ws[W//2:],W-W//2)
    for (a_,b_,e_),n in ws:
        u={}
        for i in range(0,I+2): u[-1,i]=a_[i];u[0,i]=b_[i]
        for tau in range(1,I+1):
            u[tau,0]=7;u[tau,I+1]=cell()
            for y in range(I,tau-1,-1):
                x=(u[tau-2,y-1],u[tau-1,y],u[tau,y+1])
                if tau==y: fire(*x)
                else:
                    u[tau,y]=app(*x)
                    if tau==1: differ(u[1,y],e_[y])
    with open(out,'w') as f:
        f.write(f'p cnf {nv} {len(cl)}\n')
        for c in cl:f.write(' '.join(map(str,c))+' 0\n')
    print('変数',nv,'節',len(cl))
if __name__=='__main__': main(sys.argv[1:])
