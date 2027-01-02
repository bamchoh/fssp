// lazy exhaustive search: S non-firing states (Q=0,G=1,A=2..) + F ; ring or line
// args: topo(ring|line) sym(0|1) S timefactor_a timeoffset_b(cap=a*n+b) exact(0|1: must fire at exactly a*n+b) verifyN lens...
#include <bits/stdc++.h>
using namespace std; int S,F,BD; bool ring_,sym_,ex_; int ca,cb,VN; vector<int> L; int T[512]; long nodes=0; double secs=1e18; auto T0=chrono::steady_clock::now();
map<vector<int>,vector<int>> sols; // used table -> fire times
vector<int> tm_; 
int idx(int a,int b,int c){ if(sym_&&a>c)swap(a,c); return (a*8+b)*8+c;}
struct St{int li;int t;vector<uint8_t>x;};
int mxA(){int m=1;for(int i=0;i<512;i++)if(T[i]>m&&T[i]<F)m=T[i];return m;}
// advance from (li,t,x); branch on first undefined
void go(int li,int t,vector<uint8_t> x){ nodes++;
 while(li<(int)L.size()){ int n=L[li]; if(x.empty()){x.assign(n,0);x[0]=1;t=0;} int cap=ca*n+cb; bool nextlen=false;
  while(!nextlen){ if(t>=cap)return; vector<uint8_t> y(n);int f=0;
   for(int i=0;i<n;i++){int a=i?x[i-1]:(ring_?x[n-1]:BD),c=i<n-1?x[i+1]:(ring_?x[0]:BD);int k=idx(a,x[i],c); if(T[k]<0){ int m=min(S-1,mxA()+1); 
      for(int v=0;v<=m;v++){T[k]=v; go(li,t,x);} T[k]=F; go(li,t,x); T[k]=-1; return;} y[i]=T[k]; f+=y[i]==F; if(f&&f!=i+1)return; }
   if(f&&f!=n)return; if(!f&&y==x)return; t++; if(f){ if(ex_&&t!=cap)return; tm_.push_back(t); nextlen=true; } x=y; }
  li++; x.clear(); if(li==(int)L.size()){ vector<int>u(T,T+512); sols[u]=tm_; } else { // need tm_ restored after branches
   int keep=tm_.size(); go(li,0,{}); tm_.resize(keep-1); return; } }
 tm_.resize(tm_.size()-1);
}
int fire(int n){ vector<uint8_t>x(n,0),y(n);x[0]=1;for(int t=1;t<=8*n+20;t++){int f=0;for(int i=0;i<n;i++){int a=i?x[i-1]:(ring_?x[n-1]:BD),c=i<n-1?x[i+1]:(ring_?x[0]:BD);int v=T[idx(a,x[i],c)];if(v<0)return -2;y[i]=v;f+=v==F;} if(f)return f==n?t:-1; if(x==y)return -3; swap(x,y);}return -4;}
int main(int c,char**v){ring_=!strcmp(v[1],"ring");sym_=atoi(v[2]);S=atoi(v[3]);ca=atoi(v[4]);cb=atoi(v[5]);ex_=atoi(v[6]);VN=atoi(v[7]);for(int i=8;i<c;i++)L.push_back(atoi(v[i]));F=6;BD=7;memset(T,-1,sizeof T);T[idx(0,0,0)]=0;if(!ring_){T[idx(0,0,BD)]=0; if(!sym_){} }
 go(0,0,{}); printf("nodes %ld candidates %zu\n",nodes,sols.size()); int id=0; const char*nm="QGAB??F#";
 for(auto&s:sols){ memcpy(T,s.first.data(),sizeof T); string ok;int cnt=0;vector<int> fl; for(int n=2;n<=VN;n++){int r=fire(n);if(r>0){ok+=to_string(n)+":"+to_string(r)+" ";}}
  string r;int u=0;for(int i=0;i<512;i++)if(T[i]>=0){u++;r+=nm[i/64];r+=nm[i/8%8];r+=nm[i%8];r+=nm[T[i]];r+=' ';} printf("#%d trans %d | %s| sync %s\n",++id,u,r.c_str(),ok.c_str()); }
}
