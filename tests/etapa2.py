"""Etapa 2 (v2.4 beta): clientes, fiado e parcelas.
Roda no computador (1440 px) e no celular (390 px), com dados fictícios no formato da v2.3.
Uso: python tests/etapa2.py"""
from playwright.sync_api import sync_playwright
from _nav import sit
from _nav import ir
import json, pathlib, tempfile, datetime

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
HOJE = datetime.date.today().isoformat()
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)

def prod(i, nome, valor, **kw):
    d = {"id": i, "nome": nome, "cat": "Móveis", "cond": "Novo", "acess": "", "data": "2026-11-01", "valor": valor,
         "pret": 0, "plat": "Loja física", "platOutro": "", "pag": "Pix", "obs": "", "foto": None, "desp": [], "criado": 1}
    d.update(kw); return d

# formato v2.3: sem clientes, venda sem forma/cliente
LEGADO = {
  "p": {
    "p1": prod("p1", "Estante de ferro", 500), "p2": prod("p2", "Cômoda", 60), "p3": prod("p3", "Vaso pequeno", 600),
    "p4": prod("p4", "Espelho", 150), "p5": prod("p5", "Mesa de jantar", 700), "p6": prod("p6", "Lâmpada extra", 80),
    "v1": prod("v1", "Vaso antigo", 20, plat="LOJA01", pag=None,
               venda={"data": "2026-11-10", "preco": 70, "plat": "LOJA02", "platOutro": "", "taxas": 0, "frete": 10}),
  },
  "m": {"m1": {"id": "m1", "tipo": "entrada", "desc": "Capital inicial", "valor": 10000, "data": "2026-10-01"}},
  "cfg": {"loja": "Loja Teste"},
}

def run(pg, tag, mobile):
    S = lambda: pg.evaluate("window.__sb.S()")
    J = lambda js, *a: pg.evaluate(js, *a)
    sel = ".plist .prow" if mobile else ".tblw tbody tr"
    def fechar_modal():
        if not pg.locator("#mo").is_hidden(): pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(80)
    def nav(name):
        fechar_modal(); ir(pg, mobile, name); pg.wait_for_timeout(120)
    def save(): pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(200)
    def err(): return pg.inner_text("#ferr") if pg.locator("#ferr").count() else ""
    def recarregar(): pg.reload(); pg.wait_for_timeout(400)
    def abrir(nome):
        nav("Estoque"); sit(pg, "todos"); pg.fill("#q", nome); pg.wait_for_timeout(100)
        pg.click(sel + " >> nth=0" if mobile else ".tblw tbody tr .pn >> nth=0"); pg.wait_for_timeout(150)
    def abrir_venda(nome, preco):
        abrir(nome); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
        pg.fill("#fm [name=preco]", preco); pg.select_option("#fm [name=plat]", "Loja física")
    def fiado(n, venc1, entrada=None):
        pg.click("#fm .seg label:has(input[value=fiado]) span"); pg.wait_for_timeout(80)
        assert pg.is_checked("#fm [name=forma][value=fiado]")
        if entrada is not None: pg.fill("#fm [name=entrada]", entrada)
        pg.fill("#fm [name=np]", str(n)); pg.fill("#fm [name=venc1]", venc1); pg.wait_for_timeout(80)
    def parc_form():
        return [(pg.input_value(f"#fm [name=pv{i}]"), pg.input_value(f"#fm [name=pd{i}]")) for i in range(pg.locator("#fm [data-pi]").count())]
    pid_of = lambda nome: next(k for k, v in S()["p"].items() if v["nome"] == nome)
    cid_of = lambda nome: next(k for k, v in S()["c"].items() if v["nome"] == nome)
    caixa = lambda: J("window.__sb.caixa().saldo")
    ndisp = lambda: J("Object.values(window.__sb.S().p).filter(p=>!p.venda).length")
    fres = lambda nome: J("id=>window.__sb.fiadoRes(window.__sb.S().p[id].venda)", pid_of(nome))
    movs_de = lambda nome: J("id=>window.__sb.movs().filter(m=>m.pid===id).map(m=>({t:m.t,data:m.data,valor:m.valor,desc:m.desc}))", pid_of(nome))

    pg.goto(URL); pg.evaluate("d=>localStorage.setItem('stokbrik_v1',JSON.stringify(d))", LEGADO); recarregar()
    # 7a. dados da v2.3 carregam
    check(f"{tag} 7 legado: clientes vazio", S().get("c"), {})
    check(f"{tag} 7 legado: caixa = 10000 − 2110 compras + 60 venda", caixa(), 10000 - 2110 + 60)
    nav("Clientes")
    check(f"{tag} 7 página Clientes abre vazia", pg.is_visible("text=Nenhum cliente ainda"), True)
    pg.screenshot(path=f"{OUT}/e2_{tag}_0_clientes_vazio.png", full_page=True)

    # 1. venda de R$ 900 em 3× R$ 300, cliente criado na venda
    cx0, d0 = caixa(), ndisp()
    abrir_venda("Estante de ferro", "900")
    pg.select_option("#fm [name=cli]", "__novo")
    check(f"{tag} 5 campos de cliente novo aparecem", pg.is_visible("#fm [name=cliNome]"), True)
    pg.fill("#fm [name=cliNome]", "Maria Teste"); pg.fill("#fm [name=cliTel]", "(11) 99999-0001")
    fiado(3, "10/01/2027")
    check(f"{tag} 1 parcelas geradas", parc_form(), [("300,00", "10/01/2027"), ("300,00", "10/02/2027"), ("300,00", "10/03/2027")])
    pg.screenshot(path=f"{OUT}/e2_{tag}_1_venda_fiado.png", full_page=True)
    save()
    check(f"{tag} 1 toast fiado", pg.inner_text("#toast"), "Venda fiada registrada · R$\xa0900,00 a receber")
    recarregar()
    f = fres("Estante de ferro")
    check(f"{tag} 1 uma venda", J("id=>!!window.__sb.S().p[id].venda", pid_of("Estante de ferro")), True)
    check(f"{tag} 1 uma baixa no estoque", ndisp(), d0 - 1)
    check(f"{tag} 1 três parcelas em aberto", (f["n"], f["faltam"]), (3, 3))
    check(f"{tag} 1 R$ 900 a receber", f["aberto"], 900)
    check(f"{tag} 1 R$ 0 recebido", f["recebido"], 0)
    check(f"{tag} 1 caixa sem entrada da venda", caixa(), cx0)
    check(f"{tag} 1 nenhum movimento de entrada", [m for m in movs_de("Estante de ferro") if m["t"] == "venda"], [])
    check(f"{tag} 1 previsão por mês", J("window.__sb.previsao().map(x=>[x.k,x.n,x.v])"), [["2027-01", 1, 300], ["2027-02", 1, 300], ["2027-03", 1, 300]])
    nav("Clientes")
    check(f"{tag} 1 KPI a receber", "R$\xa0900,00" in pg.inner_text(".kpis"), True)
    # v2.12: a lista principal mostra só o mês atual; o calendário completo fica na ficha da venda
    check(f"{tag} 1 nenhuma parcela de 2027 na lista do mês atual", pg.locator("#abertas [data-a=receber]").count(), 0)
    pg.screenshot(path=f"{OUT}/e2_{tag}_1_clientes.png", full_page=True)
    abrir("Estante de ferro")
    check(f"{tag} 1 3 parcelas na ficha da venda", pg.locator("#mo [data-a=receber]").count(), 3)

    # 2. parcela de janeiro paga em fevereiro
    pg.click("#mo [data-a=receber] >> nth=0"); pg.wait_for_timeout(120)
    pg.fill("#fm [name=data]", "15/02/2027"); save()
    f = fres("Estante de ferro"); p1 = S()["p"][pid_of("Estante de ferro")]["venda"]["parc"]
    check(f"{tag} 2 restam 2 parcelas", f["faltam"], 2)
    check(f"{tag} 2 R$ 600 em aberto", f["aberto"], 600)
    check(f"{tag} 2 caixa +300", caixa(), cx0 + 300)
    check(f"{tag} 2 recebimento em fevereiro", [(m["data"], m["valor"]) for m in movs_de("Estante de ferro") if m["t"] == "venda"], [("2027-02-15", 300)])
    check(f"{tag} 2 vencimento original mantido", (p1[0]["venc"], p1[0]["pago"]["data"]), ("2027-01-10", "2027-02-15"))
    # v2.11: quitou em 15/02 → parcelas seguintes passam a 15/03 e 15/04
    check(f"{tag} 2 previsão recalculada a partir da quitação", J("window.__sb.previsao().map(x=>x.k)"), ["2027-03", "2027-04"])

    # 3. clique duplo em marcar e em confirmar; recarrega e tenta de novo
    pc2 = p1[1]["id"]
    abrir("Estante de ferro"); pg.dblclick(f"#mo [data-a=receber][data-pc='{pc2}']"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=data]", "20/02/2027")
    pg.dblclick("#mo .mf .btn.pri"); pg.wait_for_timeout(250)
    rec = lambda: [m for m in movs_de("Estante de ferro") if m["t"] == "venda" and m["desc"].startswith("Parcela 2/3")]
    check(f"{tag} 3 um único recebimento da parcela 2", [(m["data"], m["valor"]) for m in rec()], [("2027-02-20", 300)])
    recarregar(); abrir("Estante de ferro")
    check(f"{tag} 3 após recarregar: sem botão para a parcela 2", pg.locator(f"[data-a=receber][data-pc='{pc2}']").count(), 0)
    fechar_modal()
    check(f"{tag} 3 tentar de novo (direto) é recusado", J("a=>window.__sb.receberParcela(a[0],a[1],'2027-03-01')", [pid_of("Estante de ferro"), pc2]), "ja")
    check(f"{tag} 3 tentar a parcela 1 de novo é recusado", J("a=>window.__sb.receberParcela(a[0],a[1],'2027-03-01')", [pid_of("Estante de ferro"), p1[0]["id"]]), "ja")
    check(f"{tag} 3 continua um único recebimento", len(rec()), 1)
    check(f"{tag} 3 caixa +600 no total", caixa(), cx0 + 600)
    abrir("Estante de ferro")
    check(f"{tag} 3 ficha mostra 2 recebidas", pg.locator("#mo .flag.ok >> text=Recebida").count(), 2)
    pg.screenshot(path=f"{OUT}/e2_{tag}_3_ficha_produto.png", full_page=True)
    pg.click("#mo .mf >> text=Editar venda"); pg.wait_for_timeout(150)
    check(f"{tag} 3 edição trava o parcelamento", pg.locator("#mo .alert >> text=travados").count(), 1)
    check(f"{tag} 3 preço somente leitura", pg.get_attribute("#fm [name=preco]", "readonly") is not None, True)
    save()
    check(f"{tag} 3 salvar travado não muda parcelas", S()["p"][pid_of("Estante de ferro")]["venda"]["parc"], p1[:1] + [dict(p1[1], pago={"data": "2027-02-20", "valor": 300})] + p1[2:])
    check(f"{tag} 3 salvar travado não muda caixa", caixa(), cx0 + 600)

    # 4. R$ 100 em 3×, vencimento dia 31, mesmo cliente
    abrir_venda("Cômoda", "100"); pg.select_option("#fm [name=cli]", cid_of("Maria Teste"))  # v2.19: rótulo inclui o contato
    fiado(3, "31/01/2027")
    pf = parc_form()
    check(f"{tag} 4 R$ 100 em 3× fecha no centavo", pf, [("33,33", "31/01/2027"), ("33,33", "28/02/2027"), ("33,34", "31/03/2027")])
    save()
    vs = S()["p"][pid_of("Cômoda")]["venda"]["parc"]
    check(f"{tag} 4 soma salva = 100", round(sum(x["valor"] for x in vs) * 100), 10000)
    check(f"{tag} 4 31/01 → fim de fevereiro → 31/03", [x["venc"] for x in vs], ["2027-01-31", "2027-02-28", "2027-03-31"])
    check(f"{tag} 4 ano bissexto: 31/01/2028 → 29/02", J("window.__sb.gerarParcelas(100,3,'2028-01-31').map(x=>x.venc)"), ["2028-01-31", "2028-02-29", "2028-03-31"])
    check(f"{tag} 4 R$ 0,05 em 3× fecha", J("window.__sb.gerarParcelas(0.05,3,'2027-01-10').map(x=>x.valor)"), [0.01, 0.01, 0.03])
    # parcela única + soma errada recusada
    abrir_venda("Espelho", "250"); pg.select_option("#fm [name=cli]", "__novo"); pg.fill("#fm [name=cliNome]", "João Teste")
    fiado(1, "05/01/2027")
    check(f"{tag} 4 parcela única", parc_form(), [("250,00", "05/01/2027")])
    pg.fill("#fm [name=pv0]", "200"); save()
    check(f"{tag} 4 soma diferente recusada", err(), "A soma das parcelas (R$\xa0200,00) precisa ser igual a R$\xa0250,00.")
    check(f"{tag} 4 cliente não criado com erro", any(c["nome"] == "João Teste" for c in S()["c"].values()), False)
    pg.fill("#fm [name=pv0]", "250"); save()
    check(f"{tag} 4 fiado parcela única salvo", (fres("Espelho")["n"], fres("Espelho")["aberto"]), (1, 250))

    # 4b. entrada
    cxa = caixa()
    abrir_venda("Mesa de jantar", "1000")
    fiado(2, "05/12/2026", entrada="400"); save()
    check(f"{tag} 4b fiado sem cliente recusado", err(), "Venda fiada precisa de um cliente. Escolha ou cadastre.")
    pg.select_option("#fm [name=cli]", "__novo"); pg.fill("#fm [name=cliNome]", "Ana Teste")
    pg.fill("#fm [name=entrada]", "1000"); pg.wait_for_timeout(80); save()
    check(f"{tag} 4b entrada ≥ preço recusada", err(), "A entrada precisa ser menor que o preço final.")
    pg.fill("#fm [name=entrada]", "400"); pg.wait_for_timeout(80)
    check(f"{tag} 4b parcelas do restante", parc_form(), [("300,00", "05/12/2026"), ("300,00", "05/01/2027")])
    save()
    f = fres("Mesa de jantar")
    check(f"{tag} 4b caixa +400 na data da venda", ([(m["data"], m["valor"]) for m in movs_de("Mesa de jantar") if m["t"] == "venda"], caixa()), ([(HOJE, 400)], cxa + 400))
    check(f"{tag} 4b R$ 600 em aberto, 400 recebido", (f["aberto"], f["recebido"], f["faltam"]), (600, 400, 2))

    # 5. histórico por cliente
    recarregar(); nav("Clientes")
    pg.locator(f"[data-a=fichaCli][data-id='{cid_of('Maria Teste')}']:visible").first.click(); pg.wait_for_timeout(150)
    h = pg.inner_text("#cHist")
    check(f"{tag} 5 Maria: dois produtos", ("Estante de ferro" in h, "Cômoda" in h, pg.inner_text("#cN")), (True, True, "2"))
    check(f"{tag} 5 Maria: saldo em aberto (300 + 100)", pg.inner_text("#cAb"), "R$\xa0400,00")
    check(f"{tag} 5 Maria: telefone salvo", S()["c"][cid_of("Maria Teste")]["tel"], "(11) 99999-0001")
    pg.screenshot(path=f"{OUT}/e2_{tag}_5_ficha_maria.png", full_page=True)
    fechar_modal(); pg.locator(f"[data-a=fichaCli][data-id='{cid_of('João Teste')}']:visible").first.click(); pg.wait_for_timeout(150)
    h = pg.inner_text("#cHist")
    check(f"{tag} 5 João: só o Espelho", ("Espelho" in h, "Estante de ferro" in h, "Cômoda" in h), (True, False, False))
    check(f"{tag} 5 João: saldo 250", pg.inner_text("#cAb"), "R$\xa0250,00")
    fechar_modal(); pg.fill("#cq", "ana"); pg.wait_for_timeout(80)
    check(f"{tag} 5 busca de cliente", pg.locator("#cl [data-n]:visible, #clm [data-n]:visible").count(), 1)
    check(f"{tag} 5 excluir cliente com vendas é bloqueado", (pg.locator(f"[data-a=fichaCli][data-id='{cid_of('Ana Teste')}']:visible").first.click(), pg.click("#mo [data-a=cliDel]"), pg.wait_for_timeout(100), len(S()["c"]))[-1], 3)
    fechar_modal()
    # cliente cadastrado pela página
    pg.locator("main [data-a=cliNovo]:visible").first.click(); pg.wait_for_timeout(100)
    save(); check(f"{tag} 5 cliente sem nome recusado", err(), "Informe o nome do cliente.")
    pg.fill("#fm [name=nome]", "Cliente Sem Compra"); save()
    check(f"{tag} 5 cliente pela página, telefone opcional", S()["c"][cid_of("Cliente Sem Compra")].get("tel"), "")

    # 6. venda à vista sem cliente (fluxo antigo)
    cxv, dv = caixa(), ndisp()
    abrir_venda("Lâmpada extra", "150"); save()
    v6 = S()["p"][pid_of("Lâmpada extra")]["venda"]
    check(f"{tag} 6 à vista sem cliente", (v6["forma"], v6["cli"], "parc" in v6), ("vista", "", False))
    check(f"{tag} 6 estoque −1", ndisp(), dv - 1)
    check(f"{tag} 6 caixa +150 na data da venda", ([(m["data"], m["valor"]) for m in movs_de("Lâmpada extra")if m["t"] == "venda"], caixa()), ([(HOJE, 150)], cxv + 150))
    # estorno de recebimento (parcela 2 da estante)
    cxe = caixa(); abrir("Estante de ferro")
    pg.click(f"#mo [data-a=estornar][data-pc='{pc2}']"); pg.click("#okc"); pg.wait_for_timeout(200)
    f = fres("Estante de ferro")
    check(f"{tag} 6 estorno: caixa −300", caixa(), cxe - 300)
    check(f"{tag} 6 estorno: aberto volta a 600", (f["aberto"], f["faltam"]), (600, 2))
    check(f"{tag} 6 estorno volta para a ficha", pg.is_visible("#mo >> text=Ficha do produto"), True)
    # desfazer venda parcelada com uma parcela recebida (R$ 300)
    cxd, dd = caixa(), ndisp()
    pg.click("#mo .mf [data-a=desfazer]")
    check(f"{tag} 6 aviso cita o valor recebido", "R$\xa0300,00 já recebidos saem do caixa" in pg.inner_text("#mo"), True)
    pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{tag} 6 desfazer: produto volta ao estoque", (S()["p"][pid_of("Estante de ferro")]["venda"], ndisp()), (None, dd + 1))
    check(f"{tag} 6 desfazer: caixa −300 recebidos", caixa(), cxd - 300)
    check(f"{tag} 6 desfazer: caixa igual ao de antes da venda + outras vendas", caixa(), cx0 + 400 + 150)
    check(f"{tag} 6 desfazer: parcelas somem", any(x["p"]["id"] == pid_of("Estante de ferro") for x in J("window.__sb.abertas()")), False)
    nav("Clientes"); pg.locator(f"[data-a=fichaCli][data-id='{cid_of('Maria Teste')}']:visible").first.click(); pg.wait_for_timeout(150)
    check(f"{tag} 6 Maria: só o Poltrona e R$ 100 em aberto", ("Estante de ferro" in pg.inner_text("#cHist"), pg.inner_text("#cAb")), (False, "R$\xa0100,00"))
    fechar_modal()
    check(f"{tag} 6 total a receber (100 + 250 + 600)", round(J("window.__sb.abertas().reduce((s,x)=>s+x.pc.valor,0)"), 2), 950)
    check(f"{tag} 6 KPI a receber na página", "R$\xa0950,00" in (nav("Clientes"), pg.inner_text(".kpis"))[1], True)

    # 7. backup sem clientes (v2.3) é restaurado
    nav("Vendas")
    check(f"{tag} 7 vendas mostra cliente e fiado", "Ana Teste" in pg.inner_text("#view") and "Fiado" in pg.inner_text("#view"), True)
    pg.screenshot(path=f"{OUT}/e2_{tag}_7_vendas.png", full_page=True)
    bk = pathlib.Path(tempfile.gettempdir()) / f"stokbrik-backup-teste-{tag}.json"; bk.write_text(json.dumps(LEGADO), encoding="utf-8")
    pg.set_input_files("#impFile", str(bk)); pg.wait_for_timeout(150); pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{tag} 7 backup antigo: clientes vazio e 7 produtos", (S()["c"], len(S()["p"])), ({}, 7))
    recarregar()
    check(f"{tag} 7 backup antigo: caixa original", caixa(), 10000 - 2110 + 60)
    bk.unlink()
    # selo
    ver = J("window.__sb.VERSAO")
    if mobile: pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)  # v2.35: versão no rodapé de "Mais"
    check(f"{tag} 7 selo Beta v{ver}", pg.get_attribute("#mo .beta" if mobile else ".side .beta", "aria-label"), f"Beta v{ver} · ver novidades")
    nav("Clientes")
    check(f"{tag} sem rolagem lateral", J("document.documentElement.scrollWidth<=innerWidth"), True)

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mob in [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=1 if not mob else 2)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
        run(pg, tag, mob)
        ctx.close()
    b.close()
print("\nFALHAS:", errors or "nenhuma")
raise SystemExit(1 if errors else 0)
