import re,pickle
from collections import defaultdict
B='/home/claude/lex/node_modules/dictionary-la/index'
S=defaultdict(list);P=defaultdict(list);flagtype='char'
aff=open(B+'.aff',encoding='utf-8').read()
m=re.search(r'^FLAG (\S+)',aff,re.M);print(m and m[1])
for l in aff.split('\n'):
    p=l.split()
    if len(p)>=4 and p[0] in('SFX','PFX') and not(p[2] in 'YN' and p[3].isdigit()):
        add=p[3].split('/')[0];add='' if add=='0' else add;st='' if p[2]=='0' else p[2];c=p[4] if len(p)>4 else '.'
        S[p[1]].append((st,add,None if c=='.' or p[0]=='PFX' else re.compile(c+'$')))if p[0]=='SFX' else None
w=set()
for l in open(B+'.dic',encoding='utf-8').read().split('\n')[1:]:
    a,_,f=l.strip().partition('/');w.add(a.lower())
    fl=f.split()[0] if f else ''
    fl=re.findall('..',fl) if m and m[1]=='long' else fl.split(',') if m and m[1]=='num' else fl
    for ch in fl:
        for st,add,c in S.get(ch,()):
            if a.endswith(st) and(c is None or c.search(a)): w.add(((a[:-len(st)] if st else a)+add).lower())
n=lambda x:x.replace('v','u').replace('j','i').replace('æ','ae').replace('œ','oe')
w={n(x) for x in w}
print(len(w),[x in w for x in 'omnium misericordiam iustitiam dominus peccatorum sicut facit'.split()])
pickle.dump(w,open('/home/claude/w/la.pkl','wb'))
