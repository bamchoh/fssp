# 独立の確認: 証明書の予言から時刻 300000+409920 の行全体を組み立て、別に計算した実際の行と比べる
import numpy as np
a,b=[np.concatenate([[0],np.frombuffer(open(f'row_{t}','rb').read(),np.uint8)]) for t in (300000,709920)]
D=409920;Z=[(1194,78200,1952),(79403,99778,14),(99850,149640,14),(149946,299648,32)]
sh=[0,D*4//15,D//3,D//2,D]
cut=[0]+[(x+y)//2 for x,y,_ in Z]+[len(a)]
out=np.zeros(len(b),np.uint8);pos=0
for j in range(5):
    out[cut[j]+sh[j]:cut[j+1]+sh[j]]=a[cut[j]:cut[j+1]]
    if j<4:
        p=Z[j][2];lo,hi=cut[j+1]+sh[j],cut[j+1]+sh[j+1];assert (hi-lo)%p==0,(j,(hi-lo)%p)
        out[lo:hi]=np.tile(a[cut[j+1]:cut[j+1]+p],(hi-lo)//p)
print('行の長さ',len(b)-1,'予言と一致:',(out==b).all())
