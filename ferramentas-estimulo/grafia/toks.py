import sys,re,pickle; sys.path.insert(0,'/home/claude/biblioteca/ferramentas-estimulo')
import fluxo
# tokens: (pagina, linha, palavra, conf, ...) com palavras partidas já unidas
P=re.compile(r"^([^\wÀ-ÿ&]*)(.*?)([^\wÀ-ÿ&]*)$",re.S)
JUN=[]
import collections
VIS=collections.Counter()
def ler():
    if not VIS:
        for n in range(15,460):
            for l in fluxo.linhas(n)[0]:
                for w in l['ws']: VIS[P.match(w[0])[2].lower()]+=1
    T=[]
    for n in range(15,460):
        for l in fluxo.linhas(n)[0]:
            for j,w in enumerate(l['ws']):
                T.append({'n':n,'i':l['i'],'tipo':l['tipo'],'ini':j==0,'fim':j==len(l['ws'])-1,'t':w[0],'c':w[1],'bx':w[2:6]})
    # sinal de parágrafo dos interrogatórios e aspas repetidas no começo das linhas (páginas 91-110)
    U=[]
    for t in T:
        if 91<=t['n']<=110:
            x=t['t']
            if t['ini'] or U and U[-1]['t'] in ('"',','):
                x=re.sub(r'^["“”»°,]+(?=[A-Za-zÀ-ÿ])','',x)
            m=re.match(r'^(«¡|"¡|°\*|§\]|[J«§7q9VQ“"¶W\]?y°]|77|Il|JO|7O|qO|QO|«O|§O|°O|VO)$',x)
            if m: 
                o=x.endswith('O') ; t=dict(t,t='¶')
                U.append(t)
                if o: U.append(dict(t,t='O',ini=False))
                continue
            m=re.match(r'^[J«§qVQ“"¶°](?=(Andron|Th|Prob|Sendo|E$|O$|Maximo))',x)
            if m: U.append(dict(t,t='¶')); x=x[1:]; t=dict(t,ini=False)
            t=dict(t,t=x)
        # pontuação colada: «horrivel.Entaõ», «S.Gregorio»
        m=re.match(r'^(.*[a-zà-ÿ]{2,}[.;,:]|S\.)([A-Za-zÀ-ÿ][a-zà-ÿ]{2,}.*|e)$',t['t'])
        if m: U.append(dict(t,t=m[1],fim=False)); U.append(dict(t,t=m[2],ini=False)); continue
        U.append(t)
    for i in range(len(U)-1,0,-1):     # fala sem o sinal: «excogitares. O Presidente disse»
        if 91<=U[i]['n']<=109 and U[i-1]['t']!='¶' and re.search(r'[.?!*]$',U[i-1]['t']) and re.match('O$|Andronico|Th[áa]raco|Probo|Demetrio',U[i]['t']) and (U[i]['t']!='O' or U[i+1]['t'].startswith('Presidente')) and any(re.match('dis[-¬s]',x['t']) for x in U[i+1:i+4]):
            U.insert(i,dict(U[i],t='¶'))
    V=[]
    for i,t in enumerate(U):   # ¶ só antes de quem fala
        if t['t']=='¶' and not(i+1<len(U) and re.match('O$|E$|Andron|Th[áa]r|Prob|Demet|Maximo|Execut|Depois|Sendo',U[i+1]['t'])): continue
        V.append(t)
    T=V
    # separa "cap.7.sixt" não; une hifens de fim de linha
    # palavra partida ao meio na linha («far inha», «des cobrir»)
    from eng import ptl,z,idx,sa
    Q=[];i=0
    while i<len(T):
        a=T[i]
        if i+1<len(T) and T[i+1]['i']==a['i'] and T[i+1]['n']==a['n'] and re.fullmatch(r'[A-Za-zÀ-ÿ]{1,6}',a['t']) and re.match(r'[a-zà-ÿ]{2,}',T[i+1]['t']):
            b=T[i+1]; bb=P.match(b['t'])[2].lower(); x=a['t'].lower(); j=x+bb
            ruimb=not idx.get(sa(bb)) and bb not in VIS
            if (ruimb or x in('des','sar','far','ver','con') and VIS.get(j,0)>1) and VIS.get(j,0)>=2 and j not in('osol',) and x not in('o','a','os','as','e','que','de','do','da','se','em','no','na','ao'):
                T[i+1]=dict(b,t=a['t']+b['t'],ini=a['ini']); JUN.append(a['t']+' '+b['t']); i+=1; continue
        Q.append(a); i+=1
    T=Q
    R=[];k=0
    while k<len(T):
        a=T[k]
        while a['fim'] and re.search(r'[A-Za-zÀ-ÿœæ][-¬]$',a['t']) and k+1<len(T) and (T[k+1]['ini']) and re.match(r'[a-zà-ÿA-Zœæ]',T[k+1]['t']):
            b=T[k+1]
            # mantém hífen de pronome (fiou-/se)
            a=dict(a,t=a['t'][:-1]+'\u00ad'+b['t'],c=min(a['c'],b['c']),fim=b['fim'],n2=b['n']); k+=1
        R.append(a); k+=1
    return R
if __name__=='__main__':
    R=ler(); pickle.dump(R,open('/home/claude/w/toks.pkl','wb'))
    from collections import Counter
    c=Counter()
    for t in R:
        c[P.match(t['t'].replace('\u00ad',''))[2].lower()]+=1
    print(len(R),len(c),sum(1 for v in c.values() if v==1))
    # partes separadas: letra solta + pedaço
    d=Counter()
    for a,b in zip(R,R[1:]):
        if re.fullmatch(r'[A-ZÀ-Þ]',a['t']) and re.match(r'[a-zà-ÿ]{2}',b['t']) and not b['ini']: d[a['t']+' '+b['t']]+=1
    print([x for x in d.items() if x[0][0] not in 'AOE'][:80]); 
    print([x for x in d.items() if x[0][0] in 'AOE' and re.match(r'(A (gost|ntoni|nn|ndr|than|lex|ngel|br|po|rc|mbr|s |ss|ut|lt|d[aã])|O (ut|ri|ra|rd|ffi|h)|E (st|ss|v|m|g|xe|sp|ll|nt|ra))',x[0])])
