# Draw the ideal (continuous) geometry of the two delay paths of layer-a2e: python fig-a2e-schema.py out.svg
# s = 0 (Sx at the right end), e = 8, u = 2e+1 (Ua at the right end)
import sys
e=8; u=2*e+1
def panel(ret, title, ox):
    SX, ST = 30, 9          # px per cell, px per step
    W = 8                   # cells shown left of r
    X = lambda x: ox + 40 + (W - x) * SX    # x = distance left of r
    Y = lambda t: 60 + t * ST
    o=[f'<text x="{ox+40}" y="22" font-size="15" fill="#191919">{title}</text>',
       f'<line x1="{X(0)}" y1="{Y(-2)}" x2="{X(0)}" y2="{Y(34)}" stroke="#191919" stroke-width="1.2"/>',
       f'<text x="{X(0)+4}" y="{Y(-1)}" font-size="13" fill="#666">右端</text>',
       f'<text x="{X(8)}" y="{Y(-1)}" font-size="13" fill="#666">← 区間の中（左）　　時刻は下向き</text>']
    def seg(x0,t0,x1,t1,col,dash='',w=2):
        return f'<line x1="{X(x0):.1f}" y1="{Y(t0):.1f}" x2="{X(x1):.1f}" y2="{Y(t1):.1f}" stroke="{col}" stroke-width="{w}"{dash}/>'
    def lab(x,t,s,col,dx=6,anchor='start'):
        return f'<text x="{X(x)+dx:.1f}" y="{Y(t)+4:.1f}" font-size="14" font-style="italic" fill="{col}" text-anchor="{anchor}" stroke="#fff" stroke-width="3" paint-order="stroke">{s}</text>'
    def dot(x,t,s,anchor='end',dx=-8):
        return f'<circle cx="{X(x):.1f}" cy="{Y(t):.1f}" r="4" fill="#191919"/>'+lab(x,t,s,'#191919',dx,anchor).replace('font-style="italic" ','')
    def tick(t,s):
        return f'<line x1="{X(0)}" y1="{Y(t)}" x2="{X(0)+6}" y2="{Y(t)}" stroke="#191919"/><text x="{X(0)+10}" y="{Y(t)+4}" font-size="13" fill="#191919">{s}</text>'
    P,O,B,G='#8a5cc2','#f47230','#257de0','#d6336c'
    tmax=34
    if ret >= u:
        tk=u*5/4; xk=tk/5            # gm meets y: mark
        o+=[seg(0,0,xk,tk,P,' stroke-dasharray="6 4"'), lab(xk*0.5,tk*0.5,'y (1/5)',P,-8,'end'),
            seg(0,u,xk,tk,O), lab(xk*0.45,u+xk*0.45,'gm',O,6),
            seg(xk,tk,xk,ret+xk,'#191919',' stroke-dasharray="2 3"',1.5),
            dot(xk,tk,'印'),
            seg(0,ret,xk,ret+xk,O), lab(xk*0.5,ret+xk*0.5,'rho',O,6),
            seg(xk,ret+xk,0,ret+2*xk,B), lab(xk*0.5,ret+1.5*xk,'rhoR',B,-8,'end')]
        back=ret+2*xk
    else:
        tc=5*ret/4; xc=tc/5             # rho catches y
        tm=(3*u+xc*3+tc)/4; xm=tm-u     # gm meets w
        tm=(3*(u)+3*xc+tc)/4; xm=tm-u
        o+=[seg(0,0,xc,tc,P,' stroke-dasharray="6 4"'), lab(xc*0.5,tc*0.5,'y (1/5)',P,-8,'end'),
            seg(xc,tc,xc+1.6,tc+8,P,' stroke-dasharray="2 4"',1.2),
            seg(0,ret,xc,tc,O), lab(xc*0.5,ret+xc*0.5,'rho',O,6),
            dot(xc,tc,'追いつく'),
            seg(xc,tc,xm,tm,G,' stroke-dasharray="6 4"'), lab((xc+xm)/2,(tc+tm)/2,'w (1/3)',G,-8,'end'),
            seg(0,u,xm,tm,O), lab(xm*0.4,u+xm*0.4,'gm',O,8),
            dot(xm,tm,'会う'),
            seg(xm,tm,0,tm+xm,B), lab(xm*0.5,tm+xm*0.5,'rhoR',B,-8,'end')]
        back=tm+xm
    o+=[tick(0,'s: Sx が着く'), tick(ret,'対が戻る'), tick(u,'Ua が通る (s+2e+1)'),
        f'<line x1="{X(0)-10}" y1="{Y(back)}" x2="{X(0)+6}" y2="{Y(back)}" stroke="#191919" stroke-width="3"/>',
        f'<text x="{X(0)+10}" y="{Y(back)+4}" font-size="13" font-weight="bold" fill="#191919">解凍 = 対が戻った時刻 + e</text>']
    return o, back
o=['<svg xmlns="http://www.w3.org/2000/svg" width="880" height="400" font-family="Helvetica, Arial, sans-serif">','<rect width="880" height="400" fill="#fff"/>']
a,b1=panel(20,'(a) 対が Ua より後に戻る: 印の道',0)
b,b2=panel(12,'(b) 対が Ua より先に戻る: w の道',430)
o+=a+b+['</svg>']
open(sys.argv[1],'w',encoding='utf-8').write('\n'.join(o))
print('return-after-ret: a', b1-20, 'b', b2-12, '(e =',e,')')
