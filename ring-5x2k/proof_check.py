"""5*2^k と 2^k の輪の同期を、全ての k について示すための有限個の確認。標準の Python だけで動く。
記号: Q=静止 G=将軍 F=発火。規則は左右対称。"""
RULES={
 '規則1':"QQQQ QQGG QQAA QGQA QGGA QGAQ QAQG QAGQ QAAA GQGQ GQAQ GGGA GGAA GAGA GAAA AQAG AGAG AAAF",
 '規則2':"QQQQ QQGG QQAA QGQA QGGA QGAQ QAQG QAGQ QAAA GQGQ GQAQ GGGF GGAF GAGA GAAF AQAG AGAG"}
def load(s):
    r={}
    for w in s.split(): r[w[:3]]=w[3];r[w[2]+w[1]+w[0]]=w[3]
    return r
def step(r,x): n=len(x);return ''.join(r[x[i-1]+x[i]+x[(i+1)%n]] for i in range(n))
def triples(x): n=len(x);return {x[i-1]+x[i]+x[(i+1)%n] for i in range(n)}
def seed(n): return 'G'+'Q'*(n-1)
def refine(r,abc):
    """3つ組 abc を2倍に引き伸ばした5セル a Q b Q c の2ステップ。
    返り値: (bの位置の2ステップ後, bとcの間の2ステップ後, 途中で使う3つ組)"""
    a,b,c=abc
    used={'Q'+b+'Q',a+'Q'+b,b+'Q'+c,'Q'+a+'Q','Q'+c+'Q'}
    sa,sb,sc,tab,tbc=r['Q'+a+'Q'],r['Q'+b+'Q'],r['Q'+c+'Q'],r[a+'Q'+b],r[b+'Q'+c]
    u1,u2=tab+sb+tbc,sb+tbc+sc
    used|={u1,u2};return r[u1],r[u2],used
def check(name,r,n0,T0):
    ok=True;x=seed(n0);S=set()
    for t in range(T0):
        S|=triples(x);x=step(r,x);ok&='F' not in x
    target=seed(n0//2)*2
    print(f' 出発点: 長さ{n0}、時刻{T0} の図 = {x}  （目標 {target}）',x==target);ok&=x==target
    base=set(S);todo=list(S)
    while todo:
        w=todo.pop();p,q,used=refine(r,w)
        if p!=r[w] or q!='Q' or 'F' in (r[u] for u in used): print('  失敗',w,p,q,used);return False
        for u in used:
            if u not in S: S.add(u);todo.append(u)
    print(f' 引き伸ばしの法則: 出発点の3つ組 {len(base)} 個 → 閉じた集合 {len(S)} 個で成立, F を出す3つ組なし')
    print('  ',' '.join(sorted(S)));return ok
def run(r,n):
    x=seed(n);t=0
    while 'F' not in x: x=step(r,x);t+=1
    return t,set(x)=={'F'}
if __name__=='__main__':
    for nm,s in RULES.items():
        r=load(s);print(nm)
        print(' [5*2^k]');print('  長さ5:',run(r,5));a=check(nm,r,10,6)
        print(' [2^k]');print('  長さ2,4:',run(r,2),run(r,4))
        for n0 in (4,8):
            b=check(nm,r,n0,n0)
            if b: break
        print(' 判定:',a,b)
        print(' 念のため実行: ',all(run(r,5*2**k)==(6*2**k+(nm=='規則1'),True) for k in range(0,9)),all(run(r,2**k)==(2*2**k-(nm=='規則2'),True) for k in range(2,11)))
