"""v2.25 — Barlow (v2.36: paleta do celular em todas as larguras) + paleta Gelo e Bordô + primeiro tema escuro. Uma função por etapa:
   python tests/tema.py 1      -> etapa 1 (fonte e tema claro: Visão geral, tabela em R$, formulário)
   python tests/tema.py 2 3 4  -> etapas escolhidas;  sem argumentos -> todas
Dados fictícios; capturas em tests/screens/tema_*.png"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from etapas_6_13 import check, prod, base, App, OUT, errors, venda_fiada, CLI
from _nav import sit
from playwright.sync_api import sync_playwright

HOJE = "2026-11-28"
ETAPAS = [int(x) for x in sys.argv[1:] if x.isdigit()] or [1, 2, 3, 4]
REF = []  # linhas de referência (etapa 1) para comparar nas próximas

def dados():
    d = base(c=CLI, p={
        "x": prod("x", "Luminária de mesa articulada com duas lâmpadas", 1200, pret=1800, data="2026-09-01"),
        "y": prod("y", "Espelho redondo 60 cm", 1400, cat="Decoração", data="2026-11-10", pret=2100),
        "w": prod("w", "Mesa de jantar", 1500, cat="Cozinha", data="2026-10-02",
                  venda={"data": "2026-11-20", "preco": 2300, "plat": "Loja física", "platOutro": "", "taxas": 50, "frete": 30, "cli": "c2", "forma": "vista"}),
        "u": prod("u", "Relógio", 300, cat="Iluminação", data="2026-09-05",
                  venda={"data": "2026-10-08", "preco": 11420.5, "plat": "Feira do bairro", "platOutro": "", "taxas": 40, "frete": 0, "forma": "vista"}),
        "v": venda_fiada("v", "Poltrona de linho", 2000, ["2026-12-10", "2027-01-10"], data="2026-11-12", entrada=500, custo=1300)})
    d["p"]["x"]["vend"] = "c1"
    d["tp"] = {"cad": {"id": "cad", "nome": "Cadeira de madeira", "cat": "Móveis", "custoRef": 200, "precoRef": 400, "precosEm": "2026-11-20", "fonte": "manual", "criado": 1},
               "vas": {"id": "vas", "nome": "Vaso pequeno", "cat": "Decoração", "custoRef": 30, "precoRef": 45, "precosEm": "2026-11-20", "fonte": "manual", "criado": 2}}
    return d

FONTE = """async()=>{await document.fonts.ready;const f=[...document.fonts].filter(x=>x.family.replace(/["']/g,'')==='Barlow'&&x.status==='loaded').map(x=>+x.weight).sort();
  const w=s=>{const e=document.querySelector(s);return e?getComputedStyle(e).fontWeight:null};
  return {carregadas:f,fam:getComputedStyle(document.body).fontFamily.split(',')[0].replace(/["']/g,''),
    rede:performance.getEntriesByType('resource').filter(r=>/fonts\\.(googleapis|gstatic)/.test(r.name)).length,
    pesos:{texto:w('.ph p'),botao:w('.btn'),campo:w('select'),menu:w('#nav button'),titulo:w('h1'),indicador:w('.ovtile .vl'),th:w('.tbl th')}}}"""
# preços: alinhados à direita e com algarismos de mesma largura (tabular) — mede a borda direita do texto de cada célula
PRECOS = """sel=>{const cs=[...document.querySelectorAll(sel)].filter(e=>e.offsetWidth);const r=cs.map(td=>{const n=[...td.childNodes].find(x=>x.textContent.trim()&&x.textContent.trim()!=='≈');const g=document.createRange();g.selectNodeContents(n);const b=g.getBoundingClientRect();return {dir:Math.round(td.getBoundingClientRect().right-parseFloat(getComputedStyle(td).paddingRight)-b.right),al:getComputedStyle(td).textAlign}});
  const t=document.createElement('span');t.className='num';t.style.cssText='position:absolute;visibility:hidden;font:600 15px Barlow;font-variant-numeric:tabular-nums';document.body.append(t);t.textContent='1111,11';const a=t.offsetWidth;t.textContent='8888,88';const b=t.offsetWidth;t.remove();
  return {n:r.length,direita:r.every(x=>x.al==='right'),encostados:r.every(x=>Math.abs(x.dir)<=1),tabular:a===b}}"""
# cor do botão principal: chapada no computador, degradê no celular (vale a primeira cor)
PRI = "(()=>{const s=getComputedStyle(document.querySelector('.btn.pri')),g=s.backgroundImage.match(/rgba?\\([^)]+\\)/);return g?g[0]:s.backgroundColor})()"
BORDO = lambda a: "rgb(215, 54, 90)" if a.mobile else "rgb(200, 45, 80)"
CABE = """sel=>[...document.querySelectorAll(sel)].filter(e=>e.offsetWidth&&getComputedStyle(e).display!=='none').filter(e=>e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+2&&e.tagName!=='TEXTAREA').map(e=>(e.name||e.textContent||e.className).trim().slice(0,30))"""

def etapa1(a):
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.nav("geral")
    if a.mobile: tg(a)  # o celular abre escuro; esta etapa confere o claro
    f = a.J(FONTE)
    check(f"{t} E1 Barlow 400/500/600 carregada, sem buscar fonte na internet", (f["carregadas"], f["fam"], f["rede"]), ([400, 500, 600], "Barlow", 0))
    check(f"{t} E1 pesos: texto 400, controles 500, títulos e indicadores 600", f["pesos"], {"texto": "400", "botao": "500", "campo": "400" if a.mobile else "500", "menu": "500", "titulo": "600", "indicador": "600", "th": "600"})
    cor = a.J("[getComputedStyle(document.body).backgroundColor,getComputedStyle(document.querySelector('.card')).backgroundColor,getComputedStyle(document.body).color,"+PRI+"]")
    check(f"{t} E1 paleta clara (gelo, superfície, texto, bordô)", cor, ["rgb(244, 244, 247)", "rgb(255, 255, 255)", "rgb(27, 28, 34)", BORDO(a)])
    check(f"{t} E1 logo SBK original", a.J("document.querySelector('.brand .lg').getAttribute('src')"), "logo.png")
    cg = a.J(CABE, "#view .vl, #view .btn, #view select")
    check(f"{t} E1 Visão geral: números e controles cabem", cg, [])
    pg.screenshot(path=f"{OUT}/tema_e1_{t}_geral.png")
    a.nav("vendas"); pg.select_option("#view select[data-c=vper]", "all"); pg.wait_for_timeout(150)
    pr = a.J(PRECOS, "#view .card .tbl:not(.est-t) td.n:not(.ac)" if not a.mobile else "#view .cards .mc .v")
    check(f"{t} E1 tabela Vendas: valores em R$ à direita, encostados e tabulares", (pr["n"] > 0, pr["direita"], pr["encostados"], pr["tabular"]), (True, True, True, True))
    pg.screenshot(path=f"{OUT}/tema_e1_{t}_vendas.png")
    a.nav("estoque"); a.fab_ou("main [data-a=compra]")
    pg.fill("#fm [name=nome]", "Banqueta alta giratória edição especial"); pg.fill("#fm [name=valor]", "1.234,56")
    cf = a.J(CABE, "#mo input:not([type=checkbox]), #mo select, #mo .btn, #mo .fl > span")
    check(f"{t} E1 formulário: textos cabem nos campos, rótulos e botões", cf, [])
    check(f"{t} E1 formulário: sem rolagem lateral", a.J("document.querySelector('#mo .md').scrollWidth<=document.querySelector('#mo .md').clientWidth+1"), True)
    pg.screenshot(path=f"{OUT}/tema_e1_{t}_form.png"); a.fechar()
    if 2 in ETAPAS and t == "win1440": auditar(a, "E2"); componentes(a, "E2")  # mesma auditoria no claro, para comparar
    REF.append(f"{t}: Barlow {f['carregadas']} local ({f['rede']} pedidos de fonte externos) · pesos {f['pesos']} · R$ {pr['n']} células à direita/encostadas/tabulares={pr['direita'] and pr['encostados'] and pr['tabular']} · cortes Visão geral={len(cg)} formulário={len(cf)}")

# contraste WCAG de todo texto visível (cor do texto × fundo efetivo); grande = ≥24px ou ≥18,66px peso ≥600 → mínimo 3
AUDIT = """(raiz)=>{const rgb=c=>(c.match(/[\\d.]+/g)||[]).map(Number);
 const L=c=>{const [r,g,b]=rgb(c).slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)});return .2126*r+.7152*g+.0722*b};
 const mix=(f,b)=>{const a=rgb(f),c=rgb(b),al=a.length>3?a[3]:1;return `rgb(${[0,1,2].map(i=>Math.round(a[i]*al+c[i]*(1-al))).join(',')})`};
 const fundo=e=>{const pilha=[];for(;e;e=e.parentElement){const s=getComputedStyle(e);const gi=s.backgroundImage.match(/(rgba?\\([^)]+\\)|#[0-9a-f]{3,8})/i);
   if(gi&&s.backgroundImage.includes('gradient')){pilha.push(gi[1]);break}const m=rgb(s.backgroundColor);if(m.length&&(m.length<4||m[3]>0)){pilha.push(s.backgroundColor);if(m.length<4||m[3]>=.99)break}}
   let c=pilha.pop()||getComputedStyle(document.documentElement).backgroundColor||'rgb(255,255,255)';if(rgb(c).length>3&&rgb(c)[3]<1)c=mix(c,getComputedStyle(document.body).backgroundColor);while(pilha.length)c=mix(pilha.pop(),c);return c};
 const out=[];[...document.querySelectorAll(raiz)].flatMap(r=>[r,...r.querySelectorAll('*')]).forEach(e=>{if(!e.offsetWidth&&!e.offsetHeight)return;if(e.closest('.sr,svg,[hidden],[aria-hidden=true]'))return;
   if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim()))return;const s=getComputedStyle(e);if(s.visibility==='hidden'||+s.opacity<.5||e.disabled)return;
   const f=fundo(e),a=L(mix(s.color,f)),b=L(f),r=(Math.max(a,b)+.05)/(Math.min(a,b)+.05),px=parseFloat(s.fontSize),grande=px>=24||px>=18.66&&+s.fontWeight>=600;
   if(r<(grande?3:4.5))out.push(`${e.tagName.toLowerCase()}.${[...e.classList].join('.')} "${e.textContent.trim().slice(0,24)}" ${r.toFixed(2)}`)});return [...new Set(out)]}"""
# fundos muito claros que sobraram no tema escuro (cor fixa esquecida); exceções intencionais: imagens da logo e dica do gráfico
CLAROS = """()=>{const rgb=c=>(c.match(/[\\d.]+/g)||[]).map(Number);const out=[];document.querySelectorAll('body *').forEach(e=>{if(!e.offsetWidth)return;if(e.matches('.brand img,.mtop img,.vcol .tip'))return;
  const m=rgb(getComputedStyle(e).backgroundColor);if(m.length&&(m.length<4||m[3]>.3)&&(m[0]+m[1]+m[2])/3>200)out.push(`${e.tagName.toLowerCase()}.${[...e.classList].join('.')}#${e.id}`)});return [...new Set(out)]}"""
TELAS = [("geral", None), ("estoque", None), ("vendas", None), ("clientes", None), ("clientes", "[data-a=cliTab][data-k=vend]"), ("caixa", None),
         ("anuncios", None), ("precos", None), ("pessoal", None)]
COR = lambda a, s, p="color": a.J(f"(()=>{{const e=document.querySelector('{s}');return e?getComputedStyle(e).{p}:null}})()")

def auditar(a, rotulo):
    """Contraste e fundos claros em todas as abas, no tema atual."""
    pg, t = a.pg, a.tag; tema = a.J("document.documentElement.dataset.tema")
    for v, sub in TELAS:
        a.nav(v)
        if sub: pg.click(sub); pg.wait_for_timeout(100)
        nome = v + ("-vend" if sub else "")
        check(f"{t} {rotulo} {tema} {nome}: contraste de todos os textos", a.J(AUDIT, "body"), [])
        if tema == "escuro": check(f"{t} {rotulo} escuro {nome}: nenhum fundo claro esquecido", a.J(CLAROS), [])
        pg.screenshot(path=f"{OUT}/tema_{rotulo}_{t}_{tema}_{nome}.png", full_page=True)

def componentes(a, rotulo):
    """Elementos fora da área principal ou com cor própria: modal, erro do formulário, lista suspensa, dica do gráfico, aviso."""
    pg, t = a.pg, a.tag; tema = a.J("document.documentElement.dataset.tema"); esc = tema == "escuro"
    a.nav("vendas"); pg.select_option("#view select[data-c=vper]", "all"); pg.wait_for_timeout(120)
    if not a.mobile:
        pg.hover("#chart6 .vcol >> nth=4"); pg.wait_for_timeout(150)
        check(f"{t} {rotulo} {tema} dica do gráfico visível e legível", (pg.is_visible("#chart6 .vcol >> nth=4 >> .tip"), a.J(AUDIT, "#chart6 .vcol.fim .tip, #chart6") == []), (True, True))
        check(f"{t} {rotulo} {tema} dica do gráfico com cores do tema", (COR(a, "#chart6 .vcol:hover .tip", "backgroundColor"), COR(a, "#chart6 .vcol:hover .tip")),
              ("rgb(248, 248, 250)", "rgb(16, 17, 21)") if esc else ("rgb(27, 28, 34)", "rgb(255, 255, 255)"))
        pg.locator("#chart6").screenshot(path=f"{OUT}/tema_{rotulo}_{t}_{tema}_grafico_dica.png"); pg.mouse.move(5, 5)
    a.nav("estoque"); a.fab_ou("main [data-a=compra]"); a.save()
    check(f"{t} {rotulo} {tema} formulário: mensagem de erro aparece e é legível", (a.err() != "", a.J(AUDIT, "#mo") == []), (True, True))
    check(f"{t} {rotulo} {tema} modal: fundo da superfície e lista suspensa no tema", (COR(a, "#mo .md", "backgroundColor"), COR(a, "#mo select", "backgroundColor"), COR(a, "#mo select", "colorScheme"), COR(a, "#mo select option", "backgroundColor")),
          ("rgb(27, 28, 34)", "rgb(37, 38, 46)" if a.mobile else "rgb(27, 28, 34)", "dark", "rgb(27, 28, 34)") if esc else ("rgb(255, 255, 255)", "rgb(255, 255, 255)", "light", "rgb(255, 255, 255)"))
    pg.focus("#fm [name=nome]"); pg.wait_for_timeout(300)  # a borda tem transição de 150 ms
    check(f"{t} {rotulo} {tema} foco do campo na cor certa", COR(a, "#fm [name=nome]", "borderTopColor"), "rgb(255, 113, 141)" if esc else "rgb(200, 45, 80)")
    pg.screenshot(path=f"{OUT}/tema_{rotulo}_{t}_{tema}_form_erro.png"); a.fechar()
    a.J("window.__sb&&0"); pg.evaluate("()=>{const t=document.getElementById('toast');t.innerHTML='Aviso de teste';t.classList.add('on')}")
    check(f"{t} {rotulo} {tema} aviso (toast) legível", a.J(AUDIT, "#toast"), [])
    pg.evaluate("()=>document.getElementById('toast').classList.remove('on')")

def etapa2(a):
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.nav("geral")
    check(f"{t} E2 tema inicial segue o Windows (escuro)", (a.J("document.documentElement.dataset.tema"), COR(a, "html", "colorScheme")), ("escuro", "dark"))
    cor = a.J("[getComputedStyle(document.body).backgroundColor,getComputedStyle(document.querySelector('.card')).backgroundColor,getComputedStyle(document.body).color,"+PRI+",getComputedStyle(document.querySelector('.btn.pri')).color]")
    check(f"{t} E2 paleta escura (fundo, superfície, texto, botão bordô com texto branco)", cor, ["rgb(16, 17, 21)", "rgb(27, 28, 34)", "rgb(248, 248, 250)", BORDO(a), "rgb(255, 255, 255)"])
    check(f"{t} E2 link sobre fundo escuro em #FF718D", COR(a, "#view .lnk"), "rgb(255, 113, 141)")
    if not a.mobile: check(f"{t} E2 logo: versão escura sem fundo (v2.26; antes plaquinha gelo)", ("logo-escuro.png" in COR(a, ".brand .lg", "content"), COR(a, ".brand .lg", "backgroundColor")), (True, "rgba(0, 0, 0, 0)"))
    auditar(a, "E2"); componentes(a, "E2")

TEMA = lambda a: a.J("document.documentElement.dataset.tema")
BOTAO = lambda a: "#temaBtn" if not a.mobile else ".mtop [data-a=tema]"
def tg(a, teclado=False):
    """Troca o tema. v2.35: no celular o botão só aparece no cabeçalho do Início (e em Perfil); nas outras telas o teste aciona o mesmo botão sem o tocar na tela."""
    pg = a.pg
    if a.mobile: pg.evaluate("document.querySelector('.mtop [data-a=tema]').click()")
    elif teclado: pg.focus(BOTAO(a)); pg.keyboard.press("Enter")
    else: pg.click(BOTAO(a))
    pg.wait_for_timeout(200)
ROT = lambda a: a.J(f"(()=>{{const b=document.querySelector('{BOTAO(a)}');return [b.getAttribute('aria-label'),b.title,b.querySelector('svg path,svg circle')?b.innerHTML.includes('M21 12.8')?'lua':'sol':'']}})()")

def etapa3(a):
    pg, t = a.pg, a.tag; tela = "inicio" if a.mobile else "geral"  # no celular o botão fica no cabeçalho do Início
    ini, outro = ("escuro", "claro") if a.mobile else ("claro", "escuro")  # sem escolha salva: o celular abre escuro; o computador segue o Windows (claro neste teste)
    rot = {"claro": ["Ativar tema escuro", "Ativar tema escuro", "lua"], "escuro": ["Ativar tema claro", "Ativar tema claro", "sol"]}; barra = {"claro": "#F3F5F7", "escuro": "#191C22"}
    salvo = lambda: a.J("localStorage.getItem('stokbrik_v1_tema')")
    a.carregar(dados(), HOJE); a.nav(tela)
    check(f"{t} E3 sem escolha salva: abre no {ini}", (TEMA(a), salvo()), (ini, None))
    pos = a.J(f"(()=>{{const r=document.querySelector('{BOTAO(a)}').getBoundingClientRect();return [r.top<70,innerWidth-r.right<72,r.width>=36]}})()")
    check(f"{t} E3 botão sol/lua no canto superior direito do cabeçalho", pos, [True, True, True])
    check(f"{t} E3 rótulo no {ini}", ROT(a), rot[ini])
    if not a.mobile: check(f"{t} E3 cabeçalho global mostra onde estou", pg.inner_text("#crumb").replace("\n", " "), "Negócio › Visão geral")
    a.J("window.__semRecarga=1"); vw = pg.evaluate_handle("document.getElementById('view').firstElementChild")
    pg.focus(BOTAO(a)); pg.keyboard.press("Enter"); pg.wait_for_timeout(150)
    check(f"{t} E3 Enter no botão ativa o {outro} e salva", (TEMA(a), salvo(), ROT(a)), (outro, outro, rot[outro]))
    check(f"{t} E3 troca sem recarregar nem redesenhar a tela", (a.J("window.__semRecarga"), a.J("location.hash"), vw.evaluate("e=>e.isConnected")), (1, "#" + tela, True))
    check(f"{t} E3 barra do navegador acompanha (theme-color)", a.J("document.querySelector('meta[name=theme-color]').content"), barra[outro])
    pg.keyboard.press("Space"); pg.wait_for_timeout(150)
    check(f"{t} E3 Espaço no botão volta ao {ini}", (TEMA(a), salvo()), (ini, ini))
    if a.mobile:
        pg.click(".mtop [data-a=menuM]"); pg.wait_for_timeout(150)
        check(f"{t} E3 menu do perfil tem a troca de tema", pg.inner_text("#mo [data-a=tema]").strip(), rot[ini][0])
        pg.click("#mo [data-a=tema]"); pg.wait_for_timeout(150)
        check(f"{t} E3 trocar pelo menu mantém o menu aberto e atualiza o rótulo", (TEMA(a), pg.is_visible("#mo .md"), pg.inner_text("#mo [data-a=tema]").strip()), (outro, True, rot[outro][0]))
        pg.screenshot(path=f"{OUT}/tema_e3_{t}_menu_{outro}.png"); pg.click("#mo [data-a=tema]"); a.fechar()
    pg.screenshot(path=f"{OUT}/tema_e3_{t}_{ini}.png")

def campos(a):
    return a.J("[...document.querySelectorAll('#view input:not([type=checkbox]):not([type=range]),#view select,#mo input:not([type=checkbox]):not([type=hidden]):not([type=file]),#mo select,#mo textarea')].filter(e=>e.offsetWidth||e.name).map(e=>e.value)")

def cenario2(a):
    """Claro → escuro → claro com formulário parcialmente preenchido, tabela, menu aberto e dica do gráfico."""
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.J("window.__semRecarga=1")
    if a.mobile: tg(a)  # o celular abre escuro; o roteiro parte do claro
    def trocar():
        tg(a, True)
    # (a) filtros + tabela do Estoque
    a.nav("estoque"); pg.fill("#q", "i"); sit(pg, "todos"); pg.wait_for_timeout(120)
    antes = (a.J("location.hash"), pg.input_value("#q"), pg.inner_text("#qtdLista") if not a.mobile else "", pg.locator(".tblw tbody tr:visible, .plist .prow:visible").count())
    for alvo in ("escuro", "claro"):
        tg(a)
        depois = (a.J("location.hash"), pg.input_value("#q"), pg.inner_text("#qtdLista") if not a.mobile else "", pg.locator(".tblw tbody tr:visible, .plist .prow:visible").count())
        check(f"{t} C2 {alvo}: aba, busca, filtro e linhas da tabela preservados", (TEMA(a), depois), (alvo, antes))
        if not a.mobile:
            cel = COR(a, "#lista tbody tr td", "backgroundColor")
            check(f"{t} C2 {alvo}: tabela muda de cor junto", cel, "rgb(27, 28, 34)" if alvo == "escuro" else "rgb(255, 255, 255)")
            check(f"{t} C2 {alvo}: tabela legível", a.J(AUDIT, "#lista"), [])
        if alvo == "escuro": pg.screenshot(path=f"{OUT}/tema_c2_{t}_estoque_escuro.png")
    # (b) campos da própria tela (busca e listas de Produtos) preenchidos
    a.nav("precos"); pg.fill("#tpq", "a"); pg.select_option("#view select[data-c=tpord]", "nome"); pg.select_option("#view select[data-c=tpcat]", "Móveis")
    pg.wait_for_timeout(120); antes = campos(a)
    for alvo in ("escuro", "claro"):
        tg(a)
        check(f"{t} C2 {alvo}: Produtos mantém a busca e as listas", (TEMA(a), campos(a)), (alvo, antes))
    # (c) janela de cadastro aberta e parcialmente preenchida + "Mais detalhes" aberto; troca pelo teclado (o fundo escurecido cobre o cabeçalho)
    a.nav("estoque"); a.fab_ou("main [data-a=compra]")
    pg.fill("#fm [name=nome]", "Banqueta alta giratória"); pg.fill("#fm [name=valor]", "1.500,00")
    det = pg.locator("#mo details")
    if det.count(): det.first.evaluate("d=>d.open=true")
    antes = campos(a)
    for alvo in ("escuro", "claro"):
        tg(a, True)
        estado = (TEMA(a), pg.is_visible("#mo .md"), campos(a), det.first.evaluate("d=>d.open") if det.count() else None)
        check(f"{t} C2 {alvo}: janela de cadastro continua aberta, com campos e 'Mais detalhes' abertos", estado, (alvo, True, antes, True if det.count() else None))
        check(f"{t} C2 {alvo}: campos e lista suspensa no tema", (COR(a, "#mo input[name=nome]", "backgroundColor"), COR(a, "#mo select", "colorScheme")),
              ("rgb(37, 38, 46)" if a.mobile else "rgb(27, 28, 34)", "dark") if alvo == "escuro" else ("rgb(241, 241, 245)" if a.mobile else "rgb(255, 255, 255)", "light"))
        check(f"{t} C2 {alvo}: janela de cadastro legível", a.J(AUDIT, "#mo"), [])
        if alvo == "escuro": pg.screenshot(path=f"{OUT}/tema_c2_{t}_form_escuro.png")
    a.fechar()
    # (d) dica do gráfico fixada (clique numa coluna) atravessando a troca; no celular a tela Vendas mostra só a lista
    if not a.mobile:
        a.nav("vendas"); pg.select_option("#view select[data-c=vper]", "all"); pg.wait_for_timeout(120)
        pg.locator("#chart6 .vcol >> nth=4").click(); pg.wait_for_timeout(150); info = pg.inner_text("#chartInfo")
        for alvo in ("escuro", "claro"):
            tg(a)
            tip = (pg.is_visible("#chart6 .vcol.on .tip"), pg.inner_text("#chartInfo"), COR(a, "#chart6 .vcol.on .tip", "backgroundColor"), COR(a, "#chart6 .vcol.on i", "backgroundColor"))
            check(f"{t} C2 {alvo}: dica e legenda do gráfico continuam e mudam de cor", tip, (True, info, "rgb(248, 248, 250)" if alvo == "escuro" else "rgb(27, 28, 34)", "rgb(213, 218, 225)" if alvo == "escuro" else "rgb(51, 52, 61)"))
            check(f"{t} C2 {alvo}: dica do gráfico legível", a.J(AUDIT, "#chart6 .vcol.on .tip"), [])
            if alvo == "escuro": pg.locator("#chart6").screenshot(path=f"{OUT}/tema_c2_{t}_grafico_escuro.png")
    check(f"{t} C2 nenhuma recarga de página em todas as trocas", a.J("window.__semRecarga"), 1)

# registra o tema no instante em que o <body> passa a existir (antes de qualquer pintura do conteúdo)
PRIMEIRA = """(()=>{window.__primeira=null;new MutationObserver((m,o)=>{if(document.body){window.__primeira={tema:document.documentElement.getAttribute('data-tema')};o.disconnect()}}).observe(document,{childList:true,subtree:true})})()"""

def windows_escuro():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0

def cenario1e3(p):
    """Perfis de teste temporários (nunca o perfil DEV nem o de produção)."""
    import tempfile, shutil, etapas_6_13 as E
    # 1) primeira abertura, sem preferência: Edge real com perfil novo, tema vindo do Windows
    esc = windows_escuro(); print(f"INFO Windows configurado em tema {'escuro' if esc else 'claro'} (AppsUseLightTheme)")
    perfil = tempfile.mkdtemp(prefix="sbk-tema-perfil-")
    try:
        try: ctx = p.chromium.launch_persistent_context(perfil, channel="msedge", headless=False, color_scheme="null", args=["--window-position=-2400,0"])
        except Exception as e: ctx = None; print("PENDENTE C1 Edge real:", e)
        if ctx:
            pg = ctx.pages[0] if ctx.pages else ctx.new_page(); pg.add_init_script(PRIMEIRA); pg.goto(E.URL); pg.wait_for_timeout(500)
            r = pg.evaluate("[matchMedia('(prefers-color-scheme: dark)').matches,localStorage.getItem('stokbrik_v1_tema'),document.documentElement.dataset.tema,window.__primeira&&window.__primeira.tema]")
            check("C1 Edge real, perfil novo: navegador vê o mesmo tema do Windows", r[0], esc)
            check("C1 sem preferência salva, o app abre no tema do Windows (já antes do <body>)", (r[1], r[2], r[3]), (None, "escuro" if esc else "claro", "escuro" if esc else "claro"))
            pg.screenshot(path=f"{OUT}/tema_c1_edge_windows.png"); ctx.close()
    finally: shutil.rmtree(perfil, ignore_errors=True)
    for so in ("dark", "light"):  # os dois casos do Windows (emulados), cada um com perfil novo
        ctx = p.chromium.launch_persistent_context(tempfile.mkdtemp(prefix="sbk-tema-"), color_scheme=so); pg = ctx.new_page(); pg.add_init_script(PRIMEIRA); pg.goto(E.URL); pg.wait_for_timeout(300)
        check(f"C1 Windows {so}, primeira abertura: tema inicial", (pg.evaluate("document.documentElement.dataset.tema"), pg.evaluate("window.__primeira.tema")), ("escuro", "escuro") if so == "dark" else ("claro", "claro"))
        ctx.close()
    # 3) escolha manual diferente do Windows, fechar e reabrir o mesmo perfil
    for so, escolha in (("dark", "claro"), ("light", "escuro")):
        perfil = tempfile.mkdtemp(prefix="sbk-tema-c3-")
        ctx = p.chromium.launch_persistent_context(perfil, color_scheme=so); pg = ctx.new_page(); pg.goto(E.URL); pg.wait_for_timeout(300)
        ini = pg.evaluate("document.documentElement.dataset.tema"); pg.click("#temaBtn"); pg.wait_for_timeout(150)
        check(f"C3 Windows {so}: abriu em {ini} e o usuário escolheu {escolha}", pg.evaluate("[document.documentElement.dataset.tema,localStorage.getItem('stokbrik_v1_tema')]"), [escolha, escolha])
        pg.evaluate("location.hash='vendas'"); ctx.close()
        ctx = p.chromium.launch_persistent_context(perfil, color_scheme=so); pg = ctx.new_page(); pg.add_init_script(PRIMEIRA); pg.goto(E.URL); pg.wait_for_timeout(300)
        r = pg.evaluate("[document.documentElement.dataset.tema,window.__primeira&&window.__primeira.tema,getComputedStyle(document.body).backgroundColor,document.querySelector('#temaBtn').getAttribute('aria-label')]")
        fundo = "rgb(244, 244, 247)" if escolha == "claro" else "rgb(16, 17, 21)"
        rot = "Ativar tema escuro" if escolha == "claro" else "Ativar tema claro"
        check(f"C3 reaberto (Windows {so}): escolha {escolha} mantida, já definida antes do <body>, fundo e rótulo certos", r, [escolha, escolha, fundo, rot])
        pg.screenshot(path=f"{OUT}/tema_c3_{so}_{escolha}_reaberto.png"); ctx.close(); shutil.rmtree(perfil, ignore_errors=True)
    # 3 no Edge real (mesmo navegador do app no Windows), escolhendo o tema oposto ao do Windows
    perfil = tempfile.mkdtemp(prefix="sbk-tema-c3edge-"); oposto = "claro" if esc else "escuro"
    try:
        abrir = lambda: p.chromium.launch_persistent_context(perfil, channel="msedge", headless=False, color_scheme="null", args=["--window-position=-2400,0"])
        ctx = abrir(); pg = ctx.pages[0] if ctx.pages else ctx.new_page(); pg.goto(E.URL); pg.wait_for_timeout(400)
        pg.click("#temaBtn"); pg.wait_for_timeout(150); ctx.close()
        ctx = abrir(); pg = ctx.pages[0] if ctx.pages else ctx.new_page(); pg.add_init_script(PRIMEIRA); pg.goto(E.URL); pg.wait_for_timeout(400)
        r = pg.evaluate("[localStorage.getItem('stokbrik_v1_tema'),window.__primeira&&window.__primeira.tema,document.documentElement.dataset.tema]")
        check(f"C3 Edge real (Windows {'escuro' if esc else 'claro'}): escolha {oposto} persistiu ao reabrir, já antes do <body>", r, [oposto, oposto, oposto])
        pg.screenshot(path=f"{OUT}/tema_c3_edge_reaberto.png"); ctx.close()
    except Exception as e: print("PENDENTE C3 Edge real:", e)
    finally: shutil.rmtree(perfil, ignore_errors=True)
    # o script do tema vem antes de qualquer estilo e do <body> no HTML (sem clarão)
    html = (pathlib.Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
    check("C3 script do tema antes dos estilos e do <body>", html.index("stokbrik_v1_tema") < html.index("<style") < html.index("<body"), True)

descartar = lambda d: d.accept() if "Descartar" in d.message else d.dismiss()  # fechar uma janela com campos preenchidos pergunta antes

with sync_playwright() as p:
    b = p.chromium.launch(); pg_err = []
    for tag, vp, mob in [("win1440", {"width": 1440, "height": 900}, False), ("win1024", {"width": 1024, "height": 700}, False), ("mob390", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob); pg = ctx.new_page()
        pg.on("pageerror", lambda e, tag=tag: pg_err.append(f"{tag}: {e}")); pg.on("dialog", descartar)
        a = App(pg, tag, mob)
        if 1 in ETAPAS: etapa1(a)
        if 3 in ETAPAS: etapa3(a)
        if 4 in ETAPAS: cenario2(a)
        ctx.close()
        if 2 in ETAPAS:  # Windows em tema escuro (emulado no navegador de teste)
            ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob, color_scheme="dark"); pg = ctx.new_page()
            pg.on("pageerror", lambda e, tag=tag: pg_err.append(f"{tag}: {e}")); pg.on("dialog", descartar)
            etapa2(App(pg, tag, mob)); ctx.close()
    b.close()
    if 4 in ETAPAS: cenario1e3(p)
    check("sem erros de JavaScript", pg_err, [])
if REF: print("\nREFERÊNCIA (etapa 1):\n" + "\n".join(REF))
print("\nFALHAS:", errors or "nenhuma"); sys.exit(1 if errors else 0)
