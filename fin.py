# final check: germ + sync lines 2..N + lines N+1..P must not fire within T steps after reflection
import sys,time,multiprocessing as mp
def work(a):
    p,N,P,TT,lim=a
    import io
    src=open('satgerm.py').read().split("import os\n")[0]
    sys.argv=['x','x',str(N)];g={};exec(src,g)
    exec('''
def part(n,TT):
    e=min(2*n-3,n-1+TT)
    for t in range(e+1):
        for i in range(max(0,2*n-4-t-2*TT),n):
            cl.append([-var(n,t,i)[F]])
def partial(n,TT):
    e=min(2*n-3,n-1+TT)
    for t in range(e+1):
        for i in range(n):
            if key(n,t,i)[0]=='h' and t+i<2*n-6: continue
            cl.append([-var(n,t,i)[F]])
    for t in range(e):
        for i in range(n):
            k=key(n,t+1,i)
            if k[0]=='h': continue
            y=var(n,t+1,i);m=var(n,t,i);L=var(n,t,i-1) if i else None;R=var(n,t,i+1) if i<n-1 else None
            for a in (S if L else [B]):
              for b in S:
                for d in (S if R else [B]):
                  q=[-m[b]]+([-L[a]] if L else [])+([-R[d]] if R else [])
                  for s_ in range(K): cl.append(q+[-T[a,b,d][s_],y[s_]])
''',g)
    g['cl'].clear() if False else None
    for n in range(N+1,P+1): g['partial'](n,TT)
    d=g['replay'](p);C={}
    h=lambda t,i:5 if i==0 else (0 if i>t+1 else (1 if t==0 else C[t,i]))
    for m in range(2,79):
        for t in range(1,m):
            i=m-t
            if i<=t+1: C[t,i]=d[h(t-1,i-1),h(t-1,i),h(t-1,i+1)]
    cl=g['cl']+[[g['T'][q][v]] for q,v in d.items()]
    for k,vs in g['V'].items():
        if k[0]=='h' and k[1]+k[2]+1<=78: cl.append([vs[h(k[1],k[2]+1)]])
    import subprocess,os
    s=g['Solver']('cadical153',bootstrap_with=cl);t0=time.time()
    r=s.solve();return p,r,time.time()-t0
if __name__=='__main__':
    N,P,TT,lim=map(int,sys.argv[1:5]);ps=open(sys.argv[5]).read().split()
    end=time.time()+lim;run={};todo=ps[:];res={}
    q=mp.Queue()
    def f(p):
        try:q.put(work((p,N,P,TT,lim)))
        except Exception as e:q.put((p,repr(e),0))
    per=int(sys.argv[6])
    while (todo or run) and time.time()<end:
        while todo and len(run)<2:
            p=todo.pop(0);x=mp.Process(target=f,args=(p,));x.start();run[p]=(x,time.time())
        try:
            r=q.get(timeout=.5);print("done",r,flush=True);res[r[0]]=r[1:];run.pop(r[0])[0].join()
        except Exception:pass
        for p in list(run):
            if time.time()-run[p][1]>per: print("TO",p,flush=True);run[p][0].kill();run.pop(p);res[p]=('TO',per)
    for x,_ in run.values():x.kill()
    for p in ps:print(p,res.get(p,'notrun'))
