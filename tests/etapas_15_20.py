"""Etapas 15 a 20 (v2.16 em diante). Reaproveita o apoio de etapas_6_13.py.
   python tests/etapas_15_20.py            -> todas
   python tests/etapas_15_20.py 16 20      -> só essas"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import etapas_6_13 as E
from etapas_6_13 import check, R, prod, base, App, nova_compra, vender, venda_fiada, CLI, OUT, errors
from playwright.sync_api import sync_playwright
from _nav import clicar_compra

# ---------------- ETAPA 15 ----------------
def etapa15(a):
    t, pg = a.tag, a.pg
    v = venda_fiada("cs", "Mesa Fiado", 1500, ["2026-12-20", "2027-01-20"], data="2026-11-10", entrada=300, custo=1000)
    a.carregar(base(c=CLI, p={"cs": v}), data="2027-01-25")
    def receber(k, data):
        a.abrir("Mesa Fiado"); pg.click(f"#mo [data-a=receber][data-pc='cs_{k}']"); pg.wait_for_timeout(120)
        pg.fill("#fm [name=data]", data); a.save()
    receber(0, "12/12/2026"); receber(1, "12/01/2027")
    def vendas(k):
        a.nav("vendas"); pg.select_option("[data-c=vper]", k); pg.wait_for_timeout(150)
        return pg.inner_text("#vReceb"), pg.inner_text("#vLucroReal"), pg.inner_text("#vQtd")
    check(f"{t} 15 nov: recebido 300, lucro 100, 1 venda", vendas("2026-11"), (R(300), R(100), "1 venda"))
    check(f"{t} 15 dez: recebido 600, lucro 200, 0 vendas", vendas("2026-12"), (R(600), R(200), "0 vendas"))
    check(f"{t} 15 jan: recebido 600, lucro 200, 0 vendas", vendas("2027-01"), (R(600), R(200), "0 vendas"))
    check(f"{t} 15 todo o período: 1.500 / 500 / 1 venda", vendas("all"), (R(1500), R(500), "1 venda"))
    a.shot("15_vendas", full=False)
    a.nav("geral"); pg.select_option("[data-c=per]", "2026-12"); pg.wait_for_timeout(120)
    check(f"{t} 15 visão geral dez: valor recebido em vendas 600", pg.inner_text("#gReceb"), R(600))
    a.abrir("Mesa Fiado")
    check(f"{t} 15 ficha guarda negociado e saldo", pg.inner_text("#fLucro").split("\n")[:2] + pg.inner_text("#fLucro").split("\n")[-2:], ["Total negociado", R(1500), "Saldo a receber", R(0)])
    # parcela vencida em dez e paga em jan entra em jan; estorno e correção atualizam
    pg.click("#mo [data-a=corrigir][data-pc='cs_0']"); pg.wait_for_timeout(120); pg.fill("#fm [name=data]", "05/01/2027"); a.save()
    check(f"{t} 15 vencida em dez paga em jan entra em jan", (vendas("2026-12")[0], vendas("2027-01")[0]), (R(0), R(1200)))
    a.abrir("Mesa Fiado"); pg.click("#mo [data-a=estornar][data-pc='cs_1']"); pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{t} 15 estorno tira do mês", vendas("2027-01")[:2], (R(600), R(200)))
    cx = a.caixa()
    check(f"{t} 15 caixa sem duplicar (3.000 − 1.000 + 300 + 600)", cx, 2900)
    # sem entrada e à vista
    se = venda_fiada("se", "Sem Entrada", 1000, ["2027-02-10"], data="2027-01-15", custo=600)
    vi = prod("vi", "Quadro Vista", 100, venda={"data": "2027-01-18", "preco": 250, "plat": "Loja física", "platOutro": "", "taxas": 10, "frete": 0, "cli": "", "forma": "vista"})
    a.carregar(base(c=CLI, p={"se": se, "vi": vi}), data="2027-01-25")
    check(f"{t} 15 sem entrada: nada recebido; à vista: 250 inteiro", vendas("2027-01"), (R(250), R(140), "2 vendas"))

# ---------------- ETAPA 16 ----------------
def etapa16(a):
    t, pg = a.tag, a.pg
    v = venda_fiada("vf", "Produto com nome bem comprido para selecionar", 900, ["2027-01-10"], data="2026-11-10")
    a.carregar(base(c=CLI, p={"vf": v}))
    aberto = lambda: not pg.locator("#mo").is_hidden()
    sel = lambda: pg.evaluate("String(getSelection()||'')").strip()
    def arrastar(css, de, ate_x, alvo_y=None):
        bx = pg.locator(css).first.bounding_box(); y = bx["y"] + bx["height"] / 2
        x0 = bx["x"] + (bx["width"] - 4 if de == "dir" else 4)
        # v2.25: em texto que quebra linha, começa sobre a 1ª linha (o meio do bloco pode cair no vão entre linhas, conforme a fonte)
        ln = pg.evaluate("s=>{const e=document.querySelector(s);if(!e||e.matches('input,textarea'))return null;const g=document.createRange();g.selectNodeContents(e);const r=g.getClientRects();return r.length>1?[(r[0].top+r[0].bottom)/2,r[0].right]:null}", css)
        if ln: y = ln[0]; x0 = min(x0, ln[1] - 2) if de == "dir" else x0
        pg.mouse.move(x0, y); pg.mouse.down(); pg.mouse.move(ate_x, alvo_y or y, steps=12); pg.mouse.up(); pg.wait_for_timeout(200)
    def abrir_ficha():
        a.abrir("Produto com nome"); pg.wait_for_timeout(700)
    md = lambda: pg.locator("#mo .md").bounding_box()
    vw = pg.evaluate("innerWidth")
    abrir_ficha()
    arrastar("#mo .fhead h3", "dir", max(2, md()["x"] - 40) if md()["x"] > 10 else 2, md()["y"] - 20 if md()["y"] > 30 else None)
    check(f"{t} 16 direita→esquerda, soltando fora: continua aberto e selecionado", (aberto(), bool(sel())), (True, True))
    arrastar("#mo .fhead h3", "esq", md()["x"] + md()["width"] - 10)
    check(f"{t} 16 esquerda→direita, soltando dentro", (aberto(), bool(sel())), (True, True))
    arrastar("#mo .fhead h3", "esq", vw - 2, 10)
    check(f"{t} 16 esquerda→direita, soltando fora", (aberto(), bool(sel())), (True, True))
    # campo de edição
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(700)
    bx = pg.locator("#fm [name=nome]").bounding_box(); y = bx["y"] + bx["height"] / 2
    pg.mouse.move(bx["x"] + bx["width"] - 6, y); pg.mouse.down(); pg.mouse.move(2, 10, steps=12); pg.mouse.up(); pg.wait_for_timeout(200)
    selc = pg.evaluate("(()=>{const e=document.querySelector('#fm [name=nome]');return e.selectionEnd-e.selectionStart})()")
    check(f"{t} 16 seleção dentro do campo, soltando fora", (aberto(), selc > 0, pg.input_value("#fm [name=nome]")), (True, True, "Produto com nome bem comprido para selecionar"))
    # linha clicável na ficha do cliente
    a.fechar(); a.nav("clientes"); pg.locator("[data-a=fichaCli][data-id='c1']:visible").first.click(); pg.wait_for_timeout(700)
    titulo = lambda: pg.inner_text("#mo .mh h2")
    arrastar("#cHist .li b", "dir", (pg.locator("#cHist .li b").first.bounding_box()["x"]) + 3)
    check(f"{t} 16 selecionar texto numa linha clicável não troca de tela", (titulo(), bool(sel())), ("Ficha do cliente", True))
    pg.click("#cHist .li .tx >> nth=0"); pg.wait_for_timeout(200)
    check(f"{t} 16 clique normal na linha continua abrindo", titulo(), "Ficha do produto")
    # fechar: botão, Esc, clique intencional no fundo
    pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(100); check(f"{t} 16 botão Fechar fecha", aberto(), False)
    abrir_ficha(); pg.keyboard.press("Escape"); pg.wait_for_timeout(100); check(f"{t} 16 Esc fecha", aberto(), False)
    abrir_ficha(); m = md()
    if m["y"] > 20: pg.mouse.click(m["x"] + m["width"] / 2, m["y"] / 2)
    else: pg.mouse.click(5, 5)
    pg.wait_for_timeout(150); check(f"{t} 16 clique intencional no fundo fecha", aberto(), False)

# ---------------- ETAPA 17 ----------------
def etapa17(a):
    t, pg = a.tag, a.pg
    v = venda_fiada("cs", "Mesa Fiado", 1500, ["2026-12-20", "2027-01-20"], data="2026-11-10", entrada=300, custo=1000,
                    pagos={0: {"data": "2026-12-12", "valor": 600}, 1: {"data": "2027-01-12", "valor": 600}})
    a.carregar(base(c=CLI, p={"cs": v}), data="2027-01-25")
    a.nav("vendas")
    pg.evaluate("document.querySelectorAll('details.card').forEach(d=>d.open=true)"); cols = pg.locator("#chart6 .vcol")
    check(f"{t} 17 seis colunas", cols.count(), 6)
    check(f"{t} 17 meses em ordem, com ano (virada dez→jan)", ["".join(x.split()) for x in pg.locator("#chart6 .vx span").all_inner_texts()], ["ago/26", "set/26", "out/26", "nov/26", "dez/26", "jan/27"])
    vals = [float(c.get_attribute("data-v")) for c in cols.all()]
    ks = [c.get_attribute("data-k") for c in cols.all()]
    check(f"{t} 17 valores = valor recebido em vendas por mês (zeros incluídos)", vals, [0, 0, 0, 300, 600, 600])
    check(f"{t} 17 mesma fonte dos totais mensais", vals, [a.J(f"window.__sb.realizado('{k}').receb") for k in ks])
    hs = [pg.locator(f"#chart6 .vcol >> nth={i} >> i").bounding_box()["height"] for i in range(6)]
    check(f"{t} 17 colunas verticais proporcionais (600 = 2 × 300)", (hs[0], round(hs[4] / hs[3], 2), hs[4] == hs[5]), (0, 2.0, True))
    check(f"{t} 17 eixo vertical em reais", pg.locator("#chart6 .vy span").all_inner_texts(), ["R$ 0", "R$ 500", "R$ 1 mil"])
    if a.mobile:
        pg.locator("#chart6 .vcol >> nth=4").click(); pg.wait_for_timeout(120)
        check(f"{t} 17 toque mostra o valor exato", (pg.inner_text("#chartInfo"), pg.is_visible("#chart6 .vcol.on .tip")), (f"Dezembro de 2026: {R(600)} recebidos · lucro realizado {R(200)}", True))
        pg.set_viewport_size({"width": 320, "height": 640}); pg.wait_for_timeout(200)
        bx = [pg.locator(f"#chart6 .vx span >> nth={i}").bounding_box() for i in range(6)]
        check(f"{t} 17 320 px: rótulos inteiros e sem sobreposição", all(bx[i]["x"] + bx[i]["width"] <= bx[i + 1]["x"] + 1 for i in range(5)) and pg.evaluate("[...document.querySelectorAll('#chart6 .vx span')].every(s=>s.scrollWidth<=s.clientWidth+1)"), True)
        check(f"{t} 17 320 px: sem rolagem lateral", a.J("document.documentElement.scrollWidth<=innerWidth"), True)
        a.shot("17_grafico_320", full=False) if False else pg.locator("#chart6").screenshot(path=f"{OUT}/e17_grafico_320.png")
    else:
        pg.locator("#chart6 .vcol >> nth=5").hover(); pg.wait_for_timeout(150)
        check(f"{t} 17 hover mostra o valor exato", pg.inner_text("#chart6 .vcol >> nth=5 >> .tip").replace("\n", " "), f"Janeiro de 2027 {R(600)} recebidos Lucro realizado {R(200)}")
        pg.locator("#chart6").screenshot(path=f"{OUT}/e17_grafico_desk.png")

# ---------------- ETAPA 18 ----------------
def etapa18(a):
    t, pg = a.tag, a.pg
    a.carregar(base(c={"x": {"id": "x", "nome": "Bruno Teste", "tel": "(31) 90000-0000", "criado": 1}},
                    p={"ctl": prod("ctl", "Lâmpada de filamento", 80), "old": prod("old", "Compra antiga", 50)}))
    # compra da luminária cadastrando Ana no próprio formulário, sem perder os dados preenchidos
    a.nav("estoque"); clicar_compra(a.pg); a.pg.wait_for_timeout(120)
    pg.fill("#fm [name=nome]", "Luminária de mesa"); pg.fill("#fm [name=valor]", "900"); pg.select_option("#fm [name=plat]", "Loja física"); pg.select_option("#fm [name=pag]", "Pix")
    pg.select_option("#fm [name=vend]", "__novo")
    check(f"{t} 18 campos de pessoa nova aparecem", pg.is_visible("#fm [name=vendNome]"), True)
    pg.fill("#fm [name=vendNome]", "Ana Teste"); pg.fill("#fm [name=vendTel]", "(31) 99999-1111")
    check(f"{t} 18 dados do produto continuam preenchidos", (pg.input_value("#fm [name=nome]"), pg.input_value("#fm [name=valor]")), ("Luminária de mesa", "900"))
    a.save()
    anas = [k for k, c in a.S["c"].items() if c["nome"] == "Ana Teste"]
    lum = a.pid("Luminária de mesa")
    check(f"{t} 18 Ana cadastrada e vinculada à compra", (len(anas), a.S["p"][lum].get("vend") == anas[0], a.S["c"][anas[0]]["tel"]), (1, True, "(31) 99999-1111"))
    ana = anas[0]
    # homônimo com outro contato
    a.nav("clientes"); a.fab_ou("main [data-a=cliNovo]"); pg.fill("#fm [name=nome]", "Ana Teste"); pg.fill("#fm [name=tel]", "(21) 98888-2222"); a.save()
    # venda da lâmpada para a mesma Ana, pesquisando pelo contato
    a.abrir("Lâmpada de filamento"); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", "150"); pg.select_option("#fm [name=plat]", "Loja física")
    pg.fill("#fm [data-filtra=cli]", "1111"); pg.wait_for_timeout(80)
    vis = pg.eval_on_selector_all("#fm [name=cli] option", "o=>o.filter(x=>!x.hidden&&x.value&&x.value!=='__novo').map(x=>x.textContent)")
    check(f"{t} 18 pesquisa separa homônimos pelo contato", vis, ["Ana Teste · (31) 99999-1111"])
    pg.select_option("#fm [name=cli]", ana)
    pg.click("#fm .seg label:has(input[value=fiado]) span"); pg.fill("#fm [name=np]", "2"); pg.fill("#fm [name=venc1]", "10/01/2027"); pg.wait_for_timeout(80)
    a.save(); a.recarregar()
    S = a.S
    check(f"{t} 18 um único cadastro da Ana da luminária", sum(1 for c in S["c"].values() if c["tel"] == "(31) 99999-1111"), 1)
    check(f"{t} 18 venda vinculada à mesma Ana", S["p"]["ctl"]["venda"]["cli"], ana)
    a.nav("clientes")
    check(f"{t} 18 Ana em Compradores", f"data-id=\"{ana}\"" in pg.inner_html("#compradores"), True)
    pg.click("[data-a=cliTab][data-k=vend]"); pg.wait_for_timeout(120)
    vend = pg.evaluate("document.querySelector('#fornecedores').textContent")  # v2.35: no celular o detalhe fica na ficha; a lista desktop continua no DOM
    check(f"{t} 18 Ana em Fornecedores com a luminária, data e valor", ("Ana Teste" in vend, "Luminária de mesa" in vend, R(900) in vend, "Lâmpada" in vend, "Bruno" in vend), (True, True, True, False, False))
    a.shot("18_fornecedores", full=False)
    pg.locator(f"[data-a=fichaCli][data-id='{ana}']:visible").first.click(); pg.wait_for_timeout(150)
    check(f"{t} 18 ficha: lâmpada em compras dela, luminária em comprados dela", ("Lâmpada de filamento" in pg.inner_text("#cHist"), "Luminária de mesa" in pg.inner_text("#cHist"), "Luminária de mesa" in pg.inner_text("#cVend")), (True, False, True))
    check(f"{t} 18 parcelas continuam na venda correta", (pg.locator("#cHist [data-pcl]").count() == 2, all(x["p"]["id"] == "ctl" and x["cli"] == ana for x in a.J("window.__sb.abertas()"))), (True, True))
    # corrigir o vínculo depois
    a.abrir("Luminária de mesa"); check(f"{t} 18 ficha do produto mostra o fornecedor", "Ana Teste · (31) 99999-1111" in pg.inner_text("#fVend"), True)
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    check(f"{t} 18 edição reabre o vínculo", pg.input_value("#fm [name=vend]"), ana)
    pg.select_option("#fm [name=vend]", "x"); a.save(); a.recarregar()
    check(f"{t} 18 vínculo corrigido para Bruno", a.S["p"][lum]["vend"], "x")
    a.abrir("Compra antiga")
    check(f"{t} 18 compra antiga sem fornecedor: Não identificado", pg.inner_text("#fVend").split("\n")[-1], "Não identificado")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120); pg.fill("#fm [name=nome]", "Compra antiga editada"); a.save()
    check(f"{t} 18 compra antiga editável sem fornecedor", (a.S["p"]["old"]["nome"], a.S["p"]["old"].get("vend")), ("Compra antiga editada", None))
    a.nav("clientes"); pg.click("[data-a=cliTab][data-k=vend]"); pg.locator("[data-a=fichaCli][data-id='x']:visible").first.click(); pg.wait_for_timeout(120)
    pg.click("#mo [data-a=cliDel]"); pg.wait_for_timeout(100)
    check(f"{t} 18 exclusão bloqueada para quem me vendeu", ("x" in a.S["c"]), True)

# ---------------- ETAPA 19 ----------------
def etapa19(a):
    t, pg = a.tag, a.pg
    def ver(k):
        a.nav("geral"); pg.select_option("[data-c=per]", k); pg.wait_for_timeout(150)
        g = lambda s: pg.inner_text(s).strip()
        return {"caixa": g("#kCaixa"), "est": g("#kEst"), "luc": g("#lucroReal"), "evC": g("#evCaixa"), "receb": g("#gReceb"), "kpis": pg.inner_text(".kpis >> nth=0")}
    a.carregar(base(p={"cs": prod("cs", "Mesa", 1000, data="2026-11-10")}), data="2026-12-15")
    check(f"{t} 19 opção Todo o período no seletor", pg.eval_on_selector_all("[data-c=per] option", "o=>o[0].value+'|'+o[0].textContent") if (a.nav("geral") or True) else None, "all|Todo o período")
    v = ver("all")
    check(f"{t} 19 dez, todo o período: estoque 1.000, caixa 2.000", (v["est"], v["caixa"], v["luc"]), (R(1000), R(2000), R(0)))
    check(f"{t} 19 sem comparação em todo o período", (v["evC"], "Todo o histórico até 15/12/2026" in v["kpis"]), ("Escolha um mês para comparar com o anterior", True))
    v = ver("2026-12")
    check(f"{t} 19 dez (mês): comparação volta", v["evC"].startswith("R$\xa00,00 (0%)") or v["evC"].startswith("R$\xa00,00"), True)
    # vende em janeiro
    a.relogio("2027-01-10"); a.recarregar()
    vender(a, "Mesa", "1300")
    a.relogio("2027-01-20"); a.recarregar()
    v = ver("all")
    check(f"{t} 19 jan, todo o período: estoque 0, caixa 3.300, lucro 300, recebido 1.300", (v["est"], v["caixa"], v["luc"], v["receb"]), (R(0), R(3300), R(300), R(1300)))
    v = ver("2026-11")
    check(f"{t} 19 nov histórico continua com 1.000 em estoque", (v["est"], v["caixa"]), (R(1000), R(2000)))
    v = ver("all")
    check(f"{t} 19 troca de filtros: volta a todo o período", (v["est"], v["caixa"]), (R(0), R(3300)))
    check(f"{t} 19 caixa = saldo, não soma de fechamentos", v["caixa"] != R(3000 + 2000 + 2000 + 3300), True)
    a.recarregar(); a.nav("geral")
    check(f"{t} 19 seleção persiste ao navegar", pg.input_value("[data-c=per]") in ("all", "2027-01"), True)
    # base vazia
    a.carregar({"p": {}, "m": {}, "c": {}, "b": {}, "cfg": {"loja": "Vazia"}}, data="2027-01-20")
    v = ver("all")
    check(f"{t} 19 base vazia: zeros e sem dados", (v["caixa"], v["est"], v["luc"], "Sem dados" in v["kpis"]), (R(0), R(0), R(0), True))

ETAPAS = {15: etapa15, 16: etapa16, 17: etapa17, 18: etapa18, 19: etapa19}

def main():
    sel = [int(x) for x in sys.argv[1:]] or sorted(ETAPAS)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag, vp, mob in [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True)]:
            for n in sel:
                ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=2 if mob else 1)
                pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
                ETAPAS[n](App(pg, tag, mob))
                ctx.close()
        b.close()
    print("\nFALHAS:", errors or "nenhuma")
    raise SystemExit(1 if errors else 0)

if __name__ == "__main__": main()
