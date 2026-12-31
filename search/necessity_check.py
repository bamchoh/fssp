# 検算: Mazoyer 6状態解 (1)帯の状態ごとの「未来」が互いに接頭辞でない (2)右半分の切れ目 (3)切れ目の個数
import json,collections,sys
R=json.load(open('../docs/mazoyer_coq/mazoyer6.json'))['rules']
N=70
def line(n):
    c=['G']+['Q']*(n-1);H=[c]
    for t in range(2*n-2):
        p=['#']+c+['#'];c=[R[p[i-1]+p[i]+p[i+1]] for i in range(1,n+1)] if t<2*n-2 else c;H.append(c)
    assert all(x=='F' for x in H[2*n-2]),n
    return lambda t,i:H[t][i-1]
lines={n:line(n) for n in range(3,N+1)}
for s in (1,2,3,4):
    cls=collections.defaultdict(set);viol=0;pairs=0
    for n,C in lines.items():
        for y in range(s+1,n-s+1):
            v=tuple(C(2*n-2-(y+(t+1)//2)+t, y+(t+1)//2) for t in range(1,2*s+1))
            assert 'F' not in v
            g=tuple((C(2*n-3-z,z) if 2*n-3-z>=0 else 'Q',C(2*n-2-z,z),C(2*n-3-z,z+1)) for z in range(y-1,s-1,-1))
            cls[v].add(g)
    for v,S in cls.items():
        for g in S:
            for L in range(1,len(g)):
                pairs+=1
                if g[:L] in S: viol+=1
    print('s',s,'帯の状態',len(cls),'未来の語',sum(map(len,cls.values())),'接頭辞の違反',viol)
