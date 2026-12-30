"""Mazoyer の6状態解の図の下側が、短い長さの図の写しであることを示す図（logs/selfcopy_mazoyer.png）を描く。"""
import os
import numpy as np
import selfcopy as sc
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib.patches import Polygon
plt.rcParams['font.family']=['Yu Gothic','Meiryo','MS Gothic']
T=sc.table(sc.load(os.path.join(sc.DOCS,'mazoyer_coq','mazoyer6.json'))['rules'])
n,p=30,20;m=n-p;H={k:sc.sim(T,k)[:,1:-1] for k in(n,p,m)}
col=[to_rgb(c) for c in('#f1f1ee','#1f3b63','#e8963a','#4fae8f','#a889c9','#c8382e')]
def L(k,off):  # left region cells (t,i 1-based) in line p, shifted by off
    return [(t+off,i) for t in range(2*p-1) for i in range(1,p+1) if t+i>=2*p-1]
def Rr(): return [(t,i) for t in range(2*m-1) for i in range(2,m+1) if i<=t+1]
okL=all(H[n][t+2*(n-p),i-1]==H[p][t,i-1] for t,i in L(p,0));okR=all(H[n][t+2*(n-m),i+p-1]==H[m][t,i-1] for t,i in Rr())
print('left cells',len(L(p,0)),okL,'right cells',len(Rr()),okR);assert okL and okR
def img(k,keep):
    a=np.array([[col[v] for v in row] for row in H[k]]);w=np.ones_like(a);mask=np.zeros(a.shape[:2],bool)
    for t,i in keep: mask[t,i-1]=True
    a[~mask]=a[~mask]*.38+w[~mask]*.62;return a
def edge(ax,cells,c):
    s=set(cells)
    for t,i in s:
        x,y=i-.5,t-.5
        for (dt,di),(x0,y0,x1,y1) in {(-1,0):(x,y,x+1,y),(1,0):(x,y+1,x+1,y+1),(0,-1):(x,y,x,y+1),(0,1):(x+1,y,x+1,y+1)}.items():
            if (t+dt,i+di) not in s: ax.plot([x0,x1],[y0,y1],color=c,lw=2.6,solid_capstyle='round')
red,blu='#d6246e','#1273de'
fig=plt.figure(figsize=(13,12.4),facecolor='white')
u=.0129;v=u*13/12.4
def ax(x,top,k,keep,title,c):
    a=fig.add_axes([x,top-(2*k-1)*v,k*u,(2*k-1)*v]);a.imshow(img(k,keep),extent=(.5,k+.5,2*k-1.5,-.5),aspect='auto',interpolation='nearest')
    a.set_xticks([1]+list(range(10,k+1,10)));a.set_yticks(range(0,2*k-1,10));a.tick_params(labelsize=10);a.set_title(title,fontsize=14,color=c,pad=8);a.set_xlim(.3,k+.7);a.set_ylim(2*k-1.3,-.7);return a
ln=[(t+2*(n-p),i) for t,i in L(p,0)];rn=[(t+2*(n-m),i+p) for t,i in Rr()]
top=.87
A=ax(.06,top,n,ln+rn,'長さ30の図','black');edge(A,ln,red);edge(A,rn,blu)
A.set_xlabel('セルの位置',fontsize=12);A.set_ylabel('時刻（下へ進む）',fontsize=12)
b=ax(.545,top,p,L(p,0),'長さ20の図',red);edge(b,L(p,0),red)
c=ax(.845,top,m,Rr(),'長さ10の図',blu);edge(c,Rr(),blu)
b.set_xlabel('セルの位置',fontsize=12);c.set_xlabel('セルの位置',fontsize=12)
fig.text(.06,.957,'長さ30の図の下側は、短い長さの図の写しでできている',fontsize=20,weight='bold')
fig.text(.06,.925,'Mazoyer の6状態解。同じ色の枠の中は、全セルが完全に一致する（薄い部分は写しではない）',fontsize=12.5,color='#444')
fig.text(.545,.245,'赤い枠：長さ20の図の「はね返り後」が、20時刻おくれて\n　　　　長さ30の図の左側にそのまま現れる',fontsize=12.5,color=red,linespacing=1.6)
fig.text(.545,.175,'青い枠：長さ10の図のほぼ全体が、40時刻おくれて\n　　　　右側に現れる（新しい将軍がセル21に立つ）',fontsize=12.5,color=blu,linespacing=1.6)
fig.text(.545,.13,'いちばん下の赤い行が発火。写しも同時に発火する',fontsize=12.5,color='#c8382e')
fig.savefig(os.path.join(sc.HERE,'logs','selfcopy_mazoyer.png'),dpi=110)
