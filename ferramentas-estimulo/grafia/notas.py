import re,sys
from eng import isla
from grafia import latim
AB=[(r'\b[Vv]er[lf]\b','vers'),(r'\bEcclef?r?s?\b','Eccles'),(r'\bEccief\b','Eccles'),(r'\bPf(?=al)','Ps'),(r'\bRef(?=p)','Res'),(r'\bGenef\b','Genes'),(r'\bIfai','Isai'),(r'\bOfee','Osee'),(r'\bJofue','Josue'),(r'\bcafos\b','casos'),(r'\bCafos\b','Casos'),(r'\bEpift\b','Epist'),(r'\bDamafc\b','Damasc'),(r'\bBafil','Basil'),(r'\bAuguft','August'),(r'\bChryfoft','Chrysost'),(r'\bHift','Hist'),(r'\bhift','hist'),(r'\bdefp','desp'),(r'\bfua\b','sua'),(r'\bfeu\b','seu'),(r'\bfe\b','se'),(r'\bfó\b','só'),(r'\bfob','sob'),(r'\bmefm','mesm'),(r'\bdefte','deste'),(r'\befte','este'),(r'\befta','esta'),(r'\bThef','Thes'),(r'\bJoan','Joan')]
def grupo(notas):
    gs=[]
    for l in notas:
        t=' '.join(w[0] for w in l['ws'])
        if not re.search(r'[A-Za-zÀ-ÿ0-9]{2}|\d',t): continue
        if gs and l['y']-gs[-1]['yf']<50: gs[-1]['ls'].append(l); gs[-1]['yf']=l['y']
        else: gs.append({'y':l['y'],'yf':l['y'],'ls':[l]})
    for g in gs:
        s=''
        for l in g['ls']:
            t=' '.join(w[0] for w in l['ws'])
            s=s[:-1]+t if s and s[-1] in '-¬' else (s+' '+t if s else t)
        for a,b in AB: s=re.sub(a,b,s)
        s=re.sub(r'[A-Za-zÀ-ÿæœ]{4,}',lambda m: latim(m[0]) if 'f' in m[0] or 'h' in m[0] or m[0][-1]=='r' else m[0],s)
        s=re.sub(r'\.(?=[A-Za-z0-9])','. ',s); s=re.sub(r'\s+([.,;:])',r'\1',s); s=re.sub(r'[\[\]<>*^_«»"]','',s).replace('¬','').strip()
        g['t']=re.sub(r'\s+',' ',s)
    return [g for g in gs if len(g['t'])>1]

import json,unicodedata,difflib
import lang,grafia
from eng import analisar
PTK=set('que naõ da do sua desta deste esta este dos das o os foi era na no para por tinha se diz'.split())
def limpa(t):
    t=unicodedata.normalize('NFC',t)
    for a,b in AB: t=re.sub(a,b,t)
    t=re.sub(r'[A-Za-zÀ-ÿæœ]{4,}',lambda m: latim(m[0]) if re.search('[fhF]',m[0]) or m[0][-1]=='r' else m[0],t)
    t=re.sub(r'\bs(?=ect\b)','s',t); t=re.sub(r'\bfect','sect',t); t=re.sub(r'\bfol\b','fol',t)
    t=re.sub(r'(?<=[A-Za-z])\.(?=[A-Za-z0-9&])','. ',t); t=re.sub(r'(?<=\d)\.(?=[A-Za-z&])','. ',t)
    t=re.sub(r'(?<=\d) *\.? *&(?=\S)','. & ',t)
    t=re.sub(r'\s+([.,;:])',r'\1',t); t=re.sub(r'[\[\]<>*^_«»"|~\\{}]','',t).replace('¬','')
    return re.sub(r'\s+',' ',t).strip(' -/\'’`')
def moderniza(t):
    ws=t.split()
    if sum(w.lower().strip('.,;:') in PTK for w in ws)<2: return t
    from toks import P
    from fix import F,NOME
    R=[{'t':w} for w in ws]
    for w in ws:
        x=P.match(w)[2].lower()
        if x and x not in lang.res and re.search('[a-z]',x): lang.res[x]=(1,0,bool(isla(x)),*analisar(x)); grafia.res[x]=lang.res[x]
    m=lang.marca(R); out=[]
    for w,l in zip(ws,m):
        a,x,b=P.match(w).groups()
        if l or not x or re.search(r'\d',x) or b.startswith('.') and len(x)<6 or len(x)<2 and x!='á': out.append(w); continue
        n=grafia.mod(x.lower())
        if n is None: out.append(w); continue
        n=grafia.caixa(x,n) if n==n.lower() else n
        out.append(a+n+b)
    return ' '.join(out)
def junta(ls):
    s=''
    for t in ls: s=s[:-1]+t if s and s[-1] in '-¬' else (s+' '+t if s else t)
    return s
def da_margem(f,grupos=None):
    d=json.loads(f.read_text()); L=[]
    for l in d['k']:
        ws=[w for w in l['p'] if w[0].strip()]; t=' '.join(w[0] for w in ws)
        c=sum(w[1]*len(w[0]) for w in ws)/sum(len(w[0]) for w in ws)
        if c<.6 and int(f.stem) not in () or c<.72 and len(t)<6 or not re.search(r'[A-Za-zÀ-ÿ]{2}|\d',t): continue
        L.append({'t':t,'y':l['y']+32,'c':c,'x':ws[0][2],'l':ws[-1][2]+ws[-1][4]-ws[0][2]})
    L.sort(key=lambda l:l['y']); gs=[]
    for l in L:
        if gs and l['y']-gs[-1]['yf']<52: gs[-1]['ls'].append(l); gs[-1]['yf']=l['y']
        else: gs.append({'y':l['y'],'yf':l['y'],'ls':[l]})
    T=limpa(junta([x.strip(' |\'’"/.:!-') if not x.rstrip().endswith('-') else x.strip(' |') for x in d['t'].split('\n') if re.search(r'[A-Za-z]{2}|\d',x)]).replace('ſ','s'))
    if not gs and len(T)>4: gs=[{'y':M[int(f.stem)]+60,'ls':[],'t':T,'ruim':1}]
    out=[]
    for g in gs:
        if g['ls']:
            g['t']=moderniza(limpa(junta([l['t'] for l in g['ls']])))
            g['x']=min(l['x'] for l in g['ls']); g['l']=max(l['l'] for l in g['ls'])
            nk=re.findall(r'\d+',g['t']); nt=re.findall(r'\d+',T)
            g['ruim']=int(min(l['c'] for l in g['ls'])<.9 or any(x not in nt for x in nk) or bool(re.search(r'[^\w\s.,;:&()?\'-]|\d[a-zé]|[a-z]\d|;\.|\.;',g['t'])))
        if len(g['t'])>2 and re.search(r'[A-Za-z]{2}',g['t']) and (len(re.findall('[A-Za-z]',g['t']))>3 or re.search(r'\d',g['t'])): out.append(g)
    import notas_mao
    n=int(f.stem); r=[]; usados=set()
    for g in out:
        k=next((k for k in notas_mao.M if k[0]==n and abs(k[1]-g['y'])<22),None)
        if k is None:
            t=g['t']; t=re.sub(r'\b(?:ver[tfr]|veri|yers|yerf|verí|vef)\b','vers',t); t=re.sub(r'\bvers(?=\d)','vers. ',t); t=re.sub(r'^(?:\d+ (?=[A-Z])(?!\d* ?(?:Reg|Cor|Pet|Mach))|[^\w]+ ?|[a-zA-Z] (?=[A-Z]))','',t)
            t=t.replace('6́','6'); t=re.sub(r'\.{2}$','.',t); g['t']=t; r.append(g); continue
        v=notas_mao.M[k]
        if v is None: continue
        g['ruim']=int(isinstance(v,tuple)); g['t']=v[1] if isinstance(v,tuple) else v; r.append(g)
    return [g for g in r if re.search('[A-Za-z]{2}',g['t'])]
M={int(k):v[4] for k,v in json.load(open('/home/claude/biblioteca/ferramentas-estimulo/margens.json')).items()}
if __name__=='__main__':
    from pathlib import Path
    r=n=0
    for f in sorted(Path('/home/claude/biblioteca/ferramentas-estimulo/margens').glob('*.json')):
        for g in da_margem(f): print(f.stem,round(g['y']),'?' if g['ruim'] else ' ',g['t']); n+=1; r+=g['ruim']
    print(n,r)
