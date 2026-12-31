# 強めた補題の検算 (Mazoyer): 帯 v_t(y)=u_t(y+floor(t/2)), t=1..2s-1 で、同じ帯の状態から始まる未来の語が互いに接頭辞でない
import collections,json
R=json.load(open('../docs/mazoyer_coq/mazoyer6.json'))['rules'];N=70
def line(n):
    c=['G']+['Q']*(n-1);H=[c]
    for t in range(2*n-2):
        p=['#']+c+['#'];c=[R[p[i-1]+p[i]+p[i+1]] for i in range(1,n+1)];H.append(c)
    return lambda t,i:'#' if i==0 else H[t][i-1]
L={n:line(n) for n in range(3,N+1)}
for s in (1,2,3,4):
    cls=collections.defaultdict(set)
    for n,C in L.items():
        U=lambda t,y:C(2*n-2-y+t,y)
        for y in range(s,n-s+1):
            v=tuple(U(t,y+t//2) for t in range(1,2*s));assert ('F' in v)==(y==s)
            if y>s: cls[v].add(tuple((U(-1,z-1),U(0,z)) for z in range(y-1,s-1,-1)))
    bad=sum(g[:k] in S for S in cls.values() for g in S for k in range(1,len(g)))
    print('s',s,'違反',bad)
