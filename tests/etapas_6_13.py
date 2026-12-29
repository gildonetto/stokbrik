"""Etapas 6 a 13 (v2.8 em diante). Cada etapa tem uma função; rode todas ou escolha:
   python tests/etapas_6_13.py            -> todas
   python tests/etapas_6_13.py 6 9 12     -> só essas
Computador (1440 px) e celular (390 px), com dados fictícios."""
from playwright.sync_api import sync_playwright
from _nav import an_del, clicar_compra, filtro_plat, sit
import datetime, json, pathlib, sys

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
N = "\xa0"
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)
def R(v):  # R$ no formato do app
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−\xa0R$" + N + s[1:]) if v < 0 else "R$" + N + s

def prod(i, nome, valor, **kw):
    d = {"id": i, "nome": nome, "cat": "Móveis", "cond": "Novo", "acess": "", "data": "2026-11-01", "valor": valor,
         "pret": 0, "plat": "Loja física", "platOutro": "", "pag": "Pix", "obs": "", "foto": None, "desp": [], "criado": 1}
    d.update(kw); return d
def base(**kw):
    d = {"p": {}, "m": {"m1": {"id": "m1", "tipo": "entrada", "desc": "Capital inicial", "valor": 3000, "data": "2026-10-01"}},
         "c": {}, "b": {}, "cfg": {"loja": "Loja Teste"}}
    d.update(kw); return d

class App:
    def __init__(s, pg, tag, mobile): s.pg, s.tag, s.mobile = pg, tag, mobile
    S = property(lambda s: s.pg.evaluate("window.__sb.S()"))
    def J(s, js, *a): return s.pg.evaluate(js, *a)
    def carregar(s, dados, data=None):
        if data: s.relogio(data)
        s.pg.goto(URL); s.pg.evaluate("d=>{localStorage.clear();localStorage.setItem('stokbrik_v1',JSON.stringify(d))}", dados); s.recarregar()
    def relogio(s, iso):
        s.pg.clock.set_fixed_time(datetime.datetime.fromisoformat(iso + "T12:00:00"))
    def recarregar(s): s.pg.reload(); s.pg.wait_for_timeout(350)
    def fechar(s):
        while not s.pg.locator("#mo").is_hidden(): s.pg.click("#mo [data-a=fechar]"); s.pg.wait_for_timeout(80)
    def nav(s, v):
        s.fechar(); s.pg.evaluate("v=>location.hash=v", v); s.pg.wait_for_timeout(150)
    def save(s): s.pg.click("#mo .mf .btn.pri"); s.pg.wait_for_timeout(200)
    def err(s): return s.pg.inner_text("#ferr") if s.pg.locator("#ferr").count() else ""
    def fab_ou(s, sel):
        s.pg.locator(sel).locator("visible=true").first.click()
        s.pg.wait_for_timeout(120)
    def abrir(s, nome):
        s.nav("estoque"); sit(s.pg, "todos"); s.pg.fill("#q", nome); s.pg.wait_for_timeout(100)
        s.pg.click(".plist .prow >> nth=0" if s.mobile else ".tblw tbody tr .pn >> nth=0"); s.pg.wait_for_timeout(150)
    def pid(s, nome): return next(k for k, v in s.S["p"].items() if v["nome"] == nome)
    def caixa(s): return s.J("window.__sb.caixa().saldo")
    def toast(s): return s.pg.inner_text("#toast")
    def shot(s, nome, full=True): s.pg.screenshot(path=f"{OUT}/e{nome}_{s.tag}.png", full_page=full)

# ---------------- ETAPA 6 ----------------
def etapa6(a):
    t, pg = a.tag, a.pg
    a.carregar(base())
    cx0 = a.caixa()
    def novo(nome, compra, valor):
        a.nav("pessoal"); a.fab_ou("main [data-a=bemNovo]")
        pg.fill("#fm [name=nome]", nome); pg.fill("#fm [name=compra]", compra); pg.fill("#fm [name=valor]", valor); a.save()
    novo("Violão", "1.200", "1.450"); novo("Caixa organizadora", "", "500,50")
    check(f"{t} 6 total 1.950,50", (a.J("window.__sb.capPot()"), pg.inner_text("#capPot")), (1950.5, R(1950.5)))
    cid = next(k for k, v in a.S["b"].items() if v["nome"] == "Violão")
    check(f"{t} 6 valor de compra salvo", a.S["b"][cid]["compra"], 1200)
    sid = next(k for k, v in a.S["b"].items() if v["nome"] == "Caixa organizadora")
    check(f"{t} 6 compra desconhecida = Não informado", (a.S["b"][sid]["compra"], "Não informado" in pg.inner_text(f"#bens .li[data-id='{sid}']")), (None, True))
    pg.click(f"#bens .li[data-id='{cid}'] .tx"); pg.wait_for_timeout(120)
    check(f"{t} 6 edição mostra os dois valores", (pg.input_value("#fm [name=compra]"), pg.input_value("#fm [name=valor]")), ("1.200,00", "1.450,00"))
    pg.fill("#fm [name=valor]", "1.400"); a.save(); a.recarregar(); a.nav("pessoal")
    check(f"{t} 6 após reduzir e recarregar: 1.900,50", (a.J("window.__sb.capPot()"), pg.inner_text("#capPot")), (1900.5, R(1900.5)))
    check(f"{t} 6 custo original preservado", (a.S["b"][cid]["compra"], R(1200) in pg.inner_text(f"#bens .li[data-id='{cid}']")), (1200, True))
    check(f"{t} 6 caixa inalterado", a.caixa(), cx0)
    check(f"{t} 6 nada no caixa/estoque/lucro", (a.S["p"], len(a.S["m"]), a.J("window.__sb.movs().length")), ({}, 1, 1))
    pg.fill("#fm [name=valor]", "") if False else None
    a.shot("6_pessoal")
    # bem antigo (v2.5) sem valor de compra
    a.carregar(base(b={"old": {"id": "old", "nome": "Relógio antigo", "valor": 300, "data": "2026-11-01"}}))
    a.nav("pessoal")
    check(f"{t} 6 antigo: estimativa preservada e Não informado", (pg.inner_text("#capPot"), "Não informado" in pg.inner_text("#bens")), (R(300), True))
    pg.click("#bens .li[data-id='old'] .tx"); pg.wait_for_timeout(120)
    check(f"{t} 6 antigo: compra vazia na edição", pg.input_value("#fm [name=compra]"), "")
    pg.fill("#fm [name=nome]", "Relógio antigo dourado"); a.save(); a.recarregar()
    b = a.S["b"]["old"]
    check(f"{t} 6 antigo: editável sem informar compra", (b["nome"], b["valor"], b.get("compra")), ("Relógio antigo dourado", 300, None))
    a.nav("pessoal"); a.fab_ou("main [data-a=bemNovo]")
    pg.fill("#fm [name=nome]", "X"); pg.fill("#fm [name=compra]", "-5"); pg.fill("#fm [name=valor]", "10"); a.save()
    check(f"{t} 6 compra negativa recusada", a.err(), "O valor de compra não pode ser negativo.")

# ---------------- ETAPA 7 ----------------
def nova_compra(a, nome, valor, plat="Loja física", pag="Pix", cartao=None, outro=None, sit=None):
    pg = a.pg; a.nav("estoque"); clicar_compra(a.pg); a.pg.wait_for_timeout(120)
    pg.fill("#fm [name=nome]", nome); pg.fill("#fm [name=valor]", valor)
    pg.select_option("#fm [name=plat]", plat)
    if outro is not None: pg.fill("#fm [name=platOutro]", outro)
    pg.select_option("#fm [name=pag]", pag)
    if cartao is not None: pg.fill("#fm [name=cartao]", cartao)
    if sit is not None: pg.select_option("#fm [name=sit]", sit)
    a.save()

def etapa7(a):
    t, pg = a.tag, a.pg
    a.carregar(base(p={"old": prod("old", "Baú antigo", 120, plat="LOJA02", pag=None)}))
    cx0 = a.caixa()
    nova_compra(a, "Item Pix", "100", pag="Pix"); nova_compra(a, "Item Dinheiro", "200", pag="Dinheiro")
    nova_compra(a, "Item Cartão", "300", pag="Cartão de crédito", cartao="Cartão da loja")
    check(f"{t} 7 caixa −600 (uma saída por compra)", a.caixa(), cx0 - 600)
    a.recarregar()
    for nome, esp in [("Item Pix", "Pix"), ("Item Dinheiro", "Dinheiro"), ("Item Cartão", "Cartão de crédito · Cartão da loja")]:
        a.abrir(nome); check(f"{t} 7 detalhes {nome}", pg.inner_text("#fPag").split("\n")[-1], esp)
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    check(f"{t} 7 reabre cartão com identificador", (pg.input_value("#fm [name=pag]"), pg.input_value("#fm [name=cartao]")), ("Cartão de crédito", "Cartão da loja"))
    pg.select_option("#fm [name=pag]", "Pix"); a.save(); a.recarregar(); a.abrir("Item Cartão")
    check(f"{t} 7 detalhes passam a Pix sem cartão", (pg.inner_text("#fPag").split("\n")[-1], "Cartão da loja" in pg.inner_text("#mo")), ("Pix", False))
    check(f"{t} 7 editar pagamento não lança despesa de novo", (a.caixa(), sum(1 for m in a.J("window.__sb.movs()") if m["desc"] == "Compra · Item Cartão")), (cx0 - 600, 1))
    a.abrir("Baú antigo")
    check(f"{t} 7 compra antiga: pagamento Não informado", pg.inner_text("#fPag").split("\n")[-1], "Não informado")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120); pg.fill("#fm [name=nome]", "Baú antigo reformado"); a.save()
    check(f"{t} 7 compra antiga editável sem pagamento", (a.toast(), a.S["p"]["old"]["nome"], a.S["p"]["old"].get("pag")), ("Compra atualizada", "Baú antigo reformado", None))

# ---------------- ETAPA 8 ----------------
def vender(a, nome, preco, plat="Loja física", outro=None, taxas=None, frete=None, salvar=True):
    pg = a.pg; a.abrir(nome); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", preco); pg.select_option("#fm [name=plat]", plat)
    if outro is not None: pg.fill("#fm [name=platOutro]", outro)
    if taxas is not None: pg.fill("#fm [name=taxas]", taxas)
    if frete is not None: pg.fill("#fm [name=frete]", frete)
    if salvar: a.save()

def etapa8(a):
    t, pg = a.tag, a.pg
    antigo = prod("ant", "Relógio antigo", 400, plat="REDE01", pag=None,
                  venda={"data": "2026-11-05", "preco": 650, "plat": "LOJA01", "platOutro": "", "taxas": 0, "frete": 0})
    a.carregar(base(p={"ant": antigo}))
    nova_compra(a, "Mesa X", "1000", plat="Loja online", pag="Cartão de crédito", cartao="Cartão da loja")
    a.abrir("Mesa X"); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    ops = pg.eval_on_selector_all("#fm [name=plat] option", "o=>o.filter(x=>x.value).map(x=>[x.value,x.textContent])")
    check(f"{t} 8 venda: mesmas opções e diferença Loja física/Loja online clara", ops, [["Loja física", "Loja física · entrega na hora"], ["Loja online", "Loja online · com envio"], ["Redes sociais", "Redes sociais"], ["Indicação", "Indicação"], ["Outros", "Outros"]])
    a.fechar()
    vender(a, "Mesa X", "1300", plat="Loja física")
    a.recarregar(); a.abrir("Mesa X"); dl = pg.inner_text("#mo .dl")
    check(f"{t} 8 três informações independentes", (pg.inner_text("#fPlat").split("\n")[-1].split(" · ")[0], pg.inner_text("#fPag").split("\n")[-1], "Loja física · " in dl.split("Vendido em")[1]), ("Loja online", "Cartão de crédito · Cartão da loja", True))
    p = a.S["p"][a.pid("Mesa X")]
    check(f"{t} 8 dados", (p["plat"], p["pag"], p["cartao"], p["venda"]["plat"]), ("Loja online", "Cartão de crédito", "Cartão da loja", "Loja física"))
    a.shot("8_ficha", full=False)
    # venda em Outros
    nova_compra(a, "Quadro Y", "50", plat="Indicação")
    vender(a, "Quadro Y", "90", plat="Outros", salvar=False); a.save()
    check(f"{t} 8 venda Outros sem nome recusada", a.err(), "Informe o nome do canal.")
    pg.fill("#fm [name=platOutro]", "  "); a.save(); check(f"{t} 8 venda Outros só espaços recusada", a.err(), "Informe o nome do canal.")
    pg.fill("#fm [name=platOutro]", "Feira do bairro"); a.save(); a.recarregar(); a.abrir("Quadro Y")
    dl = pg.inner_text("#mo .dl")
    check(f"{t} 8 venda Outros mostra o nome", ("Feira do bairro · " in dl, "Outros" in dl), (True, False))
    pg.click("#mo .mf >> text=Editar venda"); pg.wait_for_timeout(120)
    check(f"{t} 8 edição reabre Outros + nome", (pg.input_value("#fm [name=plat]"), pg.input_value("#fm [name=platOutro]")), ("Outros", "Feira do bairro"))
    # cancelamento
    pg.select_option("#fm [name=plat]", "Redes sociais"); pg.fill("#fm [name=preco]", "1"); pg.click("#mo .mf >> text=Cancelar"); pg.wait_for_timeout(100)
    a.recarregar(); v = a.S["p"][a.pid("Quadro Y")]["venda"]
    check(f"{t} 8 cancelar edição não muda nada", (v["plat"], v["platOutro"], v["preco"]), ("Outros", "Feira do bairro", 90))
    # registro antigo
    a.abrir("Relógio antigo"); dl = pg.inner_text("#mo .dl")
    check(f"{t} 8 antigo: canais originais", ("REDE01" in dl, "LOJA01" in dl), (True, True))
    pg.click("#mo .mf >> text=Editar venda"); pg.wait_for_timeout(120)
    check(f"{t} 8 antigo: venda reabre LOJA01 (registro antigo)", (pg.input_value("#fm [name=plat]"), "registro antigo" in pg.inner_text("#fm [name=plat]")), ("LOJA01", True))
    pg.fill("#fm [name=taxas]", "10"); a.save(); a.recarregar()
    v = a.S["p"]["ant"]
    check(f"{t} 8 antigo: editar venda preserva códigos", (v["plat"], v["venda"]["plat"], v["venda"]["taxas"]), ("REDE01", "LOJA01", 10))
    a.nav("estoque"); sit(pg, "todos"); filtro_plat(pg, a.mobile, "Loja online"); pg.wait_for_timeout(100)
    check(f"{t} 8 filtro Loja online separado de Loja física", pg.locator(".plist .prow" if a.mobile else ".tblw tbody tr").count(), 1)

# ---------------- ETAPA 9 ----------------
def etapa9(a):
    t, pg = a.tag, a.pg
    a.carregar(base())
    check(f"{t} 9 caixa inicial 3.000", a.caixa(), 3000)
    nova_compra(a, "Mesa Envio", "1000", plat="Loja online", sit="entrega")
    pid = a.pid("Mesa Envio")
    comp = lambda: a.J("window.__sb.capComp()")
    check(f"{t} 9 caixa 2.000 e R$ 1.000 indisponível", (a.caixa(), comp()), (2000, 1000))
    a.nav("estoque")
    check(f"{t} 9 estoque mostra motivo e subtotal", ("Aguardando entrega" in pg.inner_text("#lista"), pg.inner_text("#capComp")), (True, R(1000)))
    check(f"{t} 9 item aparece no estoque com Liberar (sem Vender)", (pg.locator(f"#lista [data-a=liberar][data-id='{pid}']").count() > 0, pg.locator(f"#lista [data-a=venda][data-id='{pid}']").count()), (True, 0))
    a.shot("9_estoque")
    a.nav("geral"); check(f"{t} 9 visão geral mostra indisponível", f"{R(1000)} indisponível" in pg.inner_text(".kpis"), True)
    # tentar vender antes de liberar
    a.nav("vendas"); a.fab_ou("main [data-a=vender]")
    check(f"{t} 9 não aparece para venda", "Mesa Envio" in pg.inner_text("#mo"), False)
    a.fechar(); a.nav("estoque")
    pg.evaluate("id=>{const b=document.createElement('button');b.dataset.a='venda';b.dataset.id=id;b.id='tv';b.textContent='Vender (teste)';b.style.cssText='position:fixed;top:120px;left:300px;z-index:99;padding:10px';document.body.appendChild(b)}", pid)
    pg.click("#tv"); pg.wait_for_timeout(150)
    check(f"{t} 9 venda bloqueada", (a.toast(), pg.locator("#mo form[data-s=venda]").count()), ("Aguardando entrega: libere o produto para venda primeiro", 0))
    check(f"{t} 9 ficha sem Registrar venda", (pg.locator("#mo .mf >> text=Registrar venda").count(), pg.locator("#mo .mf >> text=Liberar para venda").count()), (0, 1))
    pg.click("#mo .mf >> text=Liberar para venda"); pg.wait_for_timeout(200)
    check(f"{t} 9 liberado: pode vender", (pg.locator("#mo .mf >> text=Registrar venda").count(), a.S["p"][pid].get("sit")), (1, None))
    check(f"{t} 9 indisponível zera e caixa continua 2.000", (comp(), a.caixa(), a.J("window.__sb.movs().length")), (0, 2000, 2))
    a.recarregar(); a.nav("estoque")
    check(f"{t} 9 bloco de indisponível some", pg.locator("#capComp").count(), 0)
    # conserto: item disponível vai e volta
    nova_compra(a, "Abajur Reparo", "500")
    a.abrir("Abajur Reparo"); pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    pg.select_option("#fm [name=sit]", "assist"); a.save()
    check(f"{t} 9 conserto: subtotal 500, caixa sem nova saída", (comp(), a.caixa()), (500, 1500))
    a.nav("estoque"); sit(pg, "indisp"); pg.wait_for_timeout(100)
    check(f"{t} 9 filtro Indisponíveis", ("Abajur Reparo" in pg.inner_text("#lista"), "Mesa Envio" in pg.inner_text("#lista"), "Em conserto" in pg.inner_text("#lista")), (True, False, True))
    pg.click(f"#lista [data-a=liberar][data-id='{a.pid('Abajur Reparo')}']:visible"); pg.wait_for_timeout(200)
    check(f"{t} 9 liberado da conserto", (comp(), a.caixa(), a.S["p"][a.pid("Abajur Reparo")].get("sit")), (0, 1500, None))
    vender(a, "Mesa Envio", "1300")
    check(f"{t} 9 venda após liberar", (a.S["p"][pid]["venda"]["preco"], a.caixa()), (1300, 2800))

# ---------------- ETAPA 10 ----------------
def venda_fiada(i, nome, preco, vencs, cli="c1", data="2026-12-10", entrada=0, custo=None, taxas=0, frete=0, pagos=None):
    n = len(vencs); vals = [round(preco - entrada, 2) / n] * n
    cents = round((preco - entrada) * 100); base_c = cents // n; vals = [base_c / 100] * (n - 1) + [(cents - base_c * (n - 1)) / 100]
    parc = [{"id": f"{i}_{k}", "valor": vals[k], "venc": vencs[k], "pago": (pagos or {}).get(k)} for k in range(n)]
    return prod(i, nome, custo if custo is not None else round(preco * 0.6, 2), data="2026-11-01",
                venda={"data": data, "preco": preco, "plat": "Loja física", "platOutro": "", "taxas": taxas, "frete": frete, "cli": cli, "forma": "fiado", "entrada": entrada, "parc": parc})
CLI = {"c1": {"id": "c1", "nome": "Maria Teste", "tel": "", "criado": 1}, "c2": {"id": "c2", "nome": "João Teste", "tel": "", "criado": 1}}

def receber_ui(a, pid, k, data, fix=False):
    pg = a.pg; a.abrir(a.S["p"][pid]["nome"])
    pg.click(f"#mo [data-a={'corrigir' if fix else 'receber'}][data-pc='{pid}_{k}']"); pg.wait_for_timeout(120)
    pg.fill("#fm [name=data]", data); a.save()

def etapa10(a):
    t, pg = a.tag, a.pg
    a.carregar(base(c=CLI, p={"f1": venda_fiada("f1", "Luminária Fiado", 900, ["2027-01-10", "2027-02-10", "2027-03-10"]),
                              "f2": venda_fiada("f2", "Quadro Fiado", 300, ["2027-01-31", "2027-02-28", "2027-03-31"], cli="c2"),
                              "f3": venda_fiada("f3", "Som Fiado", 600, ["2027-01-05", "2027-02-05", "2027-03-05"])}))
    cr = lambda pid: a.J(f"window.__sb.cron(window.__sb.S().p['{pid}'].venda)")
    cx0 = a.caixa()
    receber_ui(a, "f1", 0, "18/01/2027")
    check(f"{t} 10 quitou 18/01 → 18/02 e 18/03", cr("f1"), ["2027-01-10", "2027-02-18", "2027-03-18"])
    a.recarregar(); a.abrir("Luminária Fiado")
    check(f"{t} 10 ficha mostra nova data e a original", ("18/02/2027" in pg.inner_text("#mo [data-pcl='f1_1']"), "original 10/02/2027" in pg.inner_text("#mo [data-pcl='f1_1']")), (True, True))
    a.shot("10_ficha", full=False)
    receber_ui(a, "f1", 1, "22/02/2027")
    check(f"{t} 10 quitou 22/02 → terceira 22/03", cr("f1"), ["2027-01-10", "2027-02-10", "2027-03-22"])
    p = a.S["p"]["f1"]["venda"]["parc"]
    check(f"{t} 10 histórico das pagas preservado", [(x["venc"], x["valor"], x["pago"]["data"]) for x in p[:2]], [("2027-01-10", 300, "2027-01-18"), ("2027-02-10", 300, "2027-02-22")])
    check(f"{t} 10 caixa +600 (sem duplicar)", a.caixa(), cx0 + 600)
    # 31/01 → 28/02 → 31/03
    receber_ui(a, "f2", 0, "31/01/2027")
    check(f"{t} 10 quitou 31/01 → 28/02 e 31/03", cr("f2"), ["2027-01-31", "2027-02-28", "2027-03-31"])
    a.fechar(); a.J("window.__sb.S()")
    # baixa com data errada e correção
    receber_ui(a, "f3", 0, "05/12/2026")
    check(f"{t} 10 baixa errada: previsão 05/01 e 05/02", cr("f3")[1:], ["2027-01-05", "2027-02-05"])
    cx1 = a.caixa()
    receber_ui(a, "f3", 0, "15/01/2027", fix=True)
    check(f"{t} 10 corrigida: previsão 15/02 e 15/03", cr("f3")[1:], ["2027-02-15", "2027-03-15"])
    mv = [m for m in a.J("window.__sb.movs()") if m["desc"].startswith("Parcela 1/3 · Som Fiado")]
    check(f"{t} 10 correção move a data no caixa sem novo recebimento", ([(m["data"], m["valor"]) for m in mv], a.caixa()), ([("2027-01-15", 200)], cx1))
    check(f"{t} 10 previsão mensal usa as novas datas", a.J("window.__sb.previsao().map(x=>[x.k,x.n])"), [["2027-02", 2], ["2027-03", 3]])
    # desfazer baixa volta ao vencimento original
    a.abrir("Som Fiado"); pg.click("#mo [data-a=estornar][data-pc='f3_0']"); pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{t} 10 desfazer baixa recalcula", cr("f3"), ["2027-01-05", "2027-02-05", "2027-03-05"])
    a.nav("clientes")
    check(f"{t} 10 Clientes usa as mesmas datas", "22/03/2027" in pg.inner_text("#view") or "22/03/2027" in a.J("JSON.stringify(window.__sb.abertas().map(x=>x.venc))").replace("2027-03-22", "22/03/2027"), True)

# ---------------- ETAPA 11 ----------------
def etapa11(a):
    t, pg = a.tag, a.pg
    pago_fev = {0: {"data": "2027-02-03", "valor": 200}}
    dados = base(c=CLI, p={
        "atr": venda_fiada("atr", "Atrasada Jan", 200, ["2027-01-20"], data="2026-12-20"),
        "abf": venda_fiada("abf", "Aberta Fev", 200, ["2027-02-15"], data="2026-12-20", cli="c2"),
        "pgf": venda_fiada("pgf", "Paga Fev", 200, ["2027-02-10"], data="2026-12-20", pagos=pago_fev),
        "mar": venda_fiada("mar", "Prevista Mar", 200, ["2027-03-12"], data="2026-12-20", cli="c2")})
    a.carregar(dados, data="2027-02-14")
    a.nav("clientes")
    lista = lambda: sorted(pg.locator("#abertas [data-pcl]").evaluate_all("e=>e.map(x=>x.dataset.pcl)"))
    check(f"{t} 11 fev/2027: só a aberta de fevereiro", lista(), ["abf_0"])
    check(f"{t} 11 título do mês", "Fevereiro de 2027" in pg.evaluate("document.querySelector('#view').textContent"), True)
    check(f"{t} 11 atrasada de janeiro em Atrasadas", (pg.locator("#atrasadas [data-pcl]").evaluate_all("e=>e.map(x=>x.dataset.pcl)"), "Atrasadas" in pg.evaluate("document.querySelector('#view').textContent")), (["atr_0"], True))
    check(f"{t} 11 março fora da lista, mas na previsão", ("2027-03" in [x[0] for x in a.J("window.__sb.previsao().map(x=>[x.k])")]), True)
    a.shot("11_fev")
    pg.locator("#abertas [data-a=receber][data-pc='abf_0']").evaluate("e=>e.click()"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "14/02/2027"); a.save()
    check(f"{t} 11 quitada sai da lista do mês", lista(), [])
    a.relogio("2027-03-02"); a.recarregar(); a.nav("clientes")
    check(f"{t} 11 mar/2027: parcela de março aparece sozinha", lista(), ["mar_0"])
    check(f"{t} 11 mar/2027: janeiro continua em Atrasadas", pg.locator("#atrasadas [data-pcl]").evaluate_all("e=>e.map(x=>x.dataset.pcl)"), ["atr_0"])
    pg.locator("[data-a=fichaCli][data-id='c1']:visible").first.click(); pg.wait_for_timeout(150)
    check(f"{t} 11 calendário completo na ficha", pg.locator("#mo [data-pcl]").count(), 2)
    # vencimento recalculado entra no mês certo
    a.carregar(base(c=CLI, p={"rc": venda_fiada("rc", "Recalc", 600, ["2027-01-05", "2027-02-05", "2027-03-05"], data="2026-12-01", pagos={0: {"data": "2027-01-28", "valor": 200}})}), data="2027-02-10")
    a.nav("clientes")
    check(f"{t} 11 usa vencimento recalculado (28/02)", (lista(), "28/02/2027" in pg.evaluate("document.querySelector('#abertas').textContent")), (["rc_1"], True))

# ---------------- ETAPA 12 ----------------
def etapa12(a):
    t, pg = a.tag, a.pg
    rz = lambda k: a.J(f"window.__sb.realizado('{k}').lucro")
    principal = venda_fiada("lp", "Mesa Fiado", 1500, ["2027-02-10", "2027-03-10"], data="2027-01-10", entrada=300, custo=900, taxas=150)
    a.carregar(base(c=CLI, p={"lp": principal}), data="2027-01-20")
    check(f"{t} 12 lucro líquido total 450", a.J("window.__sb.res(window.__sb.S().p.lp).lucro"), 450)
    check(f"{t} 12 jan: só a entrada realiza R$ 90", rz("2027-01"), 90)
    a.relogio("2027-03-20"); a.recarregar()
    receber_ui(a, "lp", 0, "12/02/2027"); receber_ui(a, "lp", 1, "15/03/2027")
    check(f"{t} 12 R$ 90 / 180 / 180 por mês", [rz(k) for k in ("2027-01", "2027-02", "2027-03")], [90, 180, 180])
    check(f"{t} 12 soma fecha 450", rz("all"), 450)
    a.nav("geral")
    for k, v in [("2027-01", 90), ("2027-02", 180), ("2027-03", 180)]:
        pg.select_option("[data-c=per]", k); pg.wait_for_timeout(120)
        check(f"{t} 12 painel {k}: lucro realizado", pg.inner_text("#lucroReal"), R(v))
    check(f"{t} 12 painel diferencia recebido", "recebido em março: " + R(600) in pg.inner_text(".kpis"), True)
    a.shot("12_painel", full=False)
    a.abrir("Mesa Fiado")
    check(f"{t} 12 ficha: negociado, recebido, lucro realizado e saldo", pg.inner_text("#fLucro").split("\n"), ["Total negociado", R(1500), "Valor recebido", R(1500), "Lucro realizado", R(450), "Saldo a receber", R(0)])
    cx = a.caixa()
    # estorno da parcela de março
    pg.click("#mo [data-a=estornar][data-pc='lp_1']"); pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{t} 12 estorno tira o lucro de março", (rz("2027-03"), rz("all"), a.caixa()), (0, 270, cx - 600))
    # sem entrada / prejuízo / dois no mesmo mês / arredondamento / sem data / só vencimento
    dados = base(c=CLI, p={
        "se": venda_fiada("se", "Sem Entrada", 1000, ["2027-02-10", "2027-03-10"], data="2027-01-10", custo=600),
        "pj": venda_fiada("pj", "Prejuizo", 500, ["2027-02-10", "2027-03-10"], data="2027-01-10", custo=600,
                          pagos={0: {"data": "2027-02-11", "valor": 250}}),
        "dm": venda_fiada("dm", "Dois no Mes", 800, ["2027-02-05", "2027-02-25"], data="2027-01-10", custo=400,
                          pagos={0: {"data": "2027-02-03", "valor": 400}, 1: {"data": "2027-02-20", "valor": 400}}),
        "ar": venda_fiada("ar", "Arredonda", 30, ["2027-01-10", "2027-02-10", "2027-03-10"], data="2027-01-01", custo=20,
                          pagos={0: {"data": "2027-01-10", "valor": 10}, 1: {"data": "2027-02-10", "valor": 10}, 2: {"data": "2027-03-10", "valor": 10}}),
        "sd": venda_fiada("sd", "Sem Data", 400, ["2026-12-10"], data="2026-11-10", custo=300, pagos={0: {"valor": 400}}),
        "vc": venda_fiada("vc", "So Vencimento", 600, ["2027-04-10", "2027-05-10"], data="2027-03-10", custo=300)})
    a.carregar(dados, data="2027-03-20")
    ev = lambda pid: a.J(f"window.__sb.realiz('{pid}')")
    check(f"{t} 12 sem entrada: lucro zero no dia da venda (jan só tem a 1ª parcela da outra venda, 3,33)", (ev("se"), rz("2027-01")), ([], 3.33))
    check(f"{t} 12 prejuízo rateado (−100 × 250/500)", [e["lucro"] for e in ev("pj")], [-50])
    check(f"{t} 12 dois pagamentos no mesmo mês somam", (sum(e["lucro"] for e in ev("dm")), [e["data"][:7] for e in ev("dm")]), (400, ["2027-02", "2027-02"]))
    check(f"{t} 12 arredondamento fecha 10,00", ([e["lucro"] for e in ev("ar")], round(sum(e["lucro"] for e in ev("ar")), 2)), ([3.33, 3.33, 3.34], 10))
    check(f"{t} 12 recebimento sem data sinalizado", (ev("sd")[0]["data"], a.J("window.__sb.realizado('all').semData")), (None, 1))
    a.nav("vendas"); check(f"{t} 12 Vendas sinaliza sem data", "1 recebimento sem data" in pg.inner_text(".kpis"), True)
    cx, l0 = a.caixa(), rz("all")
    a.abrir("So Vencimento"); pg.click("#mo .mf >> text=Editar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=pd1]", "20/05/2027"); a.save()
    check(f"{t} 12 mudar só vencimento: sem recebimento nem lucro", (a.caixa(), rz("all"), ev("vc")), (cx, l0, []))
    check(f"{t} 12 mudar só vencimento: previsão muda", a.S["p"]["vc"]["venda"]["parc"][1]["venc"], "2027-05-20")

# ---------------- ETAPA 13 ----------------
import struct, zlib, tempfile
def png(cor, nome):
    w = h = 24; raw = b"".join(b"\x00" + bytes(cor) * w for _ in range(h))
    def ch(t, d): c = t + d; return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xffffffff)
    data = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    p = pathlib.Path(tempfile.gettempdir()) / f"stokbrik-{nome}.png"; p.write_bytes(data); return str(p)
FOTO_A, FOTO_B, FOTO_C = png((200, 30, 30), "a"), png((30, 160, 60), "b"), png((40, 70, 220), "c")

def etapa13(a):
    """v2.26: Anúncios sem a seção Modelos (removida por ser redundante). Criar, ver, editar, copiar, cancelar, excluir, persistir."""
    t, pg = a.tag, a.pg
    a.carregar(base(p={"lum": prod("lum", "Luminária de mesa 40 cm", 900)}))
    a.nav("anuncios")
    check(f"{t} 13 sem Modelos na interface", (pg.locator("[data-a=anTab], [data-a=mdNovo], #modelos").count(), "Modelo" in pg.inner_text("#view")), (0, False))
    a.fab_ou("main [data-a=anNovo]")
    check(f"{t} 13 formulário sem campo de modelo", (pg.locator("#fm [name=nome]").count(), pg.inner_text("#mo .mh h2")), (0, "Novo anúncio"))
    pg.fill("#fm [name=titulo]", "Luminária de mesa 40 cm com 1 lâmpada")
    pg.fill("#fm [name=desc]", "Funcionando, marcas de uso, sem caixa."); pg.fill("#fm [name=preco]", "1.200")
    pg.select_option("#fm [name=pid]", "lum")
    pg.set_input_files("#fAdd", [FOTO_A, FOTO_B]); pg.wait_for_timeout(400)
    check(f"{t} 13 duas fotos no editor", pg.locator("#fotos .fit").count(), 2)
    a.save()
    a1 = next(iter(a.S["an"])); x0 = a.S["an"][a1]
    check(f"{t} 13 anúncio salvo", (x0["titulo"], x0["preco"], len(x0["fotos"]), x0["pid"], x0["fotos"][0] != x0["fotos"][1]), ("Luminária de mesa 40 cm com 1 lâmpada", 1200, 2, "lum", True))
    a.recarregar(); a.nav("anuncios")
    check(f"{t} 13 anúncio listado após recarregar", ("Luminária de mesa 40 cm com 1 lâmpada" in pg.inner_text("#anuncios"), "2 fotos" in pg.inner_text("#anuncios")), (True, True))
    pg.click(f"#anuncios [data-a=anEd][data-id='{a1}'] >> nth=0"); pg.wait_for_timeout(150)
    check(f"{t} 13 abrir anúncio mostra campos e fotos", (pg.input_value("#fm [name=titulo]"), pg.input_value("#fm [name=preco]"), pg.locator("#fotos .fit").count(), pg.input_value("#fm [name=pid]")), ("Luminária de mesa 40 cm com 1 lâmpada", "1.200,00", 2, "lum"))
    pg.set_input_files("#fotos [data-troca='0']", FOTO_C); pg.wait_for_timeout(400)
    pg.fill("#fm [name=preco]", "1.150"); a.save(); a.recarregar()
    x1 = a.S["an"][a1]
    check(f"{t} 13 anúncio editado: foto trocada e R$ 1.150", (x1["fotos"][0] != x0["fotos"][0], x1["fotos"][1] == x0["fotos"][1], x1["preco"]), (True, True, 1150))
    check(f"{t} 13 texto para copiar", a.J(f"window.__sb.textoAn('{a1}')"), "Luminária de mesa 40 cm com 1 lâmpada\n\nFuncionando, marcas de uso, sem caixa.\n\nValor: R$\xa01.150,00")
    # cancelar edição não muda
    a.nav("anuncios"); pg.click(f"#anuncios [data-a=anEd][data-id='{a1}'] >> nth=0"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", "1"); pg.click("#fotos [data-a=fotoDel] >> nth=0"); pg.click("#mo .mf >> text=Cancelar"); pg.wait_for_timeout(100)
    check(f"{t} 13 cancelar não altera", (a.S["an"][a1]["preco"], len(a.S["an"][a1]["fotos"])), (1150, 2))
    a.shot("13_anuncios", full=False)
    # validações
    a.fab_ou("main [data-a=anNovo]"); a.save(); check(f"{t} 13 título obrigatório", a.err(), "Informe o título.")
    pg.fill("#fm [name=titulo]", "x"); pg.fill("#fm [name=preco]", "-5"); a.save(); check(f"{t} 13 valor negativo recusado", a.err(), "O valor não pode ser negativo.")
    a.fechar()
    # excluir com confirmação
    an_del(pg, a.mobile, a1); pg.wait_for_timeout(120)
    check(f"{t} 13 exclusão pede confirmação", pg.is_visible("#okc"), True)
    pg.click("#okc"); pg.wait_for_timeout(200); a.recarregar(); a.nav("anuncios")
    check(f"{t} 13 anúncio excluído e estado vazio", (a.S["an"], pg.locator("#anuncios .empty").count()), ({}, 1))
    if a.mobile: check(f"{t} 13 barra do celular = 5 abas fixas, todas visíveis", (pg.locator("#tabbar button").count(), all(b.is_visible() for b in pg.locator("#tabbar button").all())), (5, True))
    check(f"{t} 13 sem rolagem lateral", a.J("document.documentElement.scrollWidth<=innerWidth"), True)

# ---------------- VERIFICAÇÃO FINAL (integrada, um único produto) ----------------
def final(a):
    t, pg = a.tag, a.pg
    antiga = prod("old", "Baú antigo", 100, plat="LOJA01", pag=None,
                  venda={"data": "2026-11-05", "preco": 180, "plat": "REDE01", "platOutro": "", "taxas": 0, "frete": 0})
    a.carregar(base(p={"old": antiga}, md={"m1": {"id": "m1", "nome": "Modelo Poltrona", "titulo": "Poltrona de linho cinza", "desc": "Com 1 lâmpada.", "preco": 2000, "fotos": [], "criado": 1}}), data="2027-01-10")
    cx0 = a.caixa()  # 3000 - 100 + 180
    # compra Loja online, cartão, aguardando entrega
    nova_compra(a, "Poltrona de linho", "1500", plat="Loja online", pag="Cartão de crédito", cartao="Cartão da loja", sit="entrega")
    pid = a.pid("Poltrona de linho")
    check(f"{t} F compra: caixa −1.500 e indisponível 1.500", (a.caixa(), a.J("window.__sb.capComp()")), (cx0 - 1500, 1500))
    a.abrir("Poltrona de linho"); pg.click("#mo .mf >> text=Liberar para venda"); pg.wait_for_timeout(200)
    check(f"{t} F liberado: indisponível 0, caixa igual", (a.J("window.__sb.capComp()"), a.caixa()), (0, cx0 - 1500))
    # v2.26: o modelo salvo virou anúncio (migração); ligar ao produto e ajustar o valor
    a.nav("anuncios"); pg.click("#anuncios [data-a=anEd][data-id='md_m1'] >> nth=0"); pg.wait_for_timeout(150)
    pg.select_option("#fm [name=pid]", pid); pg.fill("#fm [name=preco]", "2.100"); a.save()
    an = a.S["an"]["md_m1"]
    check(f"{t} F anúncio vindo do modelo ligado ao produto", (an["exModelo"], an["titulo"], an["pid"], an["preco"], a.S["md"]["m1"]["preco"], a.S["md"]["m1"]["migrado"]), ("Modelo Poltrona", "Poltrona de linho cinza", pid, 2100, 2000, "md_m1"))
    # venda fiada pela Loja física presencial: entrada 500 em jan + 3x 500, taxas 100
    a.abrir("Poltrona de linho"); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", "2000"); pg.select_option("#fm [name=plat]", "Loja física"); pg.fill("#fm [name=taxas]", "100")
    pg.select_option("#fm [name=cli]", "__novo"); pg.fill("#fm [name=cliNome]", "Carlos Teste")
    pg.click("#fm .seg label:has(input[value=fiado]) span"); pg.fill("#fm [name=entrada]", "500")
    pg.fill("#fm [name=np]", "3"); pg.fill("#fm [name=venc1]", "10/02/2027"); pg.wait_for_timeout(100); a.save()
    p = a.S["p"][pid]
    check(f"{t} F canais e pagamento independentes", (p["plat"], p["pag"], p["cartao"], p["venda"]["plat"]), ("Loja online", "Cartão de crédito", "Cartão da loja", "Loja física"))
    check(f"{t} F estoque: vendido uma vez", (a.J("Object.values(window.__sb.S().p).filter(p=>!p.venda).length"), bool(p["venda"])), (0, True))
    check(f"{t} F caixa jan: entrada 500 − taxas 100", a.caixa(), cx0 - 1500 + 400)
    check(f"{t} F lucro total 400; jan realiza 100 (400 × 500/2000)", (a.J(f"window.__sb.res(window.__sb.S().p['{pid}']).lucro"), a.J("window.__sb.realizado('2027-01').lucro")), (400, 100))
    # parcela 1 recebida em fevereiro (atrasada 5 dias)
    a.relogio("2027-02-20"); a.recarregar()
    a.nav("clientes")
    check(f"{t} F fev: parcela 1 na lista do mês", len(pg.locator("#abertas [data-pcl]").all()), 1)
    pg.locator("#abertas [data-a=receber]").first.evaluate("e=>e.click()"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "15/02/2027"); a.save()
    cr = a.J(f"window.__sb.cron(window.__sb.S().p['{pid}'].venda)")
    check(f"{t} F vencimentos recalculados a partir de 15/02", cr, ["2027-02-10", "2027-03-15", "2027-04-15"])
    check(f"{t} F fev: lista do mês vazia após quitar", pg.locator("#abertas [data-pcl]").count(), 0)
    check(f"{t} F caixa fev +500", a.caixa(), cx0 - 1500 + 400 + 500)
    check(f"{t} F lucro realizado fev 100", a.J("window.__sb.realizado('2027-02').lucro"), 100)
    a.relogio("2027-03-05"); a.recarregar(); a.nav("clientes")
    check(f"{t} F mar: parcela de 15/03 aparece", (pg.locator("#abertas [data-pcl]").count(), "15/03/2027" in pg.inner_text("#abertas")), (1, True))
    # venda antiga e venda à vista
    a.abrir("Baú antigo"); dl = pg.inner_text("#mo .dl")
    check(f"{t} F venda antiga intacta", ("LOJA01" in dl, "REDE01" in dl, a.J("window.__sb.res(window.__sb.S().p.old).lucro")), (True, True, 80))
    nova_compra(a, "Quadro à vista", "100", pag="Pix"); cxv = a.caixa()
    vender(a, "Quadro à vista", "180", plat="Indicação")
    check(f"{t} F venda à vista: caixa +180 e lucro 80 no mês", (a.caixa(), a.J("window.__sb.realizado('2027-03').lucro")), (cxv + 180, 80))
    a.nav("geral"); a.shot("F_geral", full=False)

# ---------------- ETAPA 14 ----------------
def etapa14(a):
    t, pg = a.tag, a.pg
    def ver(k):
        a.nav("geral"); pg.select_option("[data-c=per]", k); pg.wait_for_timeout(150)
        g = lambda s: pg.inner_text(s).strip()
        return {"caixa": g("#kCaixa"), "est": g("#kEst"), "luc": g("#lucroReal"), "evC": g("#evCaixa"), "evE": g("#evEst"), "evL": g("#evLuc"), "kpis": pg.inner_text(".kpis >> nth=0")}
    nmov = lambda: a.J("window.__sb.movs().length")
    # outubro: R$ 3.000 de caixa (entrada em 01/10), estoque zerado
    a.carregar(base(), data="2026-11-15")
    v = ver("2026-10")
    check(f"{t} 14 out: 3.000 / 0 / 0 e sem base", (v["caixa"], v["est"], v["luc"], v["evC"]), (R(3000), R(0), R(0), "Sem base de comparação"))
    # novembro: compra paga de R$ 1.000
    nova_compra(a, "Mesa Teste", "1000")
    a.relogio("2026-12-05"); a.recarregar()
    v = ver("2026-11")
    check(f"{t} 14 nov fechamento: 2.000 / 1.000 / 0", (v["caixa"], v["est"], v["luc"]), (R(2000), R(1000), R(0)))
    check(f"{t} 14 nov vs out: −1.000 (−33,3%) / +1.000 (—)", (v["evC"].startswith("− R$\xa01.000,00 (−33,3%)"), v["evE"].startswith("▲ + R$\xa01.000,00 (—)")), (True, True))
    check(f"{t} 14 nov: fechamento em 30/11", "Fechamento em 30/11/2026" in v["kpis"], True)
    n0 = nmov()
    v = ver("2026-12")
    check(f"{t} 14 dez antes da venda: 2.000 / 1.000, em andamento", (v["caixa"], v["est"], "Em andamento" in v["kpis"]), (R(2000), R(1000), True))
    check(f"{t} 14 virada do mês: zero lançamentos", nmov(), n0)
    # dezembro: venda fiada 1.500, entrada 300, 1.200 em janeiro
    a.relogio("2026-12-15"); a.recarregar()
    a.abrir("Mesa Teste"); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", "1500"); pg.select_option("#fm [name=plat]", "Loja física")
    pg.select_option("#fm [name=cli]", "__novo"); pg.fill("#fm [name=cliNome]", "Cliente Teste")
    pg.click("#fm .seg label:has(input[value=fiado]) span"); pg.fill("#fm [name=entrada]", "300")
    pg.fill("#fm [name=np]", "1"); pg.fill("#fm [name=venc1]", "15/01/2027"); pg.wait_for_timeout(100); a.save()
    pid = a.pid("Mesa Teste")
    v = ver("2026-12")
    check(f"{t} 14 dez em andamento atualiza após a venda", (v["caixa"], v["est"], v["luc"]), (R(2300), R(0), R(100)))
    a.relogio("2027-01-05"); a.recarregar()
    v = ver("2026-12")
    check(f"{t} 14 dez fechamento: 2.300 / 0 / 100", (v["caixa"], v["est"], v["luc"]), (R(2300), R(0), R(100)))
    check(f"{t} 14 dez vs nov: caixa + 300 (+15%)", v["evC"].startswith("+ R$\xa0300,00 (+15%)"), True)
    check(f"{t} 14 dez vs nov: estoque ▼ − 1.000 (−100%), neutro", (v["evE"].startswith("▼ − R$\xa01.000,00 (−100%)"), pg.get_attribute("#evEst", "class")), (True, "ev "))
    check(f"{t} 14 dez vs nov: lucro + 100 (—) com base zero", v["evL"].startswith("+ R$\xa0100,00 (—)"), True)
    # janeiro: recebe os 1.200
    a.relogio("2027-01-20"); a.recarregar()
    receber_ui(a, pid, 0, "10/01/2027") if False else None
    a.abrir("Mesa Teste"); pg.click("#mo [data-a=receber]"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "10/01/2027"); a.save()
    a.relogio("2027-02-10"); a.recarregar()
    v = ver("2027-01")
    check(f"{t} 14 jan fechamento: 3.500 / 0 / 400", (v["caixa"], v["est"], v["luc"]), (R(3500), R(0), R(400)))
    check(f"{t} 14 jan vs dez: lucro + 300 (+300%)", v["evL"].startswith("+ R$\xa0300,00 (+300%)"), True)
    v = ver("2027-02")
    check(f"{t} 14 fev sem movimentações: 3.500 / 0 / 0", (v["caixa"], v["est"], v["luc"], "sem movimentações no mês" in v["kpis"], "Em andamento" in v["kpis"]), (R(3500), R(0), R(0), True, True))
    check(f"{t} 14 fev em andamento: lucro comparado a 1–10 de janeiro", "vs. 1 a 10 de janeiro de 2027" in v["kpis"], True)
    v = ver("2026-11")
    check(f"{t} 14 volta a nov: 2.000 / 1.000 / 0", (v["caixa"], v["est"], v["luc"]), (R(2000), R(1000), R(0)))
    a.shot("14_nov", full=False)
    # estorno e correção atualizam os cartões; persistem após recarregar
    a.abrir("Mesa Teste"); pg.click("#mo [data-a=estornar]"); pg.click("#okc"); pg.wait_for_timeout(200)
    v = ver("2027-01")
    check(f"{t} 14 estorno: jan volta a 2.300 / lucro 0", (v["caixa"], v["luc"]), (R(2300), R(0)))
    a.abrir("Mesa Teste"); pg.click("#mo [data-a=receber]"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "10/01/2027"); a.save()
    a.abrir("Mesa Teste"); pg.click("#mo [data-a=corrigir]"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "03/02/2027"); a.save()
    a.recarregar()
    vj, vf = ver("2027-01"), ver("2027-02")
    check(f"{t} 14 correção para 03/02 move caixa e lucro (após recarregar)", ((vj["caixa"], vj["luc"]), (vf["caixa"], vf["luc"])), ((R(2300), R(0)), (R(3500), R(400))))
    check(f"{t} 14 nenhum lançamento extra no caixa", a.J("window.__sb.movs().filter(m=>m.t==='venda').length"), 2)
    # melhora de prejuízo: −200 → −100 = + 100 (+50%)
    a.carregar(base(p={
        "x1": prod("x1", "Perda A", 700, data="2027-03-01", venda={"data": "2027-03-10", "preco": 500, "plat": "Loja física", "platOutro": "", "taxas": 0, "frete": 0}),
        "x2": prod("x2", "Perda B", 600, data="2027-04-01", venda={"data": "2027-04-10", "preco": 500, "plat": "Loja física", "platOutro": "", "taxas": 0, "frete": 0}),
        "sd": prod("sd", "Sem data", 50, data=None)}), data="2027-05-02")
    v = ver("2027-04")
    check(f"{t} 14 prejuízo −200 → −100: + R$ 100 (+50%)", (v["luc"], v["evL"].startswith("+ R$\xa0100,00 (+50%)")), ("− R$\xa0100,00", True))
    check(f"{t} 14 registro sem data sinalizado", pg.locator("#semData").count(), 1)
    check(f"{t} 14 bens pessoais fora do estoque", a.J("window.__sb.painel('2027-04').est"), 0)

ETAPAS = {6: etapa6, 7: etapa7, 8: etapa8, 9: etapa9, 10: etapa10, 11: etapa11, 12: etapa12, 13: etapa13, 14: etapa14, 99: final}

def main():
    sel = [int(x) for x in sys.argv[1:]] or sorted(ETAPAS)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag, vp, mob in [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True)]:
            for n in sel:
                ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=2 if mob else 1)
                pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
                pg.on("dialog", lambda d: d.accept() if "Descartar" in d.message else d.dismiss())
                ETAPAS[n](App(pg, tag, mob))
                ctx.close()
        b.close()
    print("\nFALHAS:", errors or "nenhuma")
    raise SystemExit(1 if errors else 0)

if __name__ == "__main__": main()
