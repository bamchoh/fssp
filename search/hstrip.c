// 半直線の左端の帯（反斜線 d = 0..D、位置 1..W）を計算する。
// コマンド: hstrip "GQQA GQAG ..." D W OUT   （#=境界。遷移表にない近傍か F が出たら終了コード 2）
// 共有ライブラリ: int strip(T, D, W, O)       （戻り値は、遷移表だけで完全に決まる最大の反斜線）
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int strip(const unsigned char*T,int D,int W,unsigned char*O){
  int D0=D;unsigned char*x=calloc(D+8,1),*y=calloc(D+8,1),*fx=x,*fy=y;
  memset(O,255,(size_t)(D+1)*(W+1));
  x[0]=4;y[0]=4;x[1]=1;for(int i=1;i<=W&&i<=D;i++)O[(size_t)i*(W+1)+i]=x[i];
  for(int t=1;t<D;t++){int m=t+1<D-t?t+1:D-t;if(m<1)break;unsigned char bad=0;
    for(int i=1;i<=m;i++){y[i]=T[(x[i-1]*16+x[i]*4+x[i+1])&127];bad|=y[i]>3;}
    if(bad)for(int i=1;i<=m;i++)if(y[i]>3){D=t+i-1;break;}
    y[m+1]=0;                              // m=t+1 なら光円錐の外。m=D-t なら以後使われない
    for(int i=1;i<=W&&t+i<=D;i++)O[(size_t)(t+i)*(W+1)+i]=i<=t+1?y[i]:0;
    unsigned char*z=x;x=y;y=z;}
  free(fx);free(fy);(void)D0;return D;}
// 反斜線 D までに使う遷移に印を付ける。扇の位置 M（反斜線 d のセル i が M[d*(D+1)+i]、2 は条件なし）と食い違うか、
// 未定義・F が出たら、その反斜線までで止める。最初の未定義の近傍+1 を used[100] に入れる（なければ 0）。戻り値は最後まで進めた反斜線。反斜線の順に調べる（メモリ O(D)）。
int walk(const unsigned char*T,const unsigned char*mark,int D,const unsigned char*M,int MD,unsigned char*used){
  unsigned char*a=calloc(D+8,1),*b=calloc(D+8,1),*c=calloc(D+8,1),*fa=a,*fb=b,*fc=c;   // d-2, d-1, d
  b[1]=1;int d;                                    // 反斜線 1: (0,1)=G
  for(d=2;d<=D;d++){int bad=0,top=(d+1)/2;          // i <= t+1
    memset(c+top+1,0,d-top+2>0?(d-top+2<D+7-top?d-top+2:D+7-top):0);
    for(int i=top;i>=1;i--){int t=d-i;if(t==0){c[i]=i==1;continue;}
      int k=((i==1?4:a[i-1])*16+b[i]*4+c[i+1])&127;used[k]=1;unsigned char v=T[k];
      if(v>3){used[k]=v!=99;used[100]=v==99?k+1:0;bad=1;break;}
      c[i]=v;if(M&&d<=MD&&M[d*(MD+1)+i]<2&&mark[v]!=M[d*(MD+1)+i]){bad=1;break;}}
    if(bad)break;
    unsigned char*z=a;a=b;b=c;c=z;}
  free(fa);free(fb);free(fc);return d-1;}
// 値のわからないセル（5）を残したまま反斜線 D まで計算し、入力がすべてわかっている未定義の近傍を集める。
// 扇の印が1状態 g だけのとき、印のセルは入力がわからなくても g と決まる。そこから決まる遷移は T に書き込む。
// 戻り値: -1 = 矛盾、それ以外 = out に入れた近傍の数（反斜線の順、重複なし、最大 cap）。*full は、わからないセルがなければ 1。
int frontier(unsigned char*T,const unsigned char*mark,int g,int D,const unsigned char*M,int MD,int*out,int cap,int*full){
  unsigned char seen[128];int ch=1,n=0;
  while(ch){ch=0;n=0;*full=1;memset(seen,0,128);
    static __thread unsigned char B[3][4096];unsigned char*a=B[0],*b=B[1],*c=B[2];memset(B,0,sizeof B);b[1]=1;
    for(int d=2;d<=D;d++){int top=(d+1)/2;for(int i=top+1;i<=D/2+3;i++)c[i]=0;
      for(int i=top;i>=1;i--){int l=i==1?4:a[i-1],m=b[i],r=c[i+1],w=d<=MD?M[d*(MD+1)+i]:2,v=5;
        if(l<5&&m<5&&r<5){int k=l*16+m*4+r;v=T[k];
          if(v==98)return -1;
          if(v==99){v=5;if(w==1){v=T[k]=g;ch=1;}else if(!seen[k]){seen[k]=1;if(n<cap)out[n++]=k;}}
          else if(w<2&&mark[v]!=w)return -1;}
        else if(w==1)v=g;
        if(v==5)*full=0;
        c[i]=v;}
      unsigned char*z=a;a=b;b=c;c=z;}}
  return n;}
static int code(char x){return strchr("QGAB#",x)-"QGAB#";}
int main(int n,char**v){
  if(n<5)return 1;
  unsigned char T[128];memset(T,99,128);T[0]=0;
  for(char*p=strtok(v[1]," ");p;p=strtok(0," "))T[code(p[0])*16+code(p[1])*4+code(p[2])]=p[3]=='F'?99:code(p[3]);
  int D=atoi(v[2]),W=atoi(v[3]);unsigned char*O=malloc((size_t)(D+1)*(W+1));
  int d=strip(T,D,W,O);if(d<D){fprintf(stderr,"反斜線 %d までしか決まらない\n",d);return 2;}
  FILE*f=fopen(v[4],"wb");fwrite(O,1,(size_t)(D+1)*(W+1),f);fclose(f);return 0;}
