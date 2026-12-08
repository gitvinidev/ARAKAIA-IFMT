"""Gera docs/gestao/metricas.odt com as métricas atuais do projeto.

Uso, na raiz do repositório e com o venv:
    python docs/gestao/gerar_metricas.py
    soffice --headless --convert-to pdf --outdir docs/gestao docs/gestao/metricas.odt

Precisa do git, do gh (logado) e do coverage (requirements-dev.txt).
"""
import subprocess, json, csv, collections, zipfile, re, os, sys, datetime
from xml.sax.saxutils import escape as e
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
SAIDA=os.path.join(REPO,'docs','gestao','metricas.odt')
def sh(c): return subprocess.run(c,shell=True,cwd=REPO,capture_output=True,text=True).stdout
NOMES={'gitvinidev':'Marcus (gitvinidev)','BinaryGus':'Gustavo (BinaryGus)'}
MEMBROS=['gitvinidev','BinaryGus']
hoje=datetime.date.today().strftime('%d/%m/%Y')
# ---- git ----
log=sh("git log origin/develop --no-merges --format='%an|%ad|%s' --date=short").strip().splitlines()
commits=[l.split('|',2) for l in log]
por_autor=collections.Counter(a for a,d,s in commits)
tipo=collections.Counter((re.match(r'^([a-z]+)(\(.*\))?:',s) or [None,'outro'])[1] for a,d,s in commits)
por_dia=sorted(collections.Counter(d for a,d,s in commits).items())
merges=len(sh("git log origin/develop --merges --oneline").splitlines())
lin=collections.defaultdict(lambda:[0,0]); cur=None
for l in sh("git log origin/develop --no-merges --numstat --format='@%an' -- . ':!docs' ':!*/migrations/*'").splitlines():
    if l.startswith('@'): cur=l[1:]
    elif l.count('\t')==2 and not l.startswith('-'):
        a,d,_=l.split('\t'); lin[cur][0]+=int(a); lin[cur][1]+=int(d)
# ---- GitHub ----
prs=json.loads(sh("gh pr list --state all --limit 200 --json number,state,author") or '[]')
iss=json.loads(sh("gh issue list --state all --limit 200 --json number,state,assignees,title") or '[]')
iss=[i for i in iss if i['title'].strip().lower()!='teste']
runs=json.loads(sh("gh run list --limit 200 --json conclusion") or '[]')
# ---- código ----
def linhas(cmd): 
    out=sh(cmd); return sum(1 for l in out.splitlines() if l.strip())
apps=[('eventos','Marcus'),('carrinho','Marcus'),('categorias','Marcus'),('contas','Gustavo'),('pedidos','Gustavo'),('arakaia','Configuração')]
cod=[(a,r,linhas(f"find {a} -name '*.py' -not -path '*/migrations/*' -not -name tests.py -exec cat {{}} +"),
      linhas(f"cat {a}/tests.py 2>/dev/null"), sh(f"grep -c '    def test_' {a}/tests.py 2>/dev/null").strip() or '0') for a,r in apps]
tpl=linhas("find templates -name '*.html' -exec cat {} +"); ntpl=int(sh("find templates -name '*.html' | wc -l"))
css=linhas("find static -name '*.css' -exec cat {} +")
# cobertura
sh(f"{sys.executable} -m coverage run manage.py test >/dev/null 2>&1")
rep=sh(f"{sys.executable} -m coverage report")
total_cov=re.search(r'^TOTAL.*?(\d+)%$',rep,re.M).group(1)
ntest=sum(int(c[4]) for c in cod)
docs=sh("git ls-files docs").splitlines()
# ---- backlog ----
bl=list(csv.reader(open(os.path.join(REPO,'docs/gestao/backlog.csv'),encoding='utf-8-sig')))[1:]
st=collections.Counter(x[10] for x in bl)
resp=collections.Counter((x[9] or 'Sem responsável',x[10]) for x in bl if x[10]!='Fora do escopo')
must_c=sum(1 for x in bl if x[10]=='Concluído' and x[11]=='Must'); must_t=sum(1 for x in bl if x[11]=='Must')
# ---- documento ----
def P(t,st='Td'): return f'<text:p text:style-name="{st}">{e(str(t))}</text:p>'
def cell(t,st='C',pst='Td'): return f'<table:table-cell table:style-name="{st}" office:value-type="string">{P(t,pst)}</table:table-cell>'
COLS=[]
def tabela(cab,linhas_,larg):
    n=len(COLS); COLS.append(larg)
    x=f'<table:table table:name="T{n}" table:style-name="Tab">'+''.join(f'<table:table-column table:style-name="T{n}c{i}"/>' for i in range(len(larg)))
    x+='<table:table-row>'+''.join(cell(h,'H','Th') for h in cab)+'</table:table-row>'
    for l in linhas_: x+='<table:table-row>'+''.join(cell(v) for v in l)+'</table:table-row>'
    return x+'</table:table>'
b=P('Arakaia – Métricas do projeto','Titulo')+P(f'Engenharia de Software – IFMT · Retrato do repositório em {hoje}','Sub')
b+=P(f'Dados tirados do Git (branch develop), do GitHub (pull requests, issues e execuções do CI), do código e do backlog. As aplicações contas e pedidos ainda estão em desenvolvimento; os números mudam quando elas entrarem na develop.','Txt')
b+=P('1. Resumo','H1')
ok=sum(1 for r in runs if r['conclusion']=='success')
b+=tabela(['Métrica','Valor'],[
 ('Commits na develop (sem merges)',len(commits)),('Merges na develop',merges),
 ('Pull requests',f"{len(prs)} ({sum(1 for p in prs if p['state']=='MERGED')} com merge)"),
 ('Issues de planejamento',f"{len(iss)} ({sum(1 for i in iss if i['state']=='OPEN')} abertas)"),
 ('Execuções do CI',f'{len(runs)} ({ok} com sucesso)'),
 ('Testes automatizados',ntest),('Cobertura de testes',f'{total_cov}%'),
 ('Linhas de código Python (sem testes e migrations)',sum(c[2] for c in cod)),
 ('Linhas de templates HTML',f'{tpl} em {ntpl} arquivos'),('Linhas de CSS',css),
 ('Documentos versionados em docs/',len(docs)),
 ('Itens do backlog concluídos',f"{st['Concluído']} de {len(bl)}"),
 ('Histórias e itens Must concluídos',f'{must_c} de {must_t}'),
],['10.2cm','7cm'])
b+=P('2. Por membro','H1')
b+=tabela(['Membro','Commits','Linhas + / −','PRs','Issues atribuídas','Itens do backlog concluídos'],
 [(NOMES[m],por_autor.get(m,0),f'{lin[m][0]} / {lin[m][1]}',sum(1 for p in prs if p['author']['login']==m),
   sum(1 for i in iss if m in [a['login'] for a in i['assignees']]),
   resp.get(('Marcus' if m=='gitvinidev' else 'Colega','Concluído'),0)) for m in MEMBROS],
 ['4.2cm','2cm','3cm','1.6cm','2.6cm','3.8cm'])
b+=P('Linhas + / −: linhas adicionadas e removidas no código, sem contar docs e migrations.','Nota')
b+=P('3. Código por aplicação','H1')
b+=tabela(['Aplicação','Responsável pela aplicação','Linhas Python','Linhas de teste','Testes'],[(a,r,p,t,n) for a,r,p,t,n in cod],['3.4cm','3.4cm','3.4cm','3.5cm','3.5cm'])
b+=P('4. Commits','H1')
b+=tabela(['Tipo (Conventional Commits)','Commits'],[(k,v) for k,v in tipo.most_common()],['10.2cm','7cm'])
b+=tabela(['Data','Commits'],[(datetime.date.fromisoformat(d).strftime('%d/%m/%Y'),n) for d,n in por_dia],['10.2cm','7cm'])
b+=P('5. Backlog','H1')
b+=tabela(['Status','Itens'],[(k,v) for k,v in st.most_common()],['10.2cm','7cm'])
b+=P('O tempo gasto por membro e por fase não é registrado nesta versão.','Nota')
borda='0.5pt solid #4f81bd'
def cst(n,bg=None): return f'<style:style style:name="{n}" style:family="table-cell"><style:table-cell-properties fo:border="{borda}" fo:padding="0.08cm"{(" fo:background-color=%s"%chr(34)+bg+chr(34)) if bg else ""} style:vertical-align="{"middle" if bg else "top"}"/></style:style>'
def pst(n,size='9.5pt',bold=False,align='start',extra='',ital=False):
    bb=' fo:font-weight="bold"' if bold else ''; it=' fo:font-style="italic"' if ital else ''
    return f'<style:style style:name="{n}" style:family="paragraph"><style:paragraph-properties fo:text-align="{align}" {extra}/><style:text-properties style:font-name="Liberation Sans" fo:font-size="{size}"{bb}{it}/></style:style>'
auto='<style:style style:name="Tab" style:family="table"><style:table-properties style:width="17.2cm" table:align="center" fo:margin-bottom="0.3cm"/></style:style>'
for n,ls in enumerate(COLS):
    auto+=''.join(f'<style:style style:name="T{n}c{i}" style:family="table-column"><style:table-column-properties style:column-width="{w}"/></style:style>' for i,w in enumerate(ls))
auto+=cst('C')+cst('H','#dbe5f1')+pst('Td')+pst('Th',bold=True,align='center')
auto+=pst('Titulo','16pt',True,'center')+pst('Sub','9.5pt',False,'center','fo:margin-bottom="0.4cm"')
auto+=pst('H1','13pt',True,'start','fo:margin-top="0.3cm" fo:margin-bottom="0.25cm" fo:keep-with-next="always"')
auto+=pst('Txt','10pt',False,'justify','fo:margin-bottom="0.25cm"')+pst('Nota','8.5pt',False,'start','fo:margin-bottom="0.3cm"',True)
NS='xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0"'
content=f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS} office:version="1.3"><office:font-face-decls><style:font-face style:name="Liberation Sans" svg:font-family="\'Liberation Sans\'"/></office:font-face-decls><office:automatic-styles>{auto}</office:automatic-styles><office:body><office:text>{b}</office:text></office:body></office:document-content>'
styles=f'<?xml version="1.0" encoding="UTF-8"?><office:document-styles {NS} office:version="1.3"><office:automatic-styles><style:page-layout style:name="PL"><style:page-layout-properties fo:page-width="21cm" fo:page-height="29.7cm" fo:margin-top="1.8cm" fo:margin-bottom="1.8cm" fo:margin-left="1.9cm" fo:margin-right="1.9cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Standard" style:page-layout-name="PL"/></office:master-styles></office:document-styles>'
manifest='<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>'
with zipfile.ZipFile(SAIDA,'w') as z:
    z.writestr(zipfile.ZipInfo('mimetype'),'application/vnd.oasis.opendocument.text',compress_type=zipfile.ZIP_STORED)
    for n,c in (('content.xml',content),('styles.xml',styles),('META-INF/manifest.xml',manifest)): z.writestr(n,c,compress_type=zipfile.ZIP_DEFLATED)
print('commits',len(commits),'prs',len(prs),'issues',len(iss),'runs',len(runs),ok,'cov',total_cov,'testes',ntest)
