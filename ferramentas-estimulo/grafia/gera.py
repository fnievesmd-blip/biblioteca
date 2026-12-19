"""Grava livros/estimulo-pratico: paginas/*.txt, confianca.json, relatorio e meta."""
import sys,re,json,pickle,unicodedata,hashlib
from pathlib import Path
import grafia, notas as N
import unicodedata
from eng import z,isla
B=Path('/home/claude/biblioteca'); L=B/'livros/estimulo-pratico'
sys.path.insert(0,str(B/'ferramentas-estimulo')); import montar,fluxo
from correcoes import LINHAS
S,nao=grafia.processa()
ruim={w for w in nao}
TIT={'IN LAUDEM BB. MARTYRUM':'### In laudem BB. Martyrum Justi & Pastoris. Elogium'}
def titulo(t):
    t=t.strip()
    m=re.match(r'^EXEMPLO ?([IVXL]+)\.?$',t)
    if m: return '# Exemplo '+m[1]
    if t.startswith('§'): return '### § '+re.sub(r'[^IVX]','',t)
    if t in TIT: return TIT[t]
    if t in('Justi, & Pastoris.','ELOGIUM.'): return None
    t=t.rstrip('.,')
    if t.isupper():
        p=[x if re.fullmatch('[IVXL]+',x) else x.lower() for x in t.split()]; p[0]=p[0].capitalize(); t=' '.join(p)
    return '## '+t
def margens(n):
    """notas da página: [{'y','t','ruim'}]"""
    f=B/f'ferramentas-estimulo/margens/{n:04d}.json'
    return N.da_margem(f) if f.exists() else N.grupo(fluxo.linhas(n)[1])
porp={}
for t in S: porp.setdefault(t['n'],[]).append(t)
D={}; comeca=[]; dims={}
for n in range(15,460):
    ts=porp.get(n,[]); d=json.loads((B/f'ferramentas-estimulo/linhas/{n:04d}.json').read_text()); W,H=d['w'],d['h']
    linhas=[]   # (tipo, [tokens])
    for t in ts:
        if not linhas or linhas[-1][2]!=t['i']: linhas.append([t['tipo'],[],t['i'],t['bx'][1]+t['bx'][3]*.7])
        a,w,b=t['a'],t['w'],t['b']
        if t['t']=='¶': linhas.append(['inicio',[],t['i'],t['bx'][1]+t['bx'][3]*.7]); continue
        if a=='—': a=''
        s=(a+w+b).replace('\xad','')
        if not w and re.fullmatch(r'[.,;:?!)]+',s) and linhas[-1][1]: linhas[-1][1][-1]['s']+=s; continue
        s=re.sub(r'[«»“”"°*¡�_|~^\[\]]','',s) if not re.search(r'[A-Za-zÀ-ÿ0-9]',s) or t['n'] in range(91,111) else re.sub(r'[«»“”"°*¡�_|~^\[\]]','',s)
        if not s.strip(): continue
        m=0
        if t['o'] in ruim and t['o'][:1].islower() and t['l']!=1: m=2
        elif t['l']==1 and w.isalpha() and len(w)>2 and not isla(w) : m=1
        elif re.search(r'[a-zà-ÿ][A-Z]|[a-z]\d|\d[a-z]',w): m=2
        elif t['c']<.8: m=1
        elif t['l']!=1 and w.isalpha() and w.islower() and z(w.split('-')[0])<1.3 and grafia.res.get(t['o'].lower(),[0]*5)[3] in('ocr','fraco','cola'): m=1
        linhas[-1][1].append({'s':s,'m':m,'c':t['c'],'bx':t['bx']})
    # notas presas à linha mais próxima
    gs=margens(n)
    cand=[l for l in linhas if l[1] and l[0]!='titulo']
    for g in gs:
        if not cand: break
        l=min(cand,key=lambda l:abs(l[3]-g['y'])); l.append(g) if len(l)==4 else l.append(g)
    out=[]; toks=[]   # toks = tokens na ordem, '\n' e '\n\n' como separadores
    ant=None
    for k,l in enumerate(linhas):
        tipo=l[0]
        if tipo=='titulo':
            tt=titulo(' '.join(x['s'] for x in l[1]))
            if tt: toks+=['\n\n',{'s':tt,'m':0,'c':1,'bx':l[1][0]['bx']},'\n\n'] 
            ant=tipo; continue
        if not l[1]: ant='¶'; 
        else:
            if tipo=='inicio' and l[2] not in LINHAS.get(n,{}) and ant in('cont','inicio') and k and linhas[k-1][1] and not re.search(r'[.?!:;)\]"]$',linhas[k-1][1][-1]['s']): tipo='cont'
            novo = tipo=='inicio' or tipo!=ant and not(tipo=='cont' and ant in('inicio','cont')) 
            if ant=='¶': novo=True
            if k==0:
                if tipo in('argumento','verso') or tipo=='inicio' and re.search(r'[.?!:)\]*]$',D.get(n-1,['.'])[0].strip()): comeca.append(n)
            elif novo: toks.append('\n\n')
            elif not(toks and toks[-1]=='\n\n'): toks.append('\n')
            elif toks[-1]!='\n\n': toks.append('\n')
            w=[dict(x) for x in l[1]]
            if tipo=='verso': w[0]['s']='| '+w[0]['s']
            if tipo=='argumento':
                prim = not(k and linhas[k-1][0]=='argumento'); ult=not(k+1<len(linhas) and linhas[k+1][0]=='argumento')
                if prim: w[0]['s']='*'+w[0]['s']
                if ult: w[-1]['s']+='*'
            # nota: depois da pontuação mais ao fim da linha, senão no fim (antes de palavra cortada)
            for g in l[4:]:
                pos=len(w)-1
                if w[pos]['s'].endswith('-') and pos: pos-=1
                cand2=[q for q in range(len(w)) if re.search(r'[.:;,]$',w[q]['s'])]
                if cand2 and cand2[-1]>=len(w)/3: pos=cand2[-1]
                gt=g['t'].split(); gt[-1]+=']'
                w[pos]['s']+='^['+gt[0]
                if g.get('ruim'): w[pos]['m']=max(w[pos]['m'],1)
                bx=[g.get('x',0),int(g['y']-30),g.get('l',180),40]
                ins=[{'s':s2,'m':0,'c':1,'bx':bx} for s2 in gt[1:]]
                w[pos+1:pos+1]=ins
            for x in w: toks.append(x)
            ant=tipo
    txt='';prev=''
    for x in toks:
        if isinstance(x,str):
            txt=txt.rstrip(' ')
            if x=='\n\n': txt=txt.rstrip('\n')+'\n\n' if txt else ''
            elif not txt.endswith('\n'): txt+='\n'
        else: txt+=x['s']+' '
    txt=re.sub(r' +\n','\n',txt).strip()+'\n'
    txt=re.sub(r' +([,;:?!.)])(?=\s|\^|$)',r'\1',txt)
    D[n]=(txt,[x for x in toks if not isinstance(x,str)],W,H)
D[9]=("""# A quem ler

A grande aceitação, com que as Obras do Padre Manuel Bernardes têm sido recebidas
geralmente por todos, como é notório; e os notáveis frutos, que ainda vai fazendo nas almas a sua lição,
(de que se poderão apontar casos mui particulares) são motivos tão fortes, e eficazes, que em certo modo já obrigam
a não deixar cousa alguma sua nas sombras do esquecimento; mas antes a sair à luz pública, com todo o resto
dos seus escritos. Um dos que ainda faltavam, era este, intitulado: Estímulo prático para seguir o bem, e
fugir o mal, etc. que agora se dá à estampa, não desigual às mais Obras, assim na erudição, como no espírito,
com que persuade aos Fiéis as doutrinas mais importantes. Com a brevidade
""",[],1389,2094)
D[10]=("""possível se irão imprimindo os que faltam, para satisfazer aos curiosos, e principalmente aos que aspiram
ao aproveitamento das suas almas, por meio da lição espiritual.
""",[],1389,2094)
# página 358: o OCR cortou o fim das linhas; transcrita à mão da imagem
_w,_h=D[358][2:]
D[358]=("""a multiplicação, que a estes números resulta
do curso dos séculos, especialmente sendo as vidas tão
curtas. Segunda, que a sentença mais fundada nas Escrituras,
e seguida dos Santos Padres, tem que ainda
dos Fiéis adultos, a menor (e muito menor) parte se
salva. Terceira, que a Europa comparada com a mais
redondeza da terra, habitada quase toda de infiéis, é
um pequeno canto; e só a China, (como diz o mesmo
Botero, e concordam os Escritores das cousas daquele
Império) encerra mais milhões de almas, do
que somam todas as sobreditas adições juntas; e só
em Roma antigamente pelo cômputo, que se fez em
tempo, e por mandado do Imperador Cláudio,^[Baron. Anno Christi 50 n. ultimo ex Tacito.] antecessor
de Nero, foram contados Cidadãos Romanos
seis milhões e novecentos quarenta e quatro mil.

Do que tudo junto se mostra, que os réprobos
são em número maior do que comumente se imagina;
e é tal o excesso, que fazem aos dos escolhidos,
que um Anjo falando com Esdras, o comparou ao
excesso, que na quantidade faz o barro ao ouro:^[4. Esdr. 8. à vers. 1.] Hoc
sæculum (disse o Anjo) fecit Altissimus propter multos,
futurum autem propter paucos. Dicam autem
coram te similitudinem, Esdra. Quomodo autem interrogabis
terram, & dicet tibi, quoniam dabit terram
multam magis, unde fiat fictile; parvum autem
pulverem unde aurum fit: sic & actus præsentis
sæculi: multi quidem creati sunt; pauci autem
salvabuntur. E nas revelações de Santa Brígida se diz,^[Lib. 2. Revel. cap. 6. & cap. 20. & lib. 4. cap. 103.]
que são mais, que as areias do mar, e seixinhos das
praias, e ribeiras; e que estão caindo no Inferno como
os copos de neve sobre os campos.

Também faz ao mesmo intento, o que Bolando
refere na Vida de Santa Martinha Virgem, e Mártir.
Fora esta gloriosíssima Santa à presença do ídolo de
""",[],_w,_h)
for n in range(1,501):
    if n not in D:
        d=json.loads((B/f'ferramentas-estimulo/linhas/{n:04d}.json').read_text())
        t='\n'.join(' '.join(w[0] for w in l['p'] if w[0].strip()) for l in d['linhas']) if n in(7,11,12,13) or 461<=n<=493 else ''
        D[n]=(unicodedata.normalize('NFC',t).strip()+'\n',[],d['w'],d['h'])
(L/'paginas').mkdir(parents=True,exist_ok=True)
conf={}; tot=0
for n in sorted(D):
    txt,ts,W,H=D[n]; (L/f'paginas/{n:04d}.txt').write_text(txt,encoding='utf-8')
    tk=txt.split(); d=[]; q=0
    for x in ts:
        p=x['s'].split()[-1]
        while q<len(tk) and tk[q]!=p:
            q+=1
        if q>=len(tk): q=0; 
        if x['m'] and q<len(tk) and tk[q]==p:
            bx=x['bx']; d.append([tk[q],tk[q-1] if q else '',tk[q+1] if q+1<len(tk) else '',x['m'],round(1000*bx[0]/W),round(1000*bx[1]/H),round(1000*bx[2]/W),round(1000*bx[3]/H)])
        if q<len(tk) and tk[q]==p: q+=1
    cs=[x['c'] for x in ts]; 
    conf[n]={'h':hashlib.sha1(txt.strip().encode()).hexdigest()[:12],'c':round(100*sum(cs)/len(cs)) if cs else 0,'d':d}; tot+=len(d)
(L/'confianca.json').write_text('{\n'+',\n'.join(f'"{n}": '+json.dumps(p,ensure_ascii=False,separators=(',',':')) for n,p in sorted(conf.items()))+'\n}\n')
print('dúvidas',tot,'páginas que começam parágrafo',len(comeca))
def faixa(v):
    r=[];
    for x in v:
        if r and r[-1][1]==x-1: r[-1][1]=x
        else: r.append([x,x])
    return ', '.join(f'{a}-{b}' if a!=b else str(a) for a,b in r)
(L/'meta.yml').write_text(f'''titulo: Estímulo prático para seguir o bem e fugir o mal
autor: Pe. Manuel Bernardes
autor_falecimento: 1710
ano: 1730
edicao_origem: Lisboa, Régia Oficina Silviana e da Academia Real, 1762 — exemplar da Universidade de Toronto digitalizado pelo Internet Archive (estimulopraticop00bernuoft). Ortografia modernizada
idioma: por+lat
status: automatico    # automatico | corrigido | revisado
descricao: Trinta e dois exemplos de virtudes e vícios, tirados das vidas dos santos e das crônicas antigas, cada um seguido de notas ou reflexões morais do Pe. Manuel Bernardes, da Congregação do Oratório. Grafia atualizada; palavras e frases do autor conservadas.
paginas_ignorar: 1-8, 11-14, 460-500   # rosto, licenças, índice de assuntos e folhas em branco
# As páginas foram montadas à parte (OCR Kraken; ver o ramo estimulo-pratico): sem cabeçalhos, com as notas
# de margem em ^[...] e os versos em linhas que começam com "| ". A página continua o parágrafo da anterior,
# a não ser que esteja nesta lista.
paginas_prontas: true
paginas_novo_paragrafo: {faixa([9]+comeca)}
''')
