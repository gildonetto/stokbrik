"""v2.24 — redesign em estilo painel (menu lateral agrupado, indicadores, tabelas).
Testa só o que a atualização mudou:
  1. Indicadores da Visão geral: os valores que a v2.23 mostrava para estes mesmos dados, na mesma data e nos mesmos períodos.
  2. Navegação: grupos, item ativo, modo recolhido / janela reduzida, barra do celular.
  3. Tabelas de Estoque, Vendas e Clientes: colunas, valores à direita, ações alcançáveis em janelas menores.
Uso: python tests/redesign_dashboard.py   (capturas em tests/screens/rd_*.png)"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from etapas_6_13 import check, prod, base, App, OUT, errors, venda_fiada, CLI
from _nav import sit
from playwright.sync_api import sync_playwright

HOJE = "2026-11-28"
VAZIO = {"p": {}, "m": {}, "c": {}, "b": {}, "md": {}, "an": {}, "tp": {}, "cfg": {"loja": "Loja Teste"}}

def dados():
    d = base(c=CLI, p={
        "x": prod("x", "Luminária de mesa articulada com duas lâmpadas", 1200, pret=1800, data="2026-09-01"),
        "y": prod("y", "Espelho redondo 60 cm", 1400, cat="Decoração", data="2026-11-10", pret=2100),
        "z": prod("z", "Abajur de cerâmica", 220, cat="Acessórios", data="2026-11-15", sit="assist"),
        "w": prod("w", "Mesa de jantar", 1500, cat="Cozinha", data="2026-10-02",
                  venda={"data": "2026-11-20", "preco": 2300, "plat": "Loja física", "platOutro": "", "taxas": 50, "frete": 30, "cli": "c2", "forma": "vista"}),
        "u": prod("u", "Relógio", 300, cat="Iluminação", data="2026-09-05",
                  venda={"data": "2026-10-08", "preco": 420, "plat": "Feira do bairro", "platOutro": "", "taxas": 40, "frete": 0, "forma": "vista"}),
        "v": venda_fiada("v", "Poltrona de linho", 2000, ["2026-12-10", "2027-01-10"], data="2026-11-12", entrada=500, custo=1300)},
        b={"b1": {"id": "b1", "nome": "Relógio de pulso", "valor": 300, "data": "2026-11-01"}})
    d["p"]["x"]["vend"] = "c1"
    return d

# v2.37: a Visão geral virou painel (sem cartões .kpi); cada indicador antigo é lido pelo id do valor equivalente
KPIS = """()=>{if(!document.querySelector('#view .kpis.ov'))return Object.fromEntries([...document.querySelectorAll('#view .kpi')].map(k=>[
  k.querySelector('.kl').innerText.trim().replace(/^Valor recebido em vendas$/,'Vendas do período'),
  k.querySelector('.kv').innerText.trim()]));
  const M={'Vendas do período':'gReceb','Lucro realizado':'lucroReal','Capital em estoque':'kEst','A receber':'gAReceber','Caixa disponível':'kCaixa',
    'Vendas realizadas':'gQtd','Ticket médio':'gTicket','Lucro estimado':'gEstim','Capital potencial':'gPot'};
  return Object.fromEntries(Object.entries(M).filter(([k,i])=>document.getElementById(i)).map(([k,i])=>[k,document.getElementById(i).innerText.trim()]))}"""
IDS = ["gReceb", "lucroReal", "kEst", "kCaixa", "evCaixa", "evEst", "evLuc"]

def ler(a, per):
    pg = a.pg
    a.nav("geral"); pg.select_option("#view select[data-c=per]", per); pg.wait_for_timeout(150)
    v = {i: (pg.inner_text("#" + i) if pg.locator("#" + i).count() else None) for i in IDS}
    v["kpis"] = a.J(KPIS); v["kper_estado"] = pg.inner_text("#kPer")
    v["aReceber"] = a.J("window.__sb.abertas().reduce((s,x)=>s+x.pc.valor,0)")
    return v

# o que a v2.23 (antes do redesenho) mostrava para estes mesmos dados em 28/11/2026
SEM, TUDO = "Sem base de comparação", "Escolha um mês para comparar com o anterior"
REFERENCIA = {
    "2026-11": dict(gReceb="R$ 2.800,00", lucroReal="R$ 895,00", kEst="R$ 2.820,00", kCaixa="R$ 180,00", vendas="2", ticket="R$ 2.150,00", estado="Em andamento",
                    evCaixa="− R$ 200,00 (−52,6%)", evEst="▲ + R$ 120,00 (+4,4%)", evLuc="+ R$ 815,00 (+1.018,8%)"),
    "2026-10": dict(gReceb="R$ 420,00", lucroReal="R$ 80,00", kEst="R$ 2.700,00", kCaixa="R$ 380,00", vendas="1", ticket="R$ 420,00", estado="Fechamento em 31/10/2026",
                    evCaixa="+ R$ 1.880,00 (+125,3%)", evEst="▲ + R$ 1.200,00 (+80%)", evLuc="+ R$ 80,00 (—)"),
    "2026-09": dict(gReceb="R$ 0,00", lucroReal="R$ 0,00", kEst="R$ 1.500,00", kCaixa="− R$ 1.500,00", vendas="0", ticket="R$ 0,00", estado="Fechamento em 30/09/2026",
                    evCaixa=SEM, evEst=SEM, evLuc=SEM),
    "all": dict(gReceb="R$ 3.220,00", lucroReal="R$ 975,00", kEst="R$ 2.820,00", kCaixa="R$ 180,00", vendas="3", ticket="R$ 1.573,33", estado="Todo o histórico até 28/11/2026",
                evCaixa=TUDO, evEst=TUDO, evLuc=TUDO),
}

def comparar_indicadores(b):
    """Mesmos dados, mesma data e mesmos períodos: mudar o desenho da tela não pode mudar os números."""
    nb = lambda s: s.replace("R$ ", "R$\xa0")
    ctx = b.new_context(viewport={"width": 1440, "height": 900}); pg = ctx.new_page()
    a = App(pg, "painel", False); a.carregar(dados(), HOJE)
    for per, ref in REFERENCIA.items():
        n = ler(a, per)
        for i in IDS: check(f"indicadores {per}: #{i} igual à v2.23", n[i], nb(ref[i]))
        cartoes = {"Vendas do período": ref["gReceb"], "Lucro realizado": ref["lucroReal"], "Capital em estoque": ref["kEst"], "A receber": "R$ 1.500,00", "Caixa disponível": ref["kCaixa"],
                   "Vendas realizadas": ref["vendas"], "Ticket médio": ref["ticket"], "Lucro estimado": "R$ 1.300,00", "Capital potencial": "R$ 300,00"}
        check(f"indicadores {per}: os {len(cartoes)} indicadores com o mesmo valor", n["kpis"], {k: nb(v) for k, v in cartoes.items()})
        check(f"indicadores {per}: A receber = soma das parcelas em aberto", n["aReceber"], 1500)
        check(f"indicadores {per}: estado do período ({ref['estado']})", ref["estado"] in n["kper_estado"], True)
    ctx.close()

def navegacao(a):
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.nav("geral")
    if a.mobile:
        check(f"{t} nav: barra inferior com 5 abas", pg.locator("#tabbar button").count(), 5)
        return
    check(f"{t} nav: 3 grupos", pg.locator("#nav .ng .ngl").all_text_contents(), ["Negócio", "Catálogo", "Patrimônio"])
    check(f"{t} nav: 8 itens, nenhum rótulo de grupo é botão", pg.locator("#nav button").count(), 8)
    for v, rot in [("estoque", "Estoque"), ("vendas", "Vendas"), ("clientes", "Clientes"), ("precos", "Produtos"), ("geral", "Visão geral")]:
        pg.click(f"#nav >> text={rot}" if a.J("innerWidth>1100&&!document.body.classList.contains('mini')") else f"#nav [data-v={v}]"); pg.wait_for_timeout(120)
        on = a.J("[...document.querySelectorAll('#nav button.on')].map(b=>[b.dataset.v,b.getAttribute('aria-current')])")
        check(f"{t} nav: clicar {rot} ativa só ele (aria-current=page)", (a.J("location.hash"), on), ("#" + v, [[v, "page"]]))
    cor = a.J("(()=>{const b=document.querySelector('#nav button.on'),p=document.createElement('i');p.style.color='var(--c)';document.body.append(p);const c=getComputedStyle(p).color;p.remove();return[getComputedStyle(b).color===c,getComputedStyle(b,'::before').backgroundColor===c,c]})()")
    branco = a.J("(()=>{const b=document.querySelector('#nav button.on');return [getComputedStyle(b).color,getComputedStyle(b,'::before').backgroundColor]})()")
    check(f"{t} nav: ativo com texto e marcador brancos sobre a lateral bordô (v2.37)", branco, ["rgb(255, 255, 255)", "rgb(255, 255, 255)"])
    compacto = a.J("innerWidth<=1100") or a.J("document.body.classList.contains('mini')")
    vis = a.J("[...document.querySelectorAll('#nav .ngl')].map(e=>e.getBoundingClientRect().height>4&&getComputedStyle(e).display!=='none')")
    check(f"{t} nav: rótulos de grupo {'viram divisória' if compacto else 'visíveis'}", vis, [not compacto] * 3)
    usr = a.J("(()=>{const r=document.querySelector('.sfoot .usr .av').getBoundingClientRect();return[r.width>0,document.querySelector('#pfIni').textContent]})()")
    check(f"{t} nav: perfil com iniciais da loja visível", usr, [True, "LT"])
    check(f"{t} nav: nome da loja {'oculto' if compacto else 'visível'} no rodapé", a.J("document.querySelector('.sfoot .usr .ut').offsetWidth>0"), not compacto)
    check(f"{t} nav: todos os itens cabem acima do rodapé da barra", a.J("(()=>{const f=document.querySelector('.sfoot').getBoundingClientRect().top;return [...document.querySelectorAll('#nav button')].every(b=>b.getBoundingClientRect().bottom<=f+1)})()"), True)
    check(f"{t} nav: sem rolagem lateral",a.J("document.documentElement.scrollWidth<=innerWidth"), True)

def tabelas(a):
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE)
    def cab(sel): return a.J(f"[...document.querySelectorAll('{sel} thead th')].filter(e=>getComputedStyle(e).display!=='none').map(e=>e.innerText.trim())")
    def direita(sel): return a.J(f"[...document.querySelectorAll('{sel} td.n')].filter(e=>getComputedStyle(e).display!=='none').every(e=>getComputedStyle(e).textAlign==='right')")
    def acoes(sel): return a.J(f"[...document.querySelectorAll('{sel} tbody td.ac')].every(e=>{{const r=e.getBoundingClientRect(),b=e.querySelector('.btn');const rb=b.getBoundingClientRect();return rb.right<=innerWidth&&rb.left>=0&&rb.width>0}})")
    largo = a.J("innerWidth>1360")
    # Estoque
    a.nav("estoque"); sit(pg, "todos"); pg.wait_for_timeout(100)
    esperado = ["Produto", "Situação"] + (["Comprado em"] if largo else []) + ["Custo total", "Preço anunciado", "Diferença", "Ações"]
    check(f"{t} estoque: colunas", cab("#lista"), esperado)
    check(f"{t} estoque: contador de produtos", pg.inner_text("#qtdLista"), "6 produtos")
    pg.fill("#q", "espelho"); pg.wait_for_timeout(120)
    check(f"{t} estoque: busca + contador", (pg.locator(".tblw tbody tr").count(), pg.inner_text("#qtdLista")), (1, "1 de 6 produtos"))
    check(f"{t} estoque: diferença compara anunciado × custo", pg.inner_text("#lista tbody tr >> nth=0 >> td.n >> nth=2").split("\n")[0], "≈ + R$\xa0700,00")
    pg.fill("#q", ""); pg.wait_for_timeout(120)
    check(f"{t} estoque: valores à direita", direita("#lista"), True)
    check(f"{t} estoque: ações de cada linha visíveis na janela", acoes("#lista"), True)
    check(f"{t} estoque: sem rolagem lateral da página", a.J("document.documentElement.scrollWidth<=innerWidth"), True)
    pg.screenshot(path=f"{OUT}/rd_{t}_estoque.png", full_page=True)
    # Vendas
    a.nav("vendas"); pg.select_option("#view select[data-c=vper]", "all"); pg.wait_for_timeout(150)
    esperado = ["Produto", "Data", "Pagamento", "Venda"] + (["Custo", "Taxas + frete"] if largo else []) + ["Lucro líquido", "Ações"]
    check(f"{t} vendas: colunas (produto, data, valor e pagamento primeiro)", cab("#view .card .tbl:not(.est-t)"), esperado)
    pag = pg.locator("#view .tbl:not(.est-t) tbody tr td:nth-child(3)").all_inner_texts()
    check(f"{t} vendas: situação do pagamento em cada linha", sorted(x.strip() for x in pag), ["Fiado · 0/2 recebidas", "À vista · recebido", "À vista · recebido"])
    check(f"{t} vendas: valores à direita", direita("#view .tbl:not(.est-t)"), True)
    check(f"{t} vendas: editar e desfazer visíveis na janela", acoes("#view .tbl:not(.est-t)"), True)
    check(f"{t} vendas: gráfico de 6 meses em colunas, acima da tabela", a.J("(()=>{const g=document.querySelector('#chart6'),tb=document.querySelector('#view .tbl');return !!g&&g.querySelectorAll('.vcol').length===6&&g.getBoundingClientRect().top<tb.getBoundingClientRect().top})()"), True)
    check(f"{t} vendas: sem rolagem lateral da página", a.J("document.documentElement.scrollWidth<=innerWidth"), True)
    pg.screenshot(path=f"{OUT}/rd_{t}_vendas.png", full_page=True)
    # Clientes
    a.nav("clientes")
    cols = a.J("[...document.querySelectorAll('#clh span')].map(e=>e.innerText.trim())")
    check(f"{t} clientes: cabeçalho das colunas de compradores", cols, ["", "Nome", "Contato", "Compras", "Em aberto"])
    lin = a.J("""(()=>{const r=document.querySelector('#cl .mc');const s=getComputedStyle(r),t=e=>r.querySelector(e).getBoundingClientRect();
      const h=[...document.querySelectorAll('#clh span')].map(e=>e.getBoundingClientRect().left),c=['.th','b','.c2','.c3','.v'].map(e=>t(e).left);
      return [s.display,s.gridTemplateColumns.split(' ').length,Math.abs(t('b').top-t('.c2').top)<4&&Math.abs(t('b').top-t('.v').top)<8,c.every((x,i)=>i===4||Math.abs(x-h[i])<2),r.querySelector('.nx').offsetWidth>0]})()""")
    check(f"{t} clientes: compradores em linhas com 5 colunas alinhadas ao cabeçalho", lin, ["grid", 5, True, True, False])
    pg.fill("#cq", "zzz"); pg.wait_for_timeout(100)
    check(f"{t} clientes: busca sem resultado esconde o cabeçalho", (pg.locator("#cl [data-n]:visible, #clm [data-n]:visible").count(), pg.is_visible("#clh")), (0, False))
    pg.fill("#cq", ""); pg.wait_for_timeout(100)
    pg.locator("[data-a=fichaCli]:visible").first.click(); pg.wait_for_timeout(150)
    check(f"{t} clientes: linha abre a ficha do cliente", pg.locator("#mo #cNome").count(), 1)
    a.fechar(); pg.screenshot(path=f"{OUT}/rd_{t}_clientes.png", full_page=True)
    pg.click("[data-a=cliTab][data-k=vend]"); pg.wait_for_timeout(120)
    v = pg.inner_text("#fornecedores")
    check(f"{t} clientes: fornecedores com produto comprado e total", ("Luminária de mesa articulada" in v, "R$\xa01.200,00" in v), (True, True))
    pg.click("#fornecedores [data-a=fichaCli] >> nth=0"); pg.wait_for_timeout(150)
    check(f"{t} clientes: fornecedor abre a ficha (vínculo com a compra)", "Luminária de mesa articulada" in pg.inner_text("#cVend"), True)
    a.fechar(); pg.screenshot(path=f"{OUT}/rd_{t}_fornecedores.png", full_page=True)

def visao_geral(a):
    """v2.37: Visão geral no modelo do painel (período + posição). Substitui as checagens de layout da v2.24
    (4 indicadores com selo, #chart6 abaixo de .kpis.k4); os valores continuam comparados com a v2.23 em comparar_indicadores()."""
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.nav("geral")
    check(f"{t} geral: período em andamento no rótulo", ("NOVEMBRO" in pg.inner_text("#kPer").upper(), "EM ANDAMENTO" in pg.inner_text("#kPer").upper()), (True, True))
    check(f"{t} geral: lucro por mês com 6 colunas, mês atual destacado por último", a.J("[document.querySelectorAll('#chartL .ovb').length,[...document.querySelectorAll('#chartL .ovb')].findIndex(e=>e.classList.contains('on'))]"), [6, 5])
    check(f"{t} geral: posição de hoje", "posição em 28/11/2026" in pg.inner_text("#view"), True)
    pend = a.J("[...document.querySelectorAll('#view .ovp .tx b')].map(e=>e.innerText.trim())")
    check(f"{t} geral: precisa da sua atenção (parado +30 dias e em conserto)", pend, ["1 item parado há +30 dias", "1 item em entrega ou conserto"])
    pg.select_option("#view select[data-c=per]", "2026-10"); pg.wait_for_timeout(150)
    check(f"{t} geral: mês fechado mostra a data do saldo", ("Fechamento em 31/10/2026" in pg.inner_text("#kPer"), "posição em 31/10/2026" in pg.inner_text("#view")), (True, True))
    if not a.mobile:
        cols = a.J("getComputedStyle(document.querySelector('#view .ovh')).gridTemplateColumns.split(' ').length")
        check(f"{t} geral: lucro e gráfico em {2 if a.J('innerWidth>1180') else 1} coluna(s)", cols, 2 if a.J("innerWidth>1180") else 1)
        check(f"{t} geral: valores não vazam", a.J("[...document.querySelectorAll('#view .ovbig, #view .ovst b, #view .ovtile b')].every(e=>e.scrollWidth<=e.clientWidth+1)"), True)
    check(f"{t} geral: sem rolagem lateral", a.J("document.documentElement.scrollWidth<=innerWidth"), True)
    pg.select_option("#view select[data-c=per]", "2026-11"); pg.wait_for_timeout(150)
    pg.screenshot(path=f"{OUT}/rd_{t}_geral.png", full_page=True)
    a.carregar(VAZIO, HOJE); a.nav("geral")
    check(f"{t} geral vazia: estoque vazio com botão de primeira compra e nada pendente", (pg.locator("#view .empty [data-a=compra]").count(), pg.locator("#view .ovp").count()), (1, 0))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg_err = []
    comparar_indicadores(b)
    for tag, vp, mob, mini in [("win1920", {"width": 1920, "height": 1040}, False, False), ("win1280", {"width": 1280, "height": 720}, False, False),
                               ("win1024", {"width": 1024, "height": 700}, False, False), ("win1440-recolhido", {"width": 1440, "height": 900}, False, True),
                               ("mob390", {"width": 390, "height": 844}, True, False)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob); pg = ctx.new_page()
        pg.on("pageerror", lambda e, tag=tag: pg_err.append(f"{tag}: {e}"))
        a = App(pg, tag, mob)
        if mini: pg.add_init_script("localStorage.setItem('stokbrik_v1_mini','1')")
        navegacao(a)
        if mini: continue
        visao_geral(a)
        if not mob: tabelas(a)
        else:
            a.carregar(dados(), HOJE)
            for v in ("estoque", "vendas", "clientes"):
                a.nav(v); check(f"{tag} {v}: celular continua em cartões, sem rolagem lateral", (pg.locator(".cards .mc:visible, .plist .prow:visible, #clm [data-a=fichaCli]:visible, #cl .mc:visible, #fornecedores .mc:visible").count() > 0, a.J("document.documentElement.scrollWidth<=innerWidth")), (True, True))
                pg.screenshot(path=f"{OUT}/rd_{tag}_{v}.png", full_page=True)
        ctx.close()
    b.close()
    check("sem erros de JavaScript", pg_err, [])
print("\nFALHAS:", errors or "nenhuma"); sys.exit(1 if errors else 0)
