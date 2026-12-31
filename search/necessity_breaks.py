# 入力の右半分が周期 P 以下になる n と、周期 P 以下の区間の切れ目: python necessity_breaks.py 数字の表 N P
import sys
from necessity_view import *
D=diags(load(sys.argv[1]),2*int(sys.argv[2]));P=int(sys.argv[3]);ex=[];cnt={}
for n in range(3,int(sys.argv[2])+1):
    a=D[2*n-3]+[0]*4;b=D[2*n-2]+[0]*4
    w=[(a[y],b[y]) for y in range(1,n+1)] # index y-1
    h=n//2
    per=lambda i,j:any(all(w[z]==w[z+l] for z in range(i,j-l+1)) for l in range(1,P+1))
    if per(h-1 if h else 0,n-1): ex.append(n)
    if n in (50,100,200,400,800):
        # 右から貪欲に周期 P 以下の区間へ分ける
        j=n-1;cuts=[]
        while j>=0:
            i=j
            while i>0 and per(i-1,j): i-=1
            cuts.append(i+1);j=i-1
        cnt[n]=[c for c in cuts]
print(sys.argv[1],'右半分が周期的な n:',ex[:40],len(ex))
for n,c in cnt.items(): print(n,len(c),c[:14])
