// Left-border lemma (arXiv 2611.11080, Lemma 4.1) for general s, on the deterministic half-line of each germ
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <iostream>
#include <vector>
using namespace std;
int main(int c,char**a){int D=atoi(a[1]);int W=D/2+4;vector<unsigned char> A((size_t)(D+1)*W);auto C=[&](int t,int i)->unsigned char&{return A[(size_t)t*W+i];};string p;
 while(cin>>p){signed char d[5][4][5];memset(d,-1,sizeof d);d[0][0][0]=0;fill(A.begin(),A.end(),0);C(0,1)=1;for(int t=0;t<=D;t++)C(t,0)=4;int k=0;bool und=false;int DD=D;
  for(int m=2;m<=D&&!und;m++)for(int t=max(1,(m-1)/2);t<m;t++){int i=m-t;if(i>t+1)continue;signed char&v=d[C(t-1,i-1)][C(t-1,i)][C(t-1,i+1)];
    if(v<0){if(k<(int)p.size())v=p[k++]-'0';else{und=true;DD=m-1;break;}}C(t,i)=v;}
  bool f=false;
  for(int s=1;s<=3&&!f;s++){long b=1;for(int j=0;j<2*s;j++)b*=4;
   for(int l=1;l<=64&&!f;l++){long Y=s+b*l+1;if(2*(Y+s)-2>DD)break;
    for(int n=Y+s;2*n-2<=DD;n++){bool ok=true;
     for(int y=s;y+l<=Y&&ok;y++)ok=C(2*n-2-y,y)==C(2*n-2-y-l,y+l);
     for(int y=s;y+l<=Y-1&&ok;y++)ok=C(2*n-3-y,y)==C(2*n-3-y-l,y+l);
     if(ok){printf("%s EXCLUDED n=%d s=%d l=%d Y=%ld\n",p.c_str(),n,s,l,Y);f=true;break;}}}}
  if(!f)printf("%s open (half-line determined to t+i=%d%s)\n",p.c_str(),DD,und?", then free":"");fflush(stdout);}}
