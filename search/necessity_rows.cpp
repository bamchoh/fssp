// 一般の規則(状態0..3)のビット並列計算。各時刻の行を書き出す: gen rule out t1 t2 ...   / 列: COLS=x1,x2 で周期
#include <bits/stdc++.h>
using namespace std;typedef unsigned long long u;
int main(int c,char**a){int T[512];memset(T,-1,sizeof T);{ifstream f(a[1]);int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;}T[0]=0;
 vector<long>ts;for(int i=3;i<c;i++)ts.push_back(atol(a[i]));long H=ts.back();vector<long>X;if(getenv("COLS")){stringstream s(getenv("COLS"));string z;while(getline(s,z,','))X.push_back(stol(z));}
 vector<string>S(X.size());long W=H/64+4;
 // セル i はビット i-1
 vector<u>A[2],N[2];for(int k=0;k<2;k++){A[k].assign(W+2,0);N[k].assign(W+2,0);}A[0][1]=1; // 語1から使う
 struct M{int a,b,c,v;};vector<M>ms;bool def[64]={};for(int p=0;p<4;p++)for(int q=0;q<4;q++)for(int r=0;r<4;r++){int v=T[p*64+q*8+r];if(v>=0){def[p*16+q*4+r]=1;if(v>0)ms.push_back({p,q,r,v});}}
 vector<array<int,3>>all;for(int i=0;i<64;i++)if(def[i])all.push_back({i>>4,i>>2&3,i&3});
 size_t k=0;for(long t=0;t<=H;t++){auto cell=[&](long i){i--;return int(A[0][1+i/64]>>(i%64)&1)|int(A[1][1+i/64]>>(i%64)&1)<<1;};
  for(size_t j=0;j<X.size();j++)S[j]+=char(cell(X[j]));
  if(t==ts[k]){string s;for(long i=1;i<=t+1;i++)s+=char(cell(i));ofstream(string(a[2])+"_"+to_string(t),ios::binary)<<s;if(++k==ts.size())break;}
  long w=min(W,(t+2)/64+1);int c1=T[448+cell(1)*8+cell(2)];if(c1<0){printf("undef edge t=%ld\n",t);return 1;}
  u*A0=A[0].data(),*A1=A[1].data(),*N0=N[0].data(),*N1=N[1].data();u bad=0;
  for(long x=1;x<=w;x+=1024){long e=min(w,x+1023);
   for(long i=x;i<=e;i++)N0[i]=N1[i]=0;
   static u cov[1025];for(long i=x;i<=e;i++)cov[i-x]=0;
   for(auto&m:all){int v=T[m[0]*64+m[1]*8+m[2]];u la=m[0]&1?0:~0ull,lb=m[0]&2?0:~0ull,ma=m[1]&1?0:~0ull,mb=m[1]&2?0:~0ull,ra=m[2]&1?0:~0ull,rb=m[2]&2?0:~0ull,v0=v&1?~0ull:0,v1=v&2?~0ull:0;
    for(long i=x;i<=e;i++){u l0=A0[i]<<1|A0[i-1]>>63,l1=A1[i]<<1|A1[i-1]>>63,r0=A0[i]>>1|A0[i+1]<<63,r1=A1[i]>>1|A1[i+1]<<63;u z=(l0^la)&(l1^lb)&(A0[i]^ma)&(A1[i]^mb)&(r0^ra)&(r1^rb);N0[i]|=z&v0;N1[i]|=z&v1;cov[i-x]|=z;}}
   if(x==1)cov[0]|=1;for(long i=x;i<=e;i++)bad|=~cov[i-x];}
  if(bad){printf("undef t=%ld\n",t);return 1;}
  N0[1]=(N0[1]&~1ull)|(c1&1);N1[1]=(N1[1]&~1ull)|(c1>>1);A[0].swap(N[0]);A[1].swap(N[1]);}
 for(size_t j=0;j<X.size();j++){string v=S[j].substr(S[j].size()/4);reverse(v.begin(),v.end());int n=v.size();vector<int>fl(n+1,0);for(int i=1,q=0;i<n;i++){while(q&&v[i]!=v[q])q=fl[q];if(v[i]==v[q])q++;fl[i+1]=q;}int P=n-fl[n];if(P>n/2)printf("x%ld:- ",X[j]);else{long t=S[j].size()-1-P;while(t>=0&&S[j][t]==S[j][t+P])t--;printf("x%ld:P%d@%ld ",X[j],P,t+1);}}puts("");}
