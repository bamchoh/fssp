# 半直線の反斜線を計算して表示する: python necessity_view.py 数字の表
import sys
def load(fn):
    T={(0,0,0):0}
    for l in open(fn):
        a,b,c,v=map(int,l.split());T[a,b,c]=v
    return T
def diags(T,C):
    D={0:[7],1:[7,1]}
    for c in range(2,C+1):
        m=(c+1)//2;z=[0]*(m+2);z[0]=7
        g=lambda d,i:D[d][i] if i<len(D[d]) else 0
        for i in range(m,0,-1): z[i]=T[g(c-2,i-1),g(c-1,i),z[i+1]]
        D[c]=z[:m+1]
    return D
if __name__=='__main__':
    T=load(sys.argv[1]);D=diags(T,1200)
    for n in (50,51,52,53,300,301,302,303,600): print(n,''.join('QGAB'[x] for x in D[2*n-2][1:110]))
