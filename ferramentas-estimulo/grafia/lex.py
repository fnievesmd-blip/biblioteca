import re,pickle
from collections import defaultdict
B='/home/claude/lex/node_modules/dictionary-pt/index'
sfx=defaultdict(list); pfx=defaultdict(list)
for l in open(B+'.aff',encoding='utf-8'):
    p=l.split()
    if len(p)>=5 and p[0] in('SFX','PFX'):
        add=p[3].split('/')[0]
        if '-' in add: continue
        add='' if add=='0' else add; st='' if p[2]=='0' else p[2]
        (sfx if p[0]=='SFX' else pfx)[p[1]].append((st,add,re.compile((p[4]+'$') if p[0]=='SFX' else '^'+p[4]) if p[4]!='.' else None))
words=set()
for l in open(B+'.dic',encoding='utf-8').read().split('\n')[1:]:
    l=l.split('\t')[0].strip()
    if not l: continue
    w,_,f=l.partition('/')
    words.add(w)
    for ch in f.split()[0] if f else '':
        for st,add,c in sfx.get(ch,()):
            if w.endswith(st) and (c is None or c.search(w)): words.add((w[:-len(st)] if st else w)+add)
print(len(words))
pre=0
for l in open(B+'.dic',encoding='utf-8').read().split('\n')[1:]:
    l=l.split('\t')[0].strip()
    w,_,f=l.partition('/'); f=f.split()[0] if f else ''
    ps=[(st,add,c) for ch in f for st,add,c in pfx.get(ch,())]
    if not ps: continue
    fs={w}|{(w[:-len(st)] if st else w)+add for ch in f for st,add,c in sfx.get(ch,()) if w.endswith(st) and (c is None or c.search(w))}
    for st,add,c in ps:
        if c and not c.search(w): continue
        for x in fs: words.add(add+(x[len(st):] if st else x)); pre+=1
print('prefixos',pre,len(words))
pt={w for w in words if '-' not in w and ' ' not in w}
la=set()
for l in open('/home/claude/lex/node_modules/dictionary-la/index.dic',encoding='utf-8').read().split('\n')[1:]:
    la.add(l.partition('/')[0].strip().lower())
print(len(la),'est' in la,'omnium' in la,'misericordiam' in la)
pickle.dump((pt,la),open('lex.pkl','wb'))
for w in 'refere reparar impossível desapareceu desculpa república peior resolver perguntou amigas haviam maldade dois dous cousa cousas noute pecador disseram amássemos saísse esforçado'.split(): print(w,w in pt)
