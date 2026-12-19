# separa latim / castelhano de português por Viterbi
import pickle,re
from eng import *; from toks import P
R=pickle.load(open('toks.pkl','rb')); res=pickle.load(open('an.pkl','rb'))
LF=set("et & est non in ad ut cum qui quæ quod quia sed enim nec neque ac atque vel si ejus eius suum suam sua tuum tuam meum meam mihi tibi sibi me te se de ex ab sunt erat esse hoc hæc hic illud ille illa per pro sub super inter propter deus dei deo domini dominus".split())
PF=set("que o os as um hum huma do dos da das no na nos nas em com por para he não naõ sua seu mais como se lhe e ou ao aos á ás foi era este esta isto esse".split())
def em(w):
    """custo (pt, la)"""
    w=w.lower()
    if not w: return (0,0)
    if '\u00ad' in w: w=w.replace('\u00ad','')
    r=res.get(w); ptc=.0
    if r is None: return (0,0)
    k=r[3]; c=r[5][0][1] if r[5] else 9; zz=z(r[4])
    if w in('&c',): return (0,0)
    L=r[2] or bool(re.search('[æœ]',w)) or w in LF
    if re.search('[õãçáéêó]',w) and not re.search('[æœ]',w): return (0,4)
    if w in PF and w not in LF: return (0,3 if not L else 2)
    good=(k in('ok','cl','hif') and c<=1.0 and zz>1.5) or k=='cl'
    if good and L:
        if w in('et','est','non','enim','&','quod','quæ','qui','ejus','sunt','sed','ut','cum','quia','ad','nec','vel'): return (3,0)
        return (.3,.5) if c<.2 else (1.2,.3)
    if good: return (0,1.6)
    if L: return (2.2,0)
    return (.6,.6)
def marca(R):
    W=[P.match(t['t'])[2] for t in R]; E=[em(w) for w in W]
    SW=3.2; a,b=0,SW; bp=[]
    for (p,l),t in zip(E,R):
        a2=min((a,0),(b+SW,1)); b2=min((b,1),(a+SW,0)); bp.append((a2[1],b2[1])); a,b=a2[0]+p,b2[0]+l
    s=0 if a<=b else 1; out=[0]*len(R)
    for i in range(len(R)-1,-1,-1): out[i]=s; s=bp[i][s]
    return out
if __name__=='__main__':
    m=marca(R); i=0; n=0
    while i<len(R):
        if m[i]:
            j=i
            while j<len(R) and m[j]: j+=1
            n+=1; t=[x['t'] for x in R[i:j]]
            print(R[i]['n'],'|',R[i-1]['t'],'[',' '.join(t) if len(t)<9 else ' '.join(t[:4]+['…']+t[-4:]),']',R[j]['t'] if j<len(R) else ''); i=j
        else: i+=1
    print(n,sum(m))
