"""Etapa 4 (v2.6 beta): canal de compra — exibição de Outros, produtos antigos sem canal.
Roda no computador (1440 px) e no celular (390 px), com dados fictícios.
Uso: python tests/etapa4.py"""
from playwright.sync_api import sync_playwright
from _nav import sit
from _nav import clicar_compra
from _nav import filtro_plat
from _nav import ir
import json, pathlib

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)

# formato antigo: um produto sem canal (nem pagamento) e um com código antigo
DADOS = {
  "p": {
    "sem": {"id": "sem", "nome": "Moldura antiga", "cat": "Outros", "cond": "Novo", "acess": "Vidro", "data": "2026-09-15",
            "valor": 300, "pret": 450, "obs": "Obs original", "foto": None, "criado": 1,
            "desp": [{"id": "d1", "desc": "Verniz", "valor": 35, "data": "2026-09-20"}]},
    "ant": {"id": "ant", "nome": "Poltrona antiga", "cat": "Móveis", "cond": "Novo", "acess": "", "data": "2026-10-01",
            "valor": 900, "pret": 1300, "plat": "LOJA01", "platOutro": "", "obs": "", "foto": None, "desp": [], "criado": 2},
  },
  "m": {"m1": {"id": "m1", "tipo": "entrada", "desc": "Capital inicial", "valor": 20000, "data": "2026-09-01"}},
  "c": {}, "b": {}, "cfg": {"loja": "Loja Teste"},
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
    def nova_compra(nome, valor, plat, outro=None):
        nav("Estoque")
        clicar_compra(pg)
        pg.wait_for_timeout(100)
        pg.fill("#fm [name=nome]", nome); pg.fill("#fm [name=valor]", valor)
        pg.select_option("#fm [name=plat]", plat); pg.select_option("#fm [name=pag]", "Pix")
        if outro is not None: pg.fill("#fm [name=platOutro]", outro)
    def abrir(nome):
        nav("Estoque"); sit(pg, "todos"); pg.fill("#q", nome); pg.wait_for_timeout(100)
        pg.click(sel + " >> nth=0" if mobile else ".tblw tbody tr .pn >> nth=0"); pg.wait_for_timeout(150)
    def editar(nome): abrir(nome); pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(150)
    plat_ficha = lambda: pg.inner_text("#fPlat").split("\n")[-1]
    pid_of = lambda nome: next(k for k, v in S()["p"].items() if v["nome"] == nome)

    pg.goto(URL); pg.evaluate("d=>localStorage.setItem('stokbrik_v1',JSON.stringify(d))", DADOS); recarregar()

    # A. os três canais predefinidos
    for i, pl in enumerate(["Loja física", "Redes sociais", "Indicação"]):
        nova_compra(f"Item {pl}", str(100 + i), pl); save()
    recarregar()
    for pl in ["Loja física", "Redes sociais", "Indicação"]:
        abrir(f"Item {pl}")
        check(f"{tag} A detalhes {pl}", plat_ficha().split(" · ")[0], pl)
        pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
        check(f"{tag} A edição {pl}", (pg.input_value("#fm [name=plat]"), pg.is_visible("#fm [name=platOutro]")), (pl, False))
        fechar_modal()

    # B. Outros + Bazar, validações
    nova_compra("Quadro Bazar", "80", "Outros")
    check(f"{tag} B campo Nome do canal aparece", pg.is_visible("#fm [name=platOutro]"), True)
    save(); check(f"{tag} B vazio recusado", err(), "Informe o nome do canal.")
    pg.fill("#fm [name=platOutro]", "    "); save(); check(f"{tag} B só espaços recusado", err(), "Informe o nome do canal.")
    check(f"{tag} B nada salvo com erro", any(v["nome"] == "Quadro Bazar" for v in S()["p"].values()), False)
    pg.fill("#fm [name=platOutro]", "  Bazar "); save()
    recarregar(); abrir("Quadro Bazar")
    check(f"{tag} B detalhes mostram só Bazar", plat_ficha().split(" · ")[0], "Bazar")
    check(f"{tag} B detalhes sem 'Outros'", "Outros" in pg.inner_text("#fPlat"), False)
    pg.screenshot(path=f"{OUT}/e4_{tag}_B_ficha_bazar.png")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    check(f"{tag} B edição abre Outros + Bazar", (pg.input_value("#fm [name=plat]"), pg.input_value("#fm [name=platOutro]"), pg.is_visible("#fm [name=platOutro]")), ("Outros", "Bazar", True))
    pg.screenshot(path=f"{OUT}/e4_{tag}_B_edicao.png")
    nav("Estoque"); pg.fill("#q", "Quadro"); pg.wait_for_timeout(100)
    check(f"{tag} B estoque mostra Bazar", "Bazar" in pg.inner_text("#lista") or mobile, True)

    # C. Bazar → Loja física; depois alteração cancelada
    editar("Quadro Bazar"); pg.select_option("#fm [name=plat]", "Loja física")
    check(f"{tag} C nome some ao trocar", pg.is_visible("#fm [name=platOutro]"), False)
    save(); recarregar(); abrir("Quadro Bazar")
    check(f"{tag} C detalhes Loja física", plat_ficha().split(" · ")[0], "Loja física")
    check(f"{tag} C Bazar não aparece no canal", "Bazar" in pg.inner_text("#fPlat"), False)
    p = S()["p"][pid_of("Quadro Bazar")]
    check(f"{tag} C dado limpo", (p["plat"], p["platOutro"]), ("Loja física", ""))
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    check(f"{tag} C edição abre Loja física sem nome", (pg.input_value("#fm [name=plat]"), pg.input_value("#fm [name=platOutro]")), ("Loja física", ""))
    pg.select_option("#fm [name=plat]", "Indicação"); pg.fill("#fm [name=nome]", "Nome que não vale")
    pg.click("#mo .mf >> text=Cancelar"); pg.wait_for_timeout(120)
    recarregar(); abrir("Quadro Bazar")
    check(f"{tag} C cancelar mantém Loja física", (S()["p"][pid_of("Quadro Bazar")]["plat"], plat_ficha().split(" · ")[0]), ("Loja física", "Loja física"))
    fechar_modal()

    # D. produto antigo sem canal: altera só a observação
    antes = S()["p"]["sem"]
    abrir("Moldura antiga")
    check(f"{tag} D antigo abre: Não informado", plat_ficha().split(" · ")[0], "Não informado")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(120)
    check(f"{tag} D edição sem canal", pg.input_value("#fm [name=plat]"), "")
    check(f"{tag} D opção vazia diz Não informado", pg.inner_text("#fm [name=plat] option >> nth=0"), "Não informado")
    if not pg.is_visible("#fm [name=obs]"): pg.click("#fm details.opt summary")
    pg.fill("#fm [name=obs]", "Obs nova"); save()
    check(f"{tag} D salva sem exigir canal", pg.inner_text("#toast"), "Compra atualizada")
    recarregar(); depois = S()["p"]["sem"]
    check(f"{tag} D observação salva", depois["obs"], "Obs nova")
    check(f"{tag} D demais dados preservados", {k: v for k, v in depois.items() if k != "obs"}, {k: v for k, v in antes.items() if k != "obs"})
    check(f"{tag} D custo preservado", J("window.__sb.custo(window.__sb.S().p.sem)"), 335)
    # código antigo: altera só a observação, filtro Loja física continua incluindo
    antes = S()["p"]["ant"]
    editar("Poltrona antiga")
    check(f"{tag} D LOJA01 selecionado", pg.input_value("#fm [name=plat]"), "LOJA01")
    if not pg.is_visible("#fm [name=obs]"): pg.click("#fm details.opt summary")
    pg.fill("#fm [name=obs]", "Revisado"); save()
    recarregar(); depois = S()["p"]["ant"]
    check(f"{tag} D LOJA01 preservado", {k: v for k, v in depois.items() if k != "obs"}, {k: v for k, v in antes.items() if k != "obs"})
    nav("Estoque"); sit(pg, "disp"); pg.fill("#q", ""); filtro_plat(pg, mobile, "Loja física"); pg.wait_for_timeout(100)
    check(f"{tag} D filtro Loja física inclui LOJA01", sorted(pg.locator(sel).all_inner_texts()).__len__(), 3)  # Item Loja física, Quadro (agora Loja física), Poltrona LOJA01
    filtro_plat(pg, mobile, "")

    # E. compra pela Loja física, venda pelo Redes sociais
    nova_compra("Tapete 24", "1000", "Loja física"); save()
    abrir("Tapete 24"); pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    pg.fill("#fm [name=preco]", "1500"); pg.select_option("#fm [name=plat]", "Redes sociais")
    pg.fill("#fm [name=taxas]", "50"); pg.fill("#fm [name=frete]", "20")
    check(f"{tag} E venda oferece os mesmos canais (v2.9)", pg.eval_on_selector_all("#fm [name=plat] option", "o=>o.map(x=>x.value).filter(Boolean)"), ["Loja física", "Loja online", "Redes sociais", "Indicação", "Outros"])
    save(); recarregar()
    p = S()["p"][pid_of("Tapete 24")]
    r = J("id=>window.__sb.res(window.__sb.S().p[id])", p["id"])
    check(f"{tag} E canais independentes", (p["plat"], p["venda"]["plat"]), ("Loja física", "Redes sociais"))
    check(f"{tag} E custo, venda e lucro", (r["custo"], r["preco"], r["lucro"]), (1000, 1500, 430))
    abrir("Tapete 24"); t = pg.inner_text("#mo .dl")
    check(f"{tag} E ficha mostra os dois canais", ("Loja física ·" in t, "Redes sociais ·" in t), (True, True))
    pg.screenshot(path=f"{OUT}/e4_{tag}_E_ficha_vendido.png")
    fechar_modal()

    ver = J("window.__sb.VERSAO")
    if mobile: pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)  # v2.35: versão no rodapé de "Mais"
    check(f"{tag} selo Beta v{ver}", pg.get_attribute("#mo .beta" if mobile else ".side .beta", "aria-label"), f"Beta v{ver} · ver novidades")
    pg.click("#mo .beta" if mobile else ".side .beta"); pg.wait_for_timeout(120)
    check(f"{tag} notas começam pela versão atual", pg.inner_text("#notaAtual").startswith(f"Beta v{ver} ·"), True)
    fechar_modal()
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
