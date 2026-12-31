// 左端語の入れ子の鎖の最大長. usage: chain rulefile(lines "abc v") kstates s Nmax D
#include <bits/stdc++.h>
using namespace std; typedef unsigned long long u;
int main(int c,char**a){ifstream f(a[1]);int k=atoi(a[2]),s=atoi(a[3]),N=atoi(a[4]),D=atoi(a[5]);
 // states 0=Q..k-1 ; wall = 7 ; file: numeric a b c v
 vector<int>T(512,-1);int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;T[0]=0;
 int C=2*N;vector<unsigned char>x(N+D+9,0),y=x,z=x;// x=D_{c-2}, y=D_{c-1}
 // c = t+i. c=1: t=0,i=1 => G=1
 y[1]=1;x[0]=y[0]=z[0]=7;
 vector<int>fc,ns,sym,dep;vector<int>par;unordered_map<u,int>ch;ch.reserve(1<<22);par={-1};dep={0};sym={-1};
 int last=1;bool ok=true;
 for(int cc=2;cc<=C&&ok;cc++){int m=(cc+1)/2;z[m+1]=0;
  for(int i=m;i>=1;i--){ if(i==cc){z[i]=0;continue;} int w=T[x[i-1]*64+y[i]*8+z[i+1]];if(w<0||w==k-1&&0){ok=false;fprintf(stderr,"undef c=%d i=%d\n",cc,i);break;}z[i]=w;}
  if(!ok)break;
  if(cc%2==0){int n=cc/2+1;last=n;int cur=0;// u0=z(t+i=2n-2), u-1=y
   for(int j=s;j<=n-s-1&&j<s+D;j++){int g=y[j]*64+z[j]*8+z[j+1];u key=(u)cur*512+g;auto it=ch.find(key);if(it==ch.end()){int id=par.size();ch[key]=id;par.push_back(cur);sym.push_back(g);dep.push_back(dep[cur]+1);cur=id;}else cur=it->second;}}
  x.swap(y);y.swap(z);x[0]=y[0]=z[0]=7;}
 int M=par.size();vector<int>o(M);iota(o.begin(),o.end(),0);stable_sort(o.begin(),o.end(),[&](int A,int B){return dep[A]<dep[B];});
 vector<int>fl(M,0),d(M,0);int best=0;vector<int>bl(D+1,0);int arg=0;
 for(int id:o){if(!id)continue;if(dep[id]>1){int F=fl[par[id]];for(;;){auto it=ch.find((u)F*512+sym[id]);if(it!=ch.end()){fl[id]=it->second;break;}if(!F)break;F=fl[F];}}
  d[id]=d[fl[id]]+1;bl[dep[id]]=max(bl[dep[id]],d[id]);if(d[id]>best)best=d[id],arg=id;}
 u K=1;for(int i=0;i<2*s;i++)K*=k-1;
 int first=0;for(int i=1;i<=D;i++)if(!first&&(u)bl[i]>K)first=i;
 printf("n<=%d nodes=%d maxchain=%d K=%llu %s len=%d\n",last,M,best,K,(u)best>K?"REFUTED":"-",dep[arg]);
 printf(" chain lens:");for(int t=arg;t;t=fl[t])printf(" %d",dep[t]);puts("");}
