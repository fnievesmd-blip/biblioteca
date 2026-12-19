import pickle,re
from eng import *; from fix import F,NOME; from toks import P,ler; import lang
res=pickle.load(open('/home/claude/w/an.pkl','rb'))
ROM=re.compile(r'^[IVXLC]+$')
STE=re.compile(r'(asse|esse|isse|aste|este|iste|osse)$')
def nasal(w):
    """terminação verbal -aõ/-ão: regra do livro"""
    if re.search(r'[áéíêîó]r?aõ$|[áéíêîó]raó$',w): return 'am'
    if re.search(r'áõ$|áó$',w): return 'ão'
    if re.search(r'[aeiou]r[aã][õoóô]$',w): return 'am'
FINAL=re.compile(r'[áàéêíóôú]$')
log={}
def mod(w,cap=False):
    """forma moderna de uma palavra portuguesa (minúscula)"""
    if w in F: return F[w]
    if w in NOME: return NOME[w]
    ac=re.search(r'(.*)([áéíêîàìú])ra(s?)$',w)         # ficára, perdêra, sentíra: mais-que-perfeito
    if ac:
        m=mod(ac[1]+{'á':'a','à':'a','é':'e','ê':'e','í':'i','î':'i','ì':'i','ú':'u'}[ac[2]]+'raõ') 
        if m and m.endswith('ram') and len(ac[1])>1: return m[:-1]+ac[3]
    r=res.get(w); 
    if r is None or r[3]=='nada': 
        return None
    k,out,cs=r[3],r[4],r[5]
    if r[2] and cs and k!='cl' and not re.search('[õãçáéó]',w) and re.search('[æœ]|[^aeiosrmzl]$|us$|um$|is$|unt$|[ae]m$|que$',w) and not re.search('ssem$|rem$',w) and w!=out and (next((c[1] for c in cs if c[2]==out),0)>.85 or z(out)<1.5) : return None
    if k in('cola','hif','cl') and not(k=='cl' and '-' not in w and STE.search(w)): return out
    if not cs: return out
    n=nasal(w)
    if n:
        for c in cs:
            if c[2].endswith('r'+n) and c[1]<=1.3: return c[2]
        if n=='am' and re.search(r'raõ$|rão$',w):
            for c in cands(w,False,2.4):
                if c[2].endswith('ram'): return c[2]
    if k=='cl':   # -asse, -aste lidos como pronome
        cc=[c for c in cs if STE.search(sa(c[2]))]
        if cc: return cc[0][2]
        return out
    # não inventa acento agudo na última vogal (conta/contá)
    if FINAL.search(out) and not FINAL.search(w):
        for c in cs:
            if not FINAL.search(c[2]) and c[1]<=cs[0][1]+.5: return c[2]
    return out
def caixa(o,n):
    if not n: return n
    if len(o)>1 and o.isupper(): return n.upper()
    if o[:1].isupper(): return n[:1].upper()+n[1:]
    return n
TR=[('f','s'),('b','h'),('c','e'),('r','s'),('f','s')]
def latim(w):
    """conserta no latim só confusões de leitura (f/ſ, b/h, r/s final, c/e)"""
    if ROM.match(w) or isla(w) or len(w)<3: return w
    x=re.sub('sf|fs','ss',w)
    if x!=w and isla(x): return x
    if w[-1]=='r' and isla(w[:-1]+'s'): return w[:-1]+'s'
    for a,b in(('f','s'),('b','h'),('c','e'),('t','l'),('l','t'),('u','n'),('n','u'),('I','l'),('i','t'),('F','S'),('J','I')):
        for i in [i for i,c in enumerate(w) if c==a]:
            y=w[:i]+b+w[i+1:]
            if isla(y): return y
    if w.count('f')>1 and isla(w.replace('f','s')): return w.replace('f','s')
    return w
ESP=[(313,'Saliendo','voluntad.')]
def processa():
    R=ler(); 
    tit=[t['tipo'] in('titulo',) for t in R]
    R2=[dict(t) for t in R]
    for t,x in zip(R2,tit):
        if x: t['t']='.'
    m=lang.marca(R2)
    lado=[P.match(t['t'].replace('\xad','')) for t in R]
    # estende às pontas do trecho
    for i in range(1,len(R)-1):
        if m[i] and not m[i-1] and not tit[i-1]:
            w=lado[i-1][2]; 
            if w[:1].isupper() and not re.search('[.;:,?!)]$',R[i-1]['t']) and (isla(w) ) and (i<2 or re.search('[.:;,)]$',R[i-2]['t'])): m[i-1]=1
            elif w.lower() in('ex','de','in','si','a','ad','per','se','o') and re.search('[:]$',R[i-2]['t']): m[i-1]=1
    for i in range(1,len(R)):          # início: recua até os dois-pontos
        if m[i]==1 and not m[i-1] and not tit[i-1]:
            for k in range(1,4):
                if i-k<1 or tit[i-k] or re.search('[ãõç]',R[i-k]['t']): break
                if k>0 and re.search('[:]$',R[i-k]['t']): break
                if re.search('[:]$',R[i-k-1]['t']):
                    ws=[lado[i-q][2] for q in range(1,k+1)]
                    if sum(not isla(latim(w)) for w in ws)<=(1 if k>1 else 0) or k==1:
                        for q in range(1,k+1): m[i-q]=1
                    break
    i=1
    while i<len(R):
        if m[i-1]==1 and not m[i] and not tit[i] and not re.search('[.;:,?!)]$',R[i-1]['t']):
            for k in range(3):
                if i+k>=len(R): break
                if re.search('[.;:,?!)]$',R[i+k]['t']):
                    if all(not re.search('[ãõç]',R[i+q]['t']) for q in range(k+1)) and isla(latim(lado[i+k][2])):
                        for q in range(k+1): m[i+q]=1
                    break
        i+=1
    for i,t in enumerate(R):   # algarismos romanos de seção e nomes de abertura voltam ao português
        if ROM.match(lado[i][2]) and t['tipo']=='inicio': m[i]=0
    i=0
    while i<len(R):                    # corta pontas portuguesas
        if m[i]!=1: i+=1; continue
        j=i
        while j<len(R) and m[j]==1: j+=1
        for k in range(min(3,j-i)-1,-1,-1):
            if R[i+k]['t'].endswith(':') and not all(isla(lado[i+q][2]) and lado[i+q][2].islower() for q in range(k+1)):
                for q in range(k+1): m[i+q]=0
                break
        u=max([q for q in range(i,j) if re.search('[.?!;:]$',R[q]['t']) and not re.fullmatch('[A-Z]\\.',R[q]['t'])],default=None)
        if u is not None and 0<j-1-u<=4 and not re.search('[,)]$',R[j-1]['t']):
            for q in range(u+1,j): m[q]=0
        q=i
        while q<j:
            if R[q]['t'].startswith('('):
                z0=q
                while q<j and not re.search('[)]',R[q]['t']): q+=1
                g=[lado[x][2].lower() for x in range(z0,min(q+1,j))]
                if set(g)&set('diz disse saõ dizia ponderou clama accrescentou disse-lhe de puderamos falla escreve'.split()):
                    for x in range(z0,min(q+1,j)): m[x]=0
            q+=1
        i=j
    on=0; 
    for i,t in enumerate(R):
        s=t['t']
        if t['n']==313 and s=='Saliendo': on=1
        if t['n']==313 and s.startswith('cima'): pass
        if on: m[i]=2
        if on and t['n']==314 and s=='voluntad.': on=0
        if t['tipo']=='verso' and t['n']==301 and t['i'] in(9,10): m[i]=2
        if t['n'] in(73,74) and (t['n']==74 or t['i']>6) : m[i]=1
    saida=[]; nao={}
    for i,(t,x,l) in enumerate(zip(R,lado,m)):
        a,w,b=x.groups()
        if t['tipo']=='titulo' and t['n'] not in(73,): l=0
        if not w or re.search(r'\d',w): out=w
        elif l==1: out=latim(w)
        elif l==2: out=w.replace('ſ','s')
        elif w in('&','&c'): out={'&':'e','&c':'etc'}[w]
        elif ROM.match(w) and (len(w)>1 or t['tipo']=='inicio' or re.match('[A-Z]',R[i-1]['t'])): out=w
        elif len(w)==1 and w.isupper() and b.startswith('.'): out=w
        else:
            w0=w; w=re.sub('-(fe|fa)$',lambda q:{'-fe':'-se','-fa':'-sa'}[q[0]],w); w=re.sub('-[iIt]he(s?)$',r'-lhe\1',w); w=re.sub('-[iI]ho(s?)$',r'-lho\\1',w); w='lh'+w[2:] if w[:2]=='Ih' else w; n=mod(w.lower(),w[:1].isupper())
            if n is None:
                nao.setdefault(w,[]).append(t['n']); n=w if w[:1].isupper() else w
                n=re.sub('aõs?$',lambda q:'ãos' if q[0].endswith('s') else 'ão',n).replace('th','t').replace('ph','f')
            if w.lower() in('de','a') and i+1<len(R) and lado[i+1][2].lower()=='traz' : pass
            if w.lower()=='traz' and lado[i-1][2].lower() in('de','a','por'): n='trás'
            if w.lower()=='manhãa' and lado[i-1][2]=='á' and lado[i-2][2].lower()!='até': n='amanhã'; saida[-1]['w']=''; saida[-1]['a']=''; saida[-1]['b']=''
            if n=='trás' and saida and saida[-1]['w'].lower() in('a','de'): n={'a':'atrás','de':'detrás'}[saida[-1]['w'].lower()]; saida[-1]['w']=''
            out=caixa(w,n)
            if n!=n.lower(): out=n if not(w.isupper() and len(w)>1) else n.upper()
            if w.lower() in('duvida','duvîda','renuncia') and lado[i-1][2].lower() in('quem','naõ') : out=w
            if w=='continua' and lado[i+1][2]=='o' or w=='continua' and lado[i-2][2].lower()=='arrepende': out=w
            if w=='Renuncia': out=w
            if w.lower() in('aliás','alias'): out='aliás'
            # capital falsa no começo da linha («faze O»)
            if w in('O','Os','A','As','E','De','Do','Da','Em','Que','Se') and t['ini'] and i and not re.search(r'[.:?!¶)]$',R[i-1]['t']) and t['tipo']=='cont': out=out.lower()
            if len(w)>1: log.setdefault((w.lower(),out.lower()),[0,t['n']])[0]+=1
        if b.startswith('.') and out.endswith('.'): out=out[:-1]
        saida.append(dict(t,a=a,w=out,b=b,l=l,o=w))
    return saida,nao
if __name__=='__main__':
    S,nao=processa(); pickle.dump(S,open('S.pkl','wb'))
    print(len(nao)); print(' '.join(f'{w}@{v[0]}'+(f'x{len(v)}' if len(v)>1 else '') for w,v in sorted(nao.items(),key=lambda x:-len(x[1]))))
    def mostra(n0,n1):
        print('\n'.join(f"[{n}] "+' '.join(x['a']+('_' if x['l']==1 else '')+x['w']+x['b'] for x in S if x['n']==n) for n in range(n0,n1)))
    mostra(15,18); mostra(99,100); mostra(251,253); mostra(420,422)
