import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
import sys
out=sys.argv[1];ps=sys.argv[2:4];N='LGAB'
cm=ListedColormap(['#eef0f3','#1f3a5f','#e8833a','#3fa796','#ffffff'])
def rule(p):
    d={(0,0,0):0};C={(0,1):1};k=0
    g=lambda t,i:4 if i==0 else C.get((t,i),0)
    for m in range(2,79):
        for t in range(max(1,(m-1)//2),m):
            i=m-t
            if i>t+1: continue
            q=(g(t-1,i-1),g(t-1,i),g(t-1,i+1))
            if q not in d: d[q]=int(p[k]);k+=1
            C[t,i]=d[q]
    return d
def sim(d,H):
    a=np.zeros((H,H+3),int);a[0,1]=1;a[:,0]=4;und=None
    for t in range(1,H):
        for i in range(1,t+2):
            q=tuple(a[t-1,i-1:i+2])
            if q not in d: return a[:t,1:],(t,i,q)
            a[t,i]=d[q]
    return a[:,1:],None
fig,ax=plt.subplots(2,2,figsize=(11,13.5),dpi=130)
for r,p in enumerate(ps):
    d=rule(p);a,u=sim(d,500);print(p,len(d)-1,a.shape,u)
    print(', '.join(''.join((N+'*')[x] for x in q)+'→'+N[v] for q,v in d.items()))
    for t in range(24): print(''.join('.GAB'[x] for x in a[t,:t+1]))
    for c,H in ((0,40),(1,200)):
        x=ax[r,c];b=a[:H,:H].astype(float)
        x.imshow(b,cmap=cm,vmin=0,vmax=4,interpolation='nearest',extent=(.5,H+.5,H-.5,-.5))
        x.set_title(f'{p}   t = 0..{H-1}',fontsize=11);x.set_xlabel('cell i');x.set_ylabel('time t (down)')
        if H==40:
            x.set_xticks(np.arange(.5,H+1),minor=True);x.set_yticks(np.arange(-.5,H),minor=True);x.grid(which='minor',color='white',lw=.5);x.tick_params(which='minor',length=0)
fig.legend(handles=[Patch(fc=cm.colors[k],ec='#888',label=l) for k,l in enumerate(['L (quiescent)','G (general)','A','B'])],loc='upper center',ncol=4,frameon=False,fontsize=12)
fig.tight_layout(rect=(0,0,1,.965));fig.savefig(out)
