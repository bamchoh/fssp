// 適応的な cube-and-conquer。selfcopy_free.py（K=4）の CNF を読み、遷移を「使われる順」に分岐する。
// 各節点を矛盾回数の上限つきで解き、決まらなければ次の未定義の遷移で分ける。学習節は節点間で共有される。
// 使い方: cubedfs CNF 上限(矛盾回数) 順序(0=半直線,1=ライン順) 深さD 担当r 分割m 制限秒 [乱択種]
//   深さD で未決の節点の番号 mod m == r の部分木だけを担当。乱択種を与えると、Knuth 法で木の大きさを見積もる。
#include "cadical.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <array>
#include <random>
#include <chrono>
#include <string>
using namespace std;
typedef CaDiCaL::Solver S;
static int Tv[5][4][5]; // 最初の変数番号
static int tab[5][4][5];
static double t0; static double now(){return chrono::duration<double>(chrono::steady_clock::now().time_since_epoch()).count();}
static S s; static int B,ORD,D,R,MM; static double LIM; static int maxd=48;
static vector<int> as; static long leaves=0,nodes=0,cnt=0; static double frac=0; static long hist[100];
static bool timeout_=false,found=false; static mt19937 rng; static bool knuth=false;
typedef array<int,3> K3;
// 次に分岐する未定義の遷移。なければ {-1}
static K3 nexth(int dmax){
  static int h[130][130]; // h[d][i]
  for(int d=1;d<=dmax;d++)for(int i=d;i>=1;i--){int t=d-i;
    if(t==0){h[d][i]=i==1;continue;} if(i>t+1){h[d][i]=0;continue;}
    int a=i==1?4:h[d-2][i-1],b=h[d-1][i],c=(i+1>t)?0:h[d][i+1];
    if(t-1==0&&i+1==1)c=1;
    int v=tab[a][b][c]; if(v<0)return{a,b,c}; h[d][i]=v; if(v==4)return{-2,0,0};}
  return{-1,0,0};}
static K3 nextl(){ // ライン長 2,3,... の順
  for(int n=2;n<=14;n++){vector<int>x(n+2,0),y;x[0]=x[n+1]=4;x[1]=1;
    // 半直線部分を先に
    K3 q=nexth(min(maxd,2*n-2)); if(q[0]!=-1)return q;
    for(int t=1;t<=2*n-2;t++){y=x;for(int i=1;i<=n;i++){int v=tab[x[i-1]][x[i]][x[i+1]];if(v<0)return{x[i-1],x[i],x[i+1]};if(v==4&&t<2*n-2)return{-2,0,0};y[i]=v;}
      if(t==2*n-2)break; x=y;}}
  return nexth(maxd);}
static void rec(int d,double w){
  if(timeout_||found)return;
  if(now()-t0>LIM){timeout_=true;return;}
  if(!knuth&&d==D&&(cnt++%MM)!=R)return;
  nodes++;
  if(getenv("SHOW")&&d>=atoi(getenv("SHOW"))){printf("PATH d=%d closed=%d:",d,nexth(maxd)[0]==-1);for(int a:as){int k=(a-1)/5,v=(a-1)%5;for(int x=0;x<5;x++)for(int y=0;y<4;y++)for(int z=0;z<5;z++)if(Tv[x][y][z]==k*5+1)printf(" %c%c%c%c","QGAB#"[x],"QGAB"[y],"QGAB#"[z],"QGABF"[v]);}puts("");fflush(stdout);}
  K3 q=ORD?nextl():nexth(maxd);
  bool full=q[0]<0;
  for(int a:as)s.assume(a);
  if(!full)s.limit("conflicts",d<D&&!knuth?B/4:B);
  int r=s.solve();
  if(r==20){leaves++;hist[d]++;if(knuth||d>=D||R==0)frac+=w;return;}
  if(r==10){found=true;printf("SAT:");for(int a=0;a<5;a++)for(int b=0;b<4;b++)for(int c=0;c<5;c++)if(Tv[a][b][c])for(int v=0;v<5;v++)if(s.val(Tv[a][b][c]+v)>0)printf(" %c%c%c%c","QGAB#"[a],"QGAB"[b],"QGAB#"[c],"QGABF"[v]);puts("");return;}
  if(full){printf("時間切れの完全 germ\n");return;}
  int&e=tab[q[0]][q[1]][q[2]];int base=Tv[q[0]][q[1]][q[2]];
  if(knuth){int v=rng()%5;e=v;as.push_back(base+v);rec(d+1,w*5);as.pop_back();e=-1;return;}
  for(int v=0;v<5;v++){ if(v==4&&0)continue; e=v;as.push_back(base+v);rec(d+1,w/5);as.pop_back();}
  e=-1;}
int main(int c,char**v){
  B=atoi(v[2]);ORD=atoi(v[3]);D=atoi(v[4]);R=atoi(v[5]);MM=atoi(v[6]);LIM=atof(v[7]);
  int nv;t0=now(); if(const char*e=s.read_dimacs(v[1],nv,1)){puts(e);return 1;}
  int k=1;memset(tab,-1,sizeof tab);
  for(int a=0;a<5;a++)for(int b=0;b<4;b++)for(int cc=0;cc<5;cc++)if(!(a==4&&cc==4)){Tv[a][b][cc]=k;k+=5;}
  tab[0][0][0]=0;tab[0][0][4]=0;
  if(c>8){knuth=true;rng.seed(atoi(v[8]));double sum=0;int n=0;
    while(now()-t0<LIM){frac=0;as.clear();memset(tab,-1,sizeof tab);tab[0][0][0]=tab[0][0][4]=0;double a=now();long nn=nodes;rec(0,1);if(found)break;if(timeout_)break;n++;sum+=frac;printf("葉の推定 %.0f 深さ%ld %.1fs\n",frac,nodes-nn-1,now()-a);fflush(stdout);}
    printf("平均 %.3g (%d本)\n",n?sum/n:0,n);return 0;}
  rec(0,1);
  printf("%s r=%d/%d D=%d leaves=%ld nodes=%ld 済み割合=%.6g %.0fs hist:",found?"SAT":timeout_?"TIMEOUT":"UNSAT",R,MM,D,leaves,nodes,frac,now()-t0);
  for(int i=0;i<100;i++)if(hist[i])printf(" %d:%ld",i,hist[i]);puts("");}
