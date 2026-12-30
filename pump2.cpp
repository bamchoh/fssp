#include <cstdio>
#include <cstring>
#include <string>
#include <iostream>
#include <vector>
#include <cstdlib>
using namespace std;
int main(int c,char**a){int Q=atoi(a[1]),D=2*Q-2,W=D/2+4;string p;vector<vector<unsigned char>> all;
 while(cin>>p){vector<unsigned char>A((size_t)(D+1)*W,0);auto C=[&](int t,int i)->unsigned char&{return A[(size_t)t*W+i];};signed char d[5][4][5];memset(d,-1,sizeof d);d[0][0][0]=0;C(0,1)=1;for(int t=0;t<=D;t++)C(t,0)=4;int k=0;
  for(int m=2;m<=D;m++)for(int t=max(1,(m-1)/2);t<m;t++){int i=m-t;if(i>t+1)continue;signed char&v=d[C(t-1,i-1)][C(t-1,i)][C(t-1,i+1)];if(v<0){if(k>=(int)p.size()){puts("undef");return 1;}v=p[k++]-'0';}C(t,i)=v;}
  long bad=0;int bn=0,bq=0;
  for(int q=5;q<=Q&&!bad;q++)for(int n=4;n<q;n++){bool e=true;for(int j=1;j<=n/2&&e;j++)e=C(n-3+j,n-j)==C(q-3+j,q-j)&&C(n-2+j,n-j)==C(q-2+j,q-j);
   if(e&&(n&1)){int j=(n+1)/2;e=C(n-3+j,n-j)==C(q-3+j,q-j);}if(e){bad=1;bn=n;bq=q;break;}}
  printf("%s Q=%d %s %d %d\n",p.c_str(),Q,bad?"PUMP CONTRADICTION":"no contradiction",bn,bq);
  // smallest n (cone) never repeated is informative
  all.push_back(A);}
 int diff=0;for(int t=1;t<=D/2;t++)for(int i=1;i<=t+1&&i<W&&t+i<=D;i++){int x=all[0][(size_t)t*W+i],y=all[1][(size_t)t*W+i];int m=x==1?2:x==2?3:x;if(m!=y)diff++;}
 printf("relabel G->A, A->B for t>=1: mismatches %d\n",diff);}
