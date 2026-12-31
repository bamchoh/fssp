// 87番: セル3以降は2値(Q=0,G=1)で f=ルール124。セル1..2 は別に持つ。列の時間列を記録し周期を測る
// usage: fast87 H X1 X2 ...   (幅 W=maxX+... は光円錐で切る)
#include <bits/stdc++.h>
using namespace std;typedef unsigned long long u;
int main(int c,char**a){long H=atol(a[1]);vector<long>X;for(int i=2;i<c;i++)X.push_back(atol(a[i]));long mx=X.back();
 // 小さい時刻は表で直接
 int T[512];memset(T,-1,sizeof T);{ifstream f(getenv("RULE")?getenv("RULE"):"g87.txt");int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;T[0]=0;}
 int t0=20;vector<int>r(80,0);r[0]=7;r[1]=1;for(int t=0;t<t0;t++){auto n=r;for(int i=1;i<78;i++){n[i]=T[r[i-1]*64+r[i]*8+r[i+1]];if(n[i]<0){puts("undef");return 1;}}r=n;}
 long W=H/64+4;vector<u>b(W+2,0),n(W+2,0);int c1=r[1],c2=r[2];
 for(int i=3;i<78;i++){if(r[i]>1){puts("non-binary");return 1;}if(r[i])b[(i-3)/64]|=1ull<<((i-3)%64);}
 vector<vector<bool>>S(X.size());for(auto&v:S)v.reserve(H);
 for(long t=t0;t<H;t++){for(size_t k=0;k<X.size();k++){long z=X[k]-3;S[k].push_back(b[z/64]>>(z%64)&1);}
  long hi=min(t+2,mx+(H-t));long w=min(W-1,hi/64+1);
  int c3=b[0]&1,c4=b[0]>>1&1;int n1=T[7*64+c1*8+c2],n2=T[c1*64+c2*8+c3];int l3=T[c2*64+c3*8+c4];if(n1<0||n2<0||l3<0||l3>1){printf("undef t=%ld %d%d%d%d\n",t,c1,c2,c3,c4);return 1;}
  u*B=b.data(),*N=n.data();
  // l=左, m, r : 124 = m^... : f=1: 100,010,101,011,110 -> (l|m) & ~(l&m&r) かつ 001,000->0
  {u l=B[0]<<1,m=B[0],rr=B[0]>>1|B[1]<<63;N[0]=(l|m)&~(l&m&rr);N[0]=(N[0]&~1ull)|l3;}
  for(long k=1;k<=w;k++){u l=B[k]<<1|B[k-1]>>63,m=B[k],rr=B[k]>>1|B[k+1]<<63;N[k]=(l|m)&~(l&m&rr);}
  c1=n1;c2=n2;b.swap(n);}
 for(size_t k=0;k<X.size();k++){auto&v=S[k];long N=v.size()*3/4;vector<int>fl(N+1,0);auto g=[&](long i){return v[v.size()-1-i];};for(long i=1,j=0;i<N;i++){while(j&&g(i)!=g(j))j=fl[j];if(g(i)==g(j))j++;fl[i+1]=j;}long P=N-fl[N];
  if(P>N/2)printf("x=%ld -\n",X[k]);else{long t=v.size()-1-P;while(t>=0&&v[t]==v[t+P])t--;printf("x=%ld 周期 %ld (=610*%.3f) 開始 %ld\n",X[k],P,P/610.,t+1+t0);}}}
