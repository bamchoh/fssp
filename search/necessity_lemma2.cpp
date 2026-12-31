// 改良した左端の補題を長いラインに当てる（ビット並列）。 lem2 rule n l
// u0(y)=C(2n-2-y,y), um(y)=C(2n-3-y,y), u1(y)=C(2n-1-y,y) を記録し、周期 l の始まりと終わり、必要な長さを出す
#include <bits/stdc++.h>
using namespace std;typedef unsigned long long u;
int main(int c,char**a){int T[512];memset(T,-1,sizeof T);{ifstream f(a[1]);int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;}T[0]=0;long n=atol(a[2]);int l=atoi(a[3]);
 long W=n/64+4;vector<u>A[2],N[2];for(int k=0;k<2;k++){A[k].assign(W+4,0);N[k].assign(W+4,0);}A[0][1]=1;
 vector<array<int,4>>all;for(int p=0;p<4;p++)for(int q=0;q<4;q++)for(int r=0;r<4;r++){int v=T[p*64+q*8+r];if(v>=0)all.push_back({p,q,r,v});}
 vector<unsigned char>R[3];for(auto&x:R)x.assign(n+3,9);
 auto cell=[&](long i){i--;return int(A[0][1+i/64]>>(i%64)&1)|int(A[1][1+i/64]>>(i%64)&1)<<1;};
 for(long t=0;t<=2*n-2;t++){for(int k=0;k<3;k++){long y=2*n-3+k-t;if(y>=1&&y<=n&&y<=t+1)R[k][y]=cell(y);}
  long w=min((t+2)/64+1,(2*n-t)/64+2);w=min(w,W);int c1=T[448+cell(1)*8+cell(2)];if(c1<0){puts("undef edge");return 1;}
  u*A0=A[0].data(),*A1=A[1].data(),*N0=N[0].data(),*N1=N[1].data();u bad=0;static u cov[600];
  for(long x=1;x<=w;x+=512){long e=min(w,x+511);for(long i=x;i<=e;i++){N0[i]=N1[i]=0;cov[i-x]=0;}
   for(auto&m:all){u la=m[0]&1?0:~0ull,lb=m[0]&2?0:~0ull,ma=m[1]&1?0:~0ull,mb=m[1]&2?0:~0ull,ra=m[2]&1?0:~0ull,rb=m[2]&2?0:~0ull,v0=m[3]&1?~0ull:0,v1=m[3]&2?~0ull:0;
    for(long i=x;i<=e;i++){u z=((A0[i]<<1|A0[i-1]>>63)^la)&((A1[i]<<1|A1[i-1]>>63)^lb)&(A0[i]^ma)&(A1[i]^mb)&((A0[i]>>1|A0[i+1]<<63)^ra)&((A1[i]>>1|A1[i+1]<<63)^rb);N0[i]|=z&v0;N1[i]|=z&v1;cov[i-x]|=z;}}
   if(x==1)cov[0]|=1;for(long i=x;i<=e;i++)bad|=~cov[i-x];}
  if(bad&&t<n){printf("undef t=%ld\n",t);return 1;} // t>=n では右端の外側の古い値が混じるので検査しない
  N0[1]=(N0[1]&~1ull)|(c1&1);N1[1]=(N1[1]&~1ull)|(c1>>1);A[0].swap(N[0]);A[1].swap(N[1]);}
 long on[3],en[3];for(int k=0;k<3;k++){auto&w=R[k];long m=n/4;while(m>1&&w[m-1]==w[m-1+l])m--;long e=n/4;if(w[e]!=w[e+l]){printf("n/4 で周期的でない k=%d\n",k);}while(e+l<=n&&w[e]==w[e+l])e++;on[k]=m;en[k]=e+l-1;}
 long s1=max(on[0],on[1]),s2=max(on[0]+1,on[1]);long Y=min(en[0]+1,en[1]);Y=min(Y,n-s1-1);
 auto pw=[](int e){long r=1;while(e--)r*=4;return r;};long K1=pw(2*s1),K2=pw(2*s2-1);long K=min(K1,K2);long s=K1<=K2?s1:s2;
 long Y2=min(Y,en[2]-1),s3=max(s,on[2]-1); // 1行目 v_1 の位置は y+1 (ceil) か y (floor)
 printf("n=%ld l=%d 始まり um=%ld u0=%ld u1=%ld 終わり %ld %ld %ld | s=%ld 帯の行数 %s | Y-s=%ld > %ld ? %s",n,l,on[0],on[1],on[2],en[0],en[1],en[2],s,K1<=K2?"2s":"2s-1",Y-s,K*l,Y-s>K*l?"反証":"-");
 printf(" | 鎖も使う: %ld > %ld ? %s\n",Y2-s3-1,K/4*3*l,Y2-s3-1>K/4*3*l?"反証(n と n+1)":"-");}
