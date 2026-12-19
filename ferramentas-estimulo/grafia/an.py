from eng import *; from toks import P
from collections import Counter,defaultdict
R=pickle.load(open('toks.pkl','rb'))
c=Counter(); capn=Counter()
for t in R:
    w=P.match(t['t'].replace('\u00ad',''))[2]
    c[w.lower()]+=1
    if w[:1].isupper(): capn[w.lower()]+=1

res={w:(n,capn[w],isla(w),*analisar(w)) for w,n in c.items() if re.search('[a-zà-ÿ]',w)}
pickle.dump(res,open('an.pkl','wb'))
from collections import Counter
print(Counter((r[3],r[2]) for r in res.values()))
def show(t,la): 
    return ' '.join(f'{w}>{r[4]}'+(f':{r[0]}' if r[0]>1 else '') for w,r in sorted(res.items(),key=lambda x:-x[1][0]) if r[3]==t and r[2]==la and r[1]<r[0] and w!=r[4])
for t in('nada','hif','cola'): print('##',t); print(show(t,False))
