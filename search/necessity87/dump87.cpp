// 行を書き出す: dump87 out t1 t2 ...  (各時刻の行を0/1/..のバイト列で, セル1から)
#include <bits/stdc++.h>
using namespace std;typedef unsigned long long u;
int main(int c,char**a){vector<long>ts;for(int i=2;i<c;i++)ts.push_back(atol(a[i]));long H=ts.back();
 int T[512];memset(T,-1,sizeof T);{ifstream f("g87.txt");int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;T[0]=0;}
 int t0=20;vector<int>r(80,0);r[0]=7;r[1]=1;for(int t=0;t<t0;t++){auto n=r;for(int i=1;i<78;i++)n[i]=T[r[i-1]*64+r[i]*8+r[i+1]];r=n;}
 long W=H/64+4;vector<u>b(W+2,0),n(W+2,0);int c1=r[1],c2=r[2];for(int i=3;i<78;i++)if(r[i])b[(i-3)/64]|=1ull<<((i-3)%64);
 size_t k=0;for(long t=t0;t<=H;t++){if(t==ts[k]){string s;s+=char(c1);s+=char(c2);for(long i=3;i<=t+1;i++)s+=char(b[(i-3)/64]>>((i-3)%64)&1);ofstream(string(a[1])+"_"+to_string(t),ios::binary)<<s;k++;if(k==ts.size())break;}
  long w=min(W-1,(t+2)/64+1);int c3=b[0]&1,c4=b[0]>>1&1;int n1=T[448+c1*8+c2],n2=T[c1*64+c2*8+c3],l3=T[c2*64+c3*8+c4];if(n1<0||n2<0||l3<0||l3>1){puts("undef");return 1;}
  u*B=b.data(),*N=n.data();{u l=B[0]<<1,m=B[0],rr=B[0]>>1|B[1]<<63;N[0]=(l|m)&~(l&m&rr);N[0]=(N[0]&~1ull)|l3;}
  for(long k=1;k<=w;k++){u l=B[k]<<1|B[k-1]>>63,m=B[k],rr=B[k]>>1|B[k+1]<<63;N[k]=(l|m)&~(l&m&rr);}c1=n1;c2=n2;b.swap(n);}}
