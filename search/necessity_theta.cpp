// 深さ d の列が周期的になる時刻 theta(d) と、右端の PUMP が使える n があるか
#include <bits/stdc++.h>
using namespace std;int main(int c,char**a){ifstream f(a[1]);int H=atoi(a[2]),D=atoi(a[3]);vector<unsigned char>T(512,99);int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;T[0]=0;
 vector<string>C(D+1);vector<unsigned char>e(D+3,0),n(D+3,0);e[2]=1;
 for(int t=0;t<H;t++){for(int d=0;d<=D;d++)C[d]+=char('0'+e[d+2]);
  for(int d=0;d<=D;d++){int i=t+2-d;if(i<1){n[d+2]=0;continue;}unsigned w=T[(i==1?7:e[d+2])*64+e[d+1]*8+e[d]];if(w==99){puts("undef");return 0;}n[d+2]=w;}swap(e,n);}
 vector<long>th(D+1,-1),P(D+1,-1);
 for(int d=0;d<=D;d++){string s=C[d].substr(H/2);reverse(s.begin(),s.end());int N=s.size();vector<int>fl(N+1,0);for(int k=1,j=0;k<N;k++){while(j&&s[k]!=s[j])j=fl[j];if(s[k]==s[j])j++;fl[k+1]=j;}int p=N-fl[N];if(p>N/3)continue;P[d]=p;int t=H-1-p;while(t>=0&&C[d][t]==C[d][t+p])t--;th[d]=max(t+1,d-1);}
 for(int d:{10,30,60,100,200,300,500,800,1200,1600,2000})if(d<=D)printf("d%d p%ld th/d=%.2f; ",d,P[d],th[d]/(double)d);
 // n: すべての j<=ceil(n/2)+1 で 深さ 2j-2,2j-1 (u_-1,u_0 の文字) が時刻 n-3+j までに周期的
 long worst=0;int hit=0;for(int n=4;n<=D-3;n++){bool ok=true;long L=1;for(int j=0;j<=(n+1)/2&&ok;j++){for(int k=0;k<2;k++){int y=n-j,t=2*n-2-k-y;int d=t+1-y;if(d<0)continue;if(d>D||P[d]<0||th[d]>t)ok=false;else L=L/__gcd(L,P[d])*P[d];}}if(ok){if(!hit)printf("PUMP n=%d n'=%ld",n,n+L);hit++;}}
 printf(" | PUMP の使える n の数 %d\n",hit);}
