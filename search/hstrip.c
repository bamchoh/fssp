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
static int code(char x){return strchr("QGAB#",x)-"QGAB#";}
int main(int n,char**v){
  if(n<5)return 1;
  unsigned char T[128];memset(T,99,128);T[0]=0;
  for(char*p=strtok(v[1]," ");p;p=strtok(0," "))T[code(p[0])*16+code(p[1])*4+code(p[2])]=p[3]=='F'?99:code(p[3]);
  int D=atoi(v[2]),W=atoi(v[3]);unsigned char*O=malloc((size_t)(D+1)*(W+1));
  int d=strip(T,D,W,O);if(d<D){fprintf(stderr,"反斜線 %d までしか決まらない\n",d);return 2;}
  FILE*f=fopen(v[4],"wb");fwrite(O,1,(size_t)(D+1)*(W+1),f);fclose(f);return 0;}
