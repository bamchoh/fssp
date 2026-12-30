// Half-line germ search for 5-state minimal-time FSSP (definitions: arXiv 2611.11080, Sec. 6)
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <atomic>
#include <thread>
#include <mutex>
#include <chrono>
using namespace std;
typedef unsigned long long u64;
const int M=78; int K; // L=0 G=1 A=2 B=3 border=4
struct Job{vector<signed char> ch;};
struct S{
  signed char d[5][4][5]; unsigned char C[M+2][M+3]; // C[t][i]
  u64 nodes=0; vector<u64> byc=vector<u64>(100,0); vector<vector<signed char>> germs;
  int splitDepth=-1; vector<Job>*out=nullptr; const Job*job=nullptr; vector<signed char> path;
  S(){memset(d,-1,sizeof d);d[0][0][0]=0;memset(C,0,sizeof C);C[0][1]=1;for(int t=0;t<=M;t++)C[t][0]=4;}
  bool pumpOK(int q){ // q = n'
    for(int n=4;n<q;n++){bool eq=true;
      for(int k=1;k<=n/2&&eq;k++) eq=C[n-3+k][n-k]==C[q-3+k][q-k]&&C[n-2+k][n-k]==C[q-2+k][q-k];
      if(eq&&(n&1)){int k=(n+1)/2;eq=C[n-3+k][n-k]==C[q-3+k][q-k];}
      if(eq)return false;}
    return true;}
  void go(int m,int t,int c,bool a){
    for(;;){
      if(t>m-1){ if(!(m&1)){int q=(m+2)/2; if(q>=5&&q<=40&&!pumpOK(q))return;} m++;t=1;
        if(m>M){byc[c]++;germs.push_back(path);return;} t=(m-1)/2; if(t<1)t=1; }
      int i=m-t; if(i>t+1){t++;continue;}
      int x=C[t-1][i-1],y=C[t-1][i],z=C[t-1][i+1]; signed char&v=d[x][y][z];
      bool front=(i==t+1);
      if(v<0){
        if(c==K)return;
        for(int s=front?1:0;s<=(a?3:2);s++){
          int dep=path.size();
          if(job&&dep<(int)job->ch.size()&&job->ch[dep]!=s)continue;
          if(!(job&&dep<(int)job->ch.size()))nodes++;
          path.push_back(s);
          if(out&&dep+1==splitDepth){out->push_back({path});path.pop_back();continue;}
          v=s;C[t][i]=s;go(m,t+1,c+1,a||s==2);path.pop_back();}
        v=-1;return;}
      if(front&&v==0)return;
      C[t][i]=v;t++;
    }}
};
int main(int n,char**v){K=atoi(v[1]);double lim=n>2?atof(v[2]):1e9;int sd=n>3?atoi(v[3]):7;
  vector<Job> jobs;S g;g.splitDepth=sd;g.out=&jobs;g.go(2,1,0,false);
  // shuffle so that a partial run is a random sample of jobs
  srand(1);for(size_t i=jobs.size();i>1;i--)swap(jobs[i-1],jobs[rand()%i]);
  auto t0=chrono::steady_clock::now();auto el=[&]{return chrono::duration<double>(chrono::steady_clock::now()-t0).count();};
  atomic<size_t> nx(0),dn(0);mutex mu;u64 N=g.nodes;vector<u64> by(100,0);
  vector<thread> th;for(unsigned k=0;k<thread::hardware_concurrency();k++)th.emplace_back([&]{
    for(;;){if(el()>lim)return;size_t j=nx++;if(j>=jobs.size())return;S s;s.job=&jobs[j];s.go(2,1,0,false);dn++;
      lock_guard<mutex> l(mu);N+=s.nodes;for(int i=0;i<100;i++)by[i]+=s.byc[i];if(getenv("DUMP")){for(auto&p:s.germs){for(auto c:p)putchar(48+c);puts("");}}}});
  for(auto&t:th)t.join();
  u64 tot=0;for(auto x:by)tot+=x;
  printf("c<=%d jobs %zu/%zu nodes %llu germs %llu time %.1fs |",K,(size_t)dn,jobs.size(),N,tot,el());
  for(int i=0;i<100;i++)if(by[i])printf(" c%d:%llu",i,by[i]);puts("");}
