# Decide, per germ, whether lines 2..N can be synchronized with the germ fixed.
import sys,time,collections,io,contextlib
N=int(sys.argv[2])
src=open('fssp.py').read().split("s=Solver(")[0]
sys.argv=['x','5',str(N),'1']; exec(src)
for n in range(2,N+1): add(n)
s=Solver('cadical153',bootstrap_with=cl)
def replay(p):
    d={(0,0,0):0};C={(0,1):1};k=0
    g=lambda t,i:4+1 if i==0 else C.get((t,i),0)
    for m in range(2,79):
        for t in range(max(1,(m-1)//2),m):
            i=m-t
            if i>t+1: continue
            q=(g(t-1,i-1),g(t-1,i),g(t-1,i+1))
            if q not in d: d[q]=int(p[k]);k+=1
            C[t,i]=d[q]
    assert k==len(p); return d
import os
t0=time.time();res=collections.Counter();sur=[]
for ln in open('data/g15.txt'):
    p=ln.strip();d=replay(p)
    r=s.solve(assumptions=[T[q][v] for q,v in d.items()])
    res[(len(p),'SAT' if r else 'UNSAT')]+=1
    if r: sur.append(p)
    if time.time()-t0>420: print('timeout');break
print(N,dict(res),f'{time.time()-t0:.1f}s');open(f'data/sur{N}.txt','w').write('\n'.join(sur))
