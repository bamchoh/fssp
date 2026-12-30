// per-germ DFS: fill transitions at first use on lines n=2,3,...; lookahead on longer lines
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <iostream>
#include <chrono>
#include <algorithm>
using namespace std;
signed char d[6][6][6];int NM,LA;double lim;chrono::steady_clock::time_point t0;long long nodes;int best;bool to;
unsigned char A[64][130][66];const int U=5,F=4,B=4; // F never used as input; border=4; U unknown
bool look(int n){ // simulate with unknowns; false on contradiction
  static unsigned char a[66],b[66];memset(a,0,sizeof a);a[0]=B;a[1]=1;a[n+1]=B;int e=2*n-2;
  for(int t=1;t<=e;t++){int hi=min(n,t+1);int kn=0;b[0]=B;b[n+1]=B;for(int i=hi+1;i<=n;i++)b[i]=0;
    for(int i=1;i<=hi;i++){int x=a[i-1],y=a[i],z=a[i+1];int v=(x==U||y==U||z==U)?-1:d[x][y][z];
      if(v<0)b[i]=U;else{if((v==F)!=(t==e))return false;b[i]=v;kn++;}}
    if(!kn)return true;memcpy(a,b,n+2);}
  return true;}
bool rec(int n,int t,int i){
  for(;;){
    if(i>n){i=1;t++;}
    if(t>2*n-2){best=max(best,n);n++;if(n>NM)return true;t=1;i=1;memset(A[n][0],0,66);A[n][0][1]=1;for(int k=0;k<130;k++){A[n][k][0]=B;A[n][k][n+1]=B;}}
    signed char&v=d[A[n][t-1][i-1]][A[n][t-1][i]][A[n][t-1][i+1]];bool e=t==2*n-2;
    if(v<0){if((++nodes&1023)==0&&chrono::duration<double>(chrono::steady_clock::now()-t0).count()>lim){to=true;return false;}
      for(int s=e?4:0;s<=(e?4:3);s++){v=s;bool ok=true;for(int q=n;q<=min(NM,n+LA)&&ok;q++)ok=look(q);
        if(ok){A[n][t][i]=s;if(rec(n,t,i+1))return true;}if(to){return false;}}
      v=-1;return false;}
    if((v==F)!=e)return false;A[n][t][i]=v;i++;}}
int main(int c,char**a){NM=atoi(a[1]);LA=atoi(a[2]);lim=atof(a[3]);string p;static unsigned char C[80][82];
 while(cin>>p){memset(d,-1,sizeof d);d[0][0][0]=0;d[0][0][4]=0;memset(C,0,sizeof C);C[0][1]=1;for(int t=0;t<80;t++)C[t][0]=4;int k=0;
  for(int m=2;m<=78;m++)for(int t=max(1,(m-1)/2);t<m;t++){int i=m-t;if(i>t+1)continue;signed char&v=d[C[t-1][i-1]][C[t-1][i]][C[t-1][i+1]];if(v<0)v=p[k++]-'0';C[t][i]=v;}
  nodes=0;best=1;to=false;t0=chrono::steady_clock::now();for(int k=0;k<130;k++){A[2][k][0]=B;A[2][k][3]=B;}memset(A[2][0],0,66);A[2][0][0]=B;A[2][0][3]=B;A[2][0][1]=1;
  bool r=rec(2,1,1);printf("%s %s nodes %lld best %d %.1fs\n",p.c_str(),r?"SAT":to?"TO":"UNSAT",nodes,best,chrono::duration<double>(chrono::steady_clock::now()-t0).count());fflush(stdout);}}
