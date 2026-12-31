# germ 6 の簡約: 深さ d=t+1-i が偶数のセル(i>=2)は常に A, 奇数深さは v(t,i)=f(v(t-1,i-1),v(t-1,i+1))
import sys
from necessity_view import load
def rows(T,H):
    row=[7,1]+[0]*(H+3);R=[row]
    for t in range(1,H):
        n=row[:]
        for i in range(1,t+2): n[i]=T[row[i-1],row[i],row[i+1]]
        row=n;R.append(row)
    return R
# 使い方: python necessity_germ6.py 数字の表 [...]
for g in sys.argv[1:]:
    T=load(g);R=rows(T,700)
    ev={R[t][i] for t in range(2,699) for i in range(2,t+2) if (t+1-i)%2==0}
    f={}
    ok=True
    for t in range(3,699):
        for i in range(3,t+1):
            if (t+1-i)%2==1:
                k=(R[t-1][i-1],R[t-1][i+1]);ok&=f.setdefault(k,R[t][i])==R[t][i]
    print(g,'偶数深さの状態',ev,'一貫',ok,{('.GAB'[a],'.GAB'[b]):'.GAB'[c] for (a,b),c in sorted(f.items())}, 'セル2',{R[t][2] for t in range(2,600)})
