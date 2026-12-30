import sys,time,itertools
from pysat.solvers import Solver
K=int(sys.argv[1]);N=int(sys.argv[2]);share=int(sys.argv[3])
F=K-1;B=K;S=range(K-1)
c=itertools.count(1);V={};cl=[]
def eo(vs):
    cl.append(vs)
    for a,b in itertools.combinations(vs,2): cl.append([-a,-b])
T={}
for l in [*S,B]:
  for m in S:
    for r in [*S,B]:
      if l==B and r==B: continue
      T[l,m,r]=[next(c) for _ in range(K)]; eo(T[l,m,r])
cl+= [[T[0,0,0][0]],[T[0,0,B][0]]]
def key(n,t,i): return ('h',t,i) if share and t<2*n-2-i else (n,t,i)
def var(n,t,i):
    k=key(n,t,i)
    if k not in V:
        V[k]=[next(c) for _ in range(K)]; eo(V[k])
        if t==0: cl.append([V[k][1 if i==0 else 0]])
        elif i>t: cl.append([V[k][0]])
    return V[k]
done=set()
def add(n):
    e=2*n-2
    for t in range(e+1):
        for i in range(n):
            x=var(n,t,i); cl.append([x[F]] if t==e else [-x[F]])
    for t in range(e):
        for i in range(n):
            # skip if whole step already encoded on the shared half line
            ks=(key(n,t+1,i),)
            if ks in done and share and ks[0][0]=='h': continue
            done.add(ks)
            y=var(n,t+1,i);m=var(n,t,i)
            L=var(n,t,i-1) if i else None; R=var(n,t,i+1) if i<n-1 else None
            for a in (S if L else [B]):
              for b in S:
                for d in (S if R else [B]):
                  p=[-m[b]]+([-L[a]] if L else [])+([-R[d]] if R else [])
                  for s in range(K):
                      cl.append(p+[-T[a,b,d][s],y[s]])
s=Solver('cadical153');t0=time.time()
for n in range(2,N+1):
    add(n)
    for q in cl: s.add_clause(q)
    cl.clear();t1=time.time();r=s.solve()
    model=set(v for v in (s.get_model() or []) if v>0)
    if r: # independent simulation check
        tb={k:next(j for j,v in enumerate(vs) if v in model) for k,vs in T.items()}
        for m in range(2,n+1):
            x=[1]+[0]*(m-1)
            for t in range(2*m-2):
                assert F not in x
                x=[tb[x[i-1] if i else B,x[i],x[i+1] if i<m-1 else B] for i in range(m)]
            assert all(v==F for v in x)
    print(f"K={K} share={share} n=2..{n} {'SAT(verified)' if r else 'UNSAT'} {time.time()-t1:.2f}s total {time.time()-t0:.1f}s",flush=True)
    if not r: break
