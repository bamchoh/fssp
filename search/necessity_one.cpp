// 1つの長さ n の左端語 w_n[s..] の「入れ子の境界」の最大の深さ (KMP). usage: one rule k n1 [n2 ...] 昇順
#include <bits/stdc++.h>
using namespace std;
int main(int c,char**a){ifstream f(a[1]);int k=atoi(a[2]);vector<int>ns;for(int i=3;i<c;i++)ns.push_back(atoi(a[i]));
 vector<unsigned char>T(512,99);int p,q,r,v;while(f>>p>>q>>r>>v)T[p*64+q*8+r]=v;T[0]=0;int N=ns.back();
 vector<unsigned char>X(N+9,0),Y=X,Z=X;unsigned char*x=X.data(),*y=Y.data(),*z=Z.data();y[1]=1;x[0]=y[0]=z[0]=7;size_t ni=0;
 for(int cc=2;cc<=2*N-2;cc++){int m=(cc+1)/2;unsigned w=0;z[m+1]=0;
  for(int i=m;i>=1;i--){w=T[x[i-1]*64+y[i]*8+w];if(w==99){printf("undef c=%d i=%d\n",cc,i);return 0;}z[i]=w;}
  while(ni<ns.size()&&cc==2*ns[ni]-2){int n=ns[ni++];
   for(int s=1;s<=5;s++){vector<int>g;for(int j=s;j<=n-s-1;j++)g.push_back(y[j]*64+z[j]*8+z[j+1]);
    int L=g.size();vector<int>fl(L+1,0),d(L+1,0);int best=0,at=0;d[1]=1;
    unsigned long long K=1;for(int i=0;i<2*s;i++)K*=k-1;int first=0;
    for(int i=1,j=0;i<L;i++){while(j&&g[i]!=g[j])j=fl[j];if(g[i]==g[j])j++;fl[i+1]=j;d[i+1]=d[j]+1;if(d[i+1]>best)best=d[i+1],at=i+1;if(!first&&(unsigned long long)best>K)first=i+1;}
    printf("n=%d s=%d chain=%d K=%llu%s; ",n,s,best,K,first?" REFUTED":"");if(first)break;}
   puts("");fflush(stdout);}
  unsigned char*t=x;x=y;y=z;z=t;x[0]=y[0]=z[0]=7;}
}
