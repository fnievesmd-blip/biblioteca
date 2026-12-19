import pickle,re,unicodedata
from functools import lru_cache
from wordfreq import zipf_frequency
pt,la=pickle.load(open('lex.pkl','rb')); la=pickle.load(open('la.pkl','rb'))
EXTRA=set("cousa cousas mui coisa antojos desatino saráo noute".split())
ptl={w for w in pt if w==w.lower()}|EXTRA|{'a','o','e','é','à','às','há','hão'}
cap={w.lower() for w in pt if w!=w.lower()}
def sa(w): # sem acento, mantendo ç e til nasal como marca
    out=''
    for ch in w:
        if ch in 'çãõ': out+={'ç':'ç','ã':'ã','õ':'õ'}[ch]
        else: out+=''.join(c for c in unicodedata.normalize('NFD',ch) if unicodedata.category(c)!='Mn')
    return out
idx={}
for w in ptl: idx.setdefault(sa(w),[]).append(w)
nla=lambda x:x.lower().replace('v','u').replace('j','i').replace('æ','ae').replace('œ','oe')
def z(w): return zipf_frequency(w,'pt')
def isla(w):
    x=nla(sa(w)); 
    return x in la or (x.endswith('que') and x[:-3] in la) or (x.endswith(('ue','ne')) and x[:-2] in la)
# regras (regex, troca, custo); aplicadas em cadeia
R=[(r'([lptfcnmdgb])\1',r'\1',.1),(r'ph','f',.1),(r'th','t',.1),(r'rh','r',.1),(r'ch(?=[rlaou])','c',.3),(r'ch(?=[ei])','qu',.3),(r'y','i',.1),
(r'ct',r't',.3),(r'ct',r'ç',.9),(r'cç','ç',.3),(r'cc','c',.1),(r'pt','t',.5),(r'pç','ç',.3),(r'mn','n',.4),(r'gm','m',.5),(r'gn','n',.6),(r'sc(?=[ei])','c',.3),(r'(?<=[eé])sc','sc',9),
(r'^h','',.3),(r'(?<=[aeiou])h(?=[aeiou])','',.2),(r'^(?=[aeiou])','h',.6),(r'z(?=[aeiou])','s',.4),(r'(?<=[aeiou])s(?=[aeiou])','z',.5),(r'z$','s',.4),(r's$','z',.5),
(r'ss','ç',.8),(r'ç','ss',.8),(r'ç','c',.5),(r'^c(?=[ei])','s',.9),(r's(?=[ei])','c',.9),(r'c(?=[ei])','s',.9),(r'c(?=[ei])','ss',.9),(r'ss(?=[ei])','c',.9),(r'^ç','s',.5),(r'(?<=[nrl])s','ç',.9),(r'(?<=[nrl])ç','s',.9),
(r'g(?=[ei])','j',.4),(r'j(?=[ei])','g',.5),(r'x','ch',.9),(r'ch','x',.9),(r'x(?=[ei])','s',1),(r's','x',1.1),(r'x','s',1.1),(r'x','cs',1.2),
(r'ea(s?)$',r'eia\1',.2),(r'eo(s?)$',r'eio\1',.4),(r'eo$','eu',.2),(r'io$','iu',.3),(r'ao$','au',.3),(r'ao(s)$',r'au\1',.3),(r'eos$','eus',.3),
(r'oens$','ões',.1),(r'aens$','ães',.1),(r'aõ$','ão',.1),(r'aõ$','am',.2),(r'ão$','am',.25),(r'áõ$','ão',.05),(r'(?<=[áéêíô]r)aõ$','am',.02),(r'aõs$','ãos',.1),(r'oem$','õe',.2),(r'oem$','õem',.2),(r'aes$','ais',.2),(r'oes$','óis',.3),(r'ues$','uis',.3),(r'ãa(s?)$',r'ã\1',.1),(r'ũa',r'uma',.1),
(r'ays$','ais',.1),(r'm(?=[^pbaeiouyàáéêíóôúâãõ]|$)','n',.5),(r'n(?=[pb])','m',.3),(r'qu(?=[o])','c',.3),(r'^i(?=n|m)','e',1.3),(r'^e(?=n|m)','i',1.3),(r'^de','di',1.4),(r'^di','de',1.4),(r'i','e',1.6),(r'e','i',1.6),(r'o','u',1.6),(r'u','o',1.6),(r'ou','oi',2.2),
(r'^(?=s[pct])','e',.8),(r'uo','vo',2),(r'ei','e',1.6),(r'(?<=[aeo])i(?=[aeo])','',1.8),(r'ã(?!o|e|$)','an',.6),(r'r(?=[aeiou])','rr',1.8)]
R=[(re.compile(a),b,c) for a,b,c in R]
OCR=[(r'f','s',1.5),(r's','f',2),(r'h','b',2),(r'b','h',2),(r'e','c',2),(r'c','e',2),(r'l','t',2.2),(r't','l',2.2),(r'r$','s',1.6),(r'u','n',2),(r'n','u',2),(r'i','l',2.2),(r'l','i',2.2),(r'^i','l',1.8),(r'^j','l',2),(r'm','n',2.2),(r'ó$','õ',1),(r'í','i',1)]
OCR=[(re.compile(a),b,c) for a,b,c in OCR]
def achar(x):
    return [w for w in idx.get(sa(x),())]
def acento_custo(a,b):
    # a: grafia tentada, b: do dicionário; respeita acento que o original já tem
    c=0
    for p,q in zip(a,b):
        if p!=q: c+= .05 if p in 'aeiou' else (.1 if sa(p)==sa(q) and q not in 'aeiou' else .5)
    return c
@lru_cache(None)
def cands(w,ocr=False,lim=2.2):
    w=re.sub('a[óôòõñ]$','aõ',w); w=w.replace('ò','o').replace('è','e').replace('ì','i').replace('ù','u')
    best={w:0}; fila=[(0,w)]; res={}
    regras=R+(OCR if ocr else [])
    passos=0
    while fila and passos<400:
        fila.sort(); c,x=fila.pop(0); passos+=1
        for m in achar(x):
            k=c+acento_custo(x,m)
            if k<res.get(m,9): res[m]=k
        for a,b,k in regras:
            if c+k>lim: continue
            for m in a.finditer(x):
                y=x[:m.start()]+m.expand(b)+x[m.end():]
                if c+k<best.get(y,9): best[y]=c+k; fila.append((c+k,y))
    # nota: custo menos frequência
    return sorted(((round(k-.22*z(m),2),round(k,2),m) for m,k in res.items()))[:6]

CL=re.compile(r"^(.{2,}?)(-?)(lh[eao]s?|mos?|mas?|me|te|tos?|ta|se|nos|vos|ll[oa]s?|-l[oa]s?|-n?[oa]s?)$")
PR=lambda p:p.replace('ll','l') if p.startswith('ll') else p.lstrip('-')
def verbo(b): return True
def analisar(w,cap=False):
    """(tipo, resultado, alternativas)"""
    hif='-' in w
    cs=cands(w) if not hif else []
    if cs and cs[0][1]<=1.0 and z(cs[0][2])>=1.2: return 'ok',cs[0][2],cs
    cl=None
    m=CL.match(w)
    if m and (hif or m[3] not in('ma','mas','to','ta','tos','mo','mos')):
        b,h,p=m.groups(); enc=PR(p)
        extra=''
        m2=re.match(r'^(.{3,})-?(se|lhe|no-lo)$',b) if enc not in('se',) else None
        if enc[0]=='l' and enc[1]!='h':   # cortalla -> cortá-la
            bc=[(c[0],c[1],c[2]) for v in 'r' for c in cands(b+v) if c[2].endswith('r')]
            if bc:
                f=bc[0][2][:-1]; f=f[:-1]+{'a':'á','e':'ê','i':'í' if f[-2:-1] in 'aeou' and f[-3:-1] not in('gu','qu') else 'i','o':'ô','ô':'ô'}.get(f[-1],f[-1]); cl=(bc[0][1],f+'-'+enc)
        else:
            bc=[c for c in cands(b) if c[1]<=1.2] or (cands(b+'s') if enc=='nos' else [])
            if bc: cl=(bc[0][1],bc[0][2]+'-'+enc)
    if cl and cl[0]<=1.1 and (hif or not cs or cs[0][1]>cl[0]+.3 or z(cs[0][2])<2): return 'cl',cl[1],cs
    if cs: return ('ok' if cs[0][1]<=1.0 else 'fraco'),cs[0][2],cs
    if hif:
        ps=[cands(x) for x in w.split('-')]
        if all(ps): return 'hif','-'.join(p[0][2] for p in ps),[]
    if re.match('[oae][a-zà-ÿ]{3}',w):
        c2=[c for c in cands(w[1:]) if c[1]<=.6 and z(c[2])>2]
        if c2: return 'cola',w[0]+' '+c2[0][2],[]
    c3=cands(w,True,3)
    if c3: return 'ocr',c3[0][2],c3
    return 'nada',w,[]
