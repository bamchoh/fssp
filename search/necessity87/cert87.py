"""87番の半直線が最終的に規則的であることの証明書（境界ごとの方式）。
行 t0 は 左端 | 周期1952 | 周期14 | 周期14 | 周期32 | 前線 に分かれる。各境界について、両側の周期的な領域を無限に伸ばした
理想の配置が T 時刻後に X セルずれた自分自身になること、その間「どちらの純粋な領域とも違う部分(芯)」が動く範囲を、直接計算で確かめる。
境界の速さが左から右へ増え、t0 で芯どうしが離れていれば、行は永久にこの形を保つ（1時刻に情報は1セルしか進まない）。
内側(セル3以降)は2値でルール124: 行を整数のビット列 (ビット x = セル x) で持つ。"""
import sys, numpy as np
t0=int(sys.argv[1]); a=np.frombuffer(open(f'row_{t0}','rb').read(),np.uint8)
s=np.concatenate([[0],a])                      # s[x] = セル x
ZN=[(1952,),(14,),(14,),(32,)]
def run(p,x0):                                 # x0 を含む周期 p の極大区間 [x,y)
    e=s[:-p]==s[p:]; bad=np.nonzero(~e)[0]
    l=bad[bad<x0]; r=bad[bad>=x0]
    return (int(l[-1])+1 if len(l) else 0),(int(r[0])+p if len(r) else len(s))
mid=[int(t0*f) for f in ((0+4/15)/2,(4/15+1/3)/2,(1/3+1/2)/2,(1/2+1)/2)]
Z=[run(p[0],m)+p for p,m in zip(ZN,mid)]; print('領域',Z)
f=lambda n:((n<<1|n)&~((n<<1)&n&(n>>1)))
def toint(v): return int.from_bytes(np.packbits(v.astype(np.uint8),bitorder='little').tobytes(),'little')
def per(z,lo,hi):                              # 領域 z の周期をセル lo..hi-1 に伸ばした列
    x,y,p=z; q=x+((np.arange(lo,hi)-x)%p); return s[q]
low=lambda n:(n&-n).bit_length()-1
def front(j,A,B,v,Tmax):
    """境界 j: 左の純粋領域 A, 右 B (None なら静止状態)。速さ v=(X,T) の最小単位の倍数で繰り返しを探す"""
    dx,dt=v; cl=A[1]; cr=B[0] if B else len(s)
    if cl>cr: cl,cr=cr,cl
    m=Tmax+2100; lo,hi=cl-m,cr+m
    core=s[cl:cr] if cr>cl else s[cl:cl]
    left=per(A,lo,cl); right=per(B,cr,hi) if B else np.zeros(hi-cr,np.uint8)
    I=toint(np.concatenate([left,core,right])); PA=toint(per(A,lo,hi)); PB=toint(per(B,lo,hi)) if B else 0
    N=hi-lo; I0=I; Ls,Rs=[],[]; full=(1<<N)-1
    for t in range(0,Tmax+1):
        mask=(full>>(2*t+4))<<(t+2)             # 端から崩れていない範囲
        dA=(I^PA)&mask; dB=(I^PB)&mask
        Ls.append(lo+low(dA)); Rs.append(lo+dB.bit_length()-1)
        if t and t%dt==0:
            X=t//dt*dx
            mk=(full>>(2*t+8+X))<<(t+4)
            if ((I>>X)^I0)&mk==0:
                L=min(l*dt-dx*k for k,l in enumerate(Ls))/dt; Rr=max(r*dt-dx*k for k,r in enumerate(Rs))/dt
                print(f'境界{j}: T={t} X={X} 芯の範囲 [{L:.1f},{Rr:.1f}] + {dx}/{dt} t',flush=True); return L,Rr,dx/dt,t
        I=f(I)&full; PA=f(PA)&full; PB=f(PB)&full
    print(f'境界{j}: T<={Tmax} では繰り返さない'); return None
def leftedge(A,Tmax):
    TB={}
    for l in open('g87.txt'):
        p,q,r,w=map(int,l.split());TB[p,q,r]=w
    TB[0,0,0]=0
    hi=A[0]+Tmax+4000; row=np.concatenate([s[:A[0]],per(A,A[0],hi)]); c1,c2=int(s[1]),int(s[2])
    row=row.copy(); row[:3]=0; I=toint(row); pw=per(A,-Tmax-4000,hi); P=toint(pw); off=Tmax+4000
    N=hi; full=(1<<N)-1; fP=(1<<(hi+off))-1; st=(c1,c2); I0=I; R=[]
    for t in range(Tmax+1):
        mk=(full>>(t+2)); d=(I^(P>>off))&mk&~7; R.append(d.bit_length()-1)
        if t and (c1,c2)==st and ((I^I0)&mk)==0:
            print(f'左端: T={t} 芯の右端 {max(R)}  純粋な領域1も同じ時間周期:',((P^toint(pw))&((fP>>(2*t+4))<<(t+2)))==0,flush=True); return max(R),t
        c3,c4=I>>3&1,I>>4&1
        n1,n2,n3=TB[7,c1,c2],TB[c1,c2,c3],TB[c2,c3,c4]; assert n3<2
        I=(f(I)&full&~15)|n3<<3; c1,c2=n1,n2; P=f(P)&fP
    print('左端: 繰り返さない'); return None
if __name__=='__main__':
    part=sys.argv[2] if len(sys.argv)>2 else 'all'
    if part in('all','L'): leftedge(Z[0],8000)
    if part in('all','1'): front(1,Z[0],Z[1],(4,15),52000)
    if part in('all','2'): front(2,Z[1],Z[2],(1,3),8000)
    if part in('all','3'): front(3,Z[2],Z[3],(1,2),8000)
    if part in('all','4'): front(4,Z[3],None,(1,1),2000)
