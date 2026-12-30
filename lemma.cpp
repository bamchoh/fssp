#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <map>
#include <iostream>
using namespace std;
const int X=3400;static unsigned char C[X][X/2+4];signed char d[5][4][5];int D;long nodes;map<string,int> why;int maxn,maxl,open_;
bool pumpBad(int q){for(int n=4;n<q;n++){bool e=true;for(int k=1;k<=n/2&&e;k++)e=C[n-3+k][n-k]==C[q-3+k][q-k]&&C[n-2+k][n-k]==C[q-2+k][q-k];
 if(e&&(n&1)){int k=(n+1)/2;e=C[n-3+k][n-k]==C[q-3+k][q-k];}if(e)return true;}return false;}
bool lemBad(int n){ // s=1,k=5: both words l-periodic and Y-1>16l
 for(int l=1;16*l+2<=n-1;l++){int Y=16*l+2;bool ok=true;
  for(int y=1;y+l<=Y&&ok;y++)ok=C[2*n-2-y][y]==C[2*n-2-y-l][y+l];
  for(int y=1;y+l<=Y-1&&ok;y++)ok=C[2*n-3-y][y]==C[2*n-3-y-l][y+l];
  if(ok){maxn=max(maxn,n);maxl=max(maxl,l);return true;}}return false;}
void go(int m,int t){for(;;){
 if(t>m-1){if(m%2==0){int n=(m+2)/2;if(n>=5){if(n<=400&&pumpBad(n)){why["pump"]++;return;}if(lemBad(n)){why["lemma"]++;return;}}}
  m++;if(m>D){open_++;return;}t=max(1,(m-1)/2);}
 int i=m-t;if(i>t+1){t++;continue;}
 signed char&v=d[C[t-1][i-1]][C[t-1][i]][C[t-1][i+1]];
 if(v<0){if(nodes++>20000){open_++;return;}for(int s=(i==t+1);s<4;s++){v=s;C[t][i]=s;go(m,t+1);}v=-1;return;}
 if(i==t+1&&v==0){why["front"]++;return;}
 C[t][i]=v;t++;}}
int main(int c,char**a){D=atoi(a[1]);string p;map<int,pair<int,int>> r;
 while(getline(cin,p)){if(p.empty())continue;memset(d,-1,sizeof d);d[0][0][0]=0;memset(C,0,sizeof C);C[0][1]=1;for(int t=0;t<X;t++)C[t][0]=4;
  int k=0;for(int m=2;m<=78;m++)for(int t=max(1,(m-1)/2);t<m;t++){int i=m-t;if(i>t+1)continue;signed char&v=d[C[t-1][i-1]][C[t-1][i]][C[t-1][i+1]];if(v<0)v=p[k++]-'0';C[t][i]=v;}
  if(k!=(int)p.size())abort();
  open_=0;nodes=0;go(79,1);auto&q=r[p.size()];if(open_){q.second++;fprintf(stderr,"%s\n",p.c_str());}else q.first++;}
 for(auto&x:r)printf("c%d excluded %d open %d\n",x.first,x.second.first,x.second.second);
 for(auto&x:why)printf("%s %d  ",x.first.c_str(),x.second);printf("max n %d max l %d\n",maxn,maxl);}
