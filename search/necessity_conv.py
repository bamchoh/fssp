# germ の一覧（logs/germs_c*.txt の形式）を、番号（0始まり）ごとの数字の表に直す: python necessity_conv.py 一覧 出力先
import sys
M={'Q':0,'G':1,'A':2,'B':3,'C':4,'#':7}
src,outd=sys.argv[1:3]
import os;os.makedirs(outd,exist_ok=True)
for i,l in enumerate(x for x in open(src) if x.strip()):
    with open(f'{outd}/{i}.txt','w') as f:
        for x in l.strip().split(','):
            if x[4] in 'F#' : continue
            f.write(' '.join(str(M[c]) for c in x[:3])+f' {M[x[4]]}\n')
