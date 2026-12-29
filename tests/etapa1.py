"""Etapa 1 (v2.3 beta): canal de compra, forma de pagamento e selo beta.
Roda no computador (1440 px) e no celular (390 px), com dados fictícios.
Uso: python tests/etapa1.py"""
from playwright.sync_api import sync_playwright
from _nav import sit
from _nav import clicar_compra
from _nav import ir, filtro_plat
import json, pathlib

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)

# dados no formato da v2.2 (antes desta etapa): canais antigos, sem forma de pagamento
LEGADO = {
  "p": {
    "old1": {"id": "old1", "nome": "Poltrona de linho antiga", "cat": "Móveis", "cond": "Novo", "acess": "1 almofada",
             "data": "2026-10-01", "valor": 1500, "pret": 2000, "plat": "LOJA01", "platOutro": "", "obs": "Fornecedor do bairro",
             "foto": None, "desp": [{"id": "d1", "desc": "Limpeza", "valor": 50, "data": "2026-10-02"}], "criado": 1},
    "old2": {"id": "old2", "nome": "Espelho redondo antigo", "cat": "Decoração", "cond": "Novo", "acess": "",
             "data": "2026-10-10", "valor": 1800, "pret": 2300, "plat": "REDE01", "platOutro": "", "obs": "",
             "foto": None, "desp": [], "criado": 2,
             "venda": {"data": "2026-11-05", "preco": 2300, "plat": "LOJA02", "platOutro": "", "taxas": 0, "frete": 30}},
  },
  "m": {"m1": {"id": "m1", "tipo": "entrada", "desc": "Capital inicial", "valor": 10000, "data": "2026-10-01"}},
  "cfg": {"loja": "Loja Teste"},
}

def run(pg, tag, mobile):
    S = lambda: pg.evaluate("window.__sb.S()")
    J = lambda js: pg.evaluate(js)
    def nav(name):
        if not pg.locator("#mo").is_hidden(): pg.click("#mo [data-a=fechar]")
        ir(pg, mobile, name)
    sel = ".plist .prow" if mobile else ".tblw tbody tr"
    save = lambda: (pg.click("#mo .mf .btn.pri"), pg.wait_for_timeout(200))
    err = lambda: pg.inner_text("#ferr")
    pid_of = lambda nome: next(k for k, v in S()["p"].items() if v["nome"] == nome)
    def totais():
        return J("({disp:window.__sb.S()&&Object.values(window.__sb.S().p).filter(p=>!p.venda).length,"
                 "capital:window.__sb.capital(),caixa:window.__sb.caixa().saldo,"
                 "custos:Object.values(window.__sb.S().p).map(p=>window.__sb.custo(p)).reduce((a,b)=>a+b,0),"
                 "lucro:window.__sb.stats(Object.values(window.__sb.S().p).filter(p=>p.venda)).lucro})")
    def recarregar():
        pg.reload(); pg.wait_for_timeout(400)
    def nova_compra():
        nav("Estoque"); pg.wait_for_timeout(100)
        clicar_compra(pg)
        pg.wait_for_timeout(100)
    def abrir(nome):
        nav("Estoque"); pg.wait_for_timeout(100)
        sit(pg, "todos"); pg.fill("#q", nome); pg.wait_for_timeout(100)
        pg.click(sel + " >> nth=0" if mobile else ".tblw tbody tr .pn >> nth=0"); pg.wait_for_timeout(150)
    def ficha(): return pg.inner_text("#fPlat"), pg.inner_text("#fPag")
    def editar(nome):
        abrir(nome); pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(150)

    # carrega dados antigos (v2.2)
    pg.goto(URL); pg.evaluate("d=>localStorage.setItem('stokbrik_v1',JSON.stringify(d))", LEGADO); recarregar()
    check(f"{tag} legado: 2 produtos carregados", len(S()["p"]), 2)
    t0 = totais()

    # 1. Loja física via Pix, salva, recarrega, ficha mostra Loja física e Pix
    nova_compra()
    plats = pg.eval_on_selector_all("#fm [name=plat] option", "o=>o.map(x=>x.value).filter(Boolean)")
    check(f"{tag} 1 opções de canal", plats, ["Loja física", "Loja online", "Redes sociais", "Indicação", "Outros"])
    pags = pg.eval_on_selector_all("#fm [name=pag] option", "o=>o.map(x=>x.value).filter(Boolean)")
    check(f"{tag} 1 opções de pagamento", pags, ["Pix", "Dinheiro", "Cartão de crédito"])
    pg.fill("#fm [name=nome]", "Abajur de cerâmica"); pg.fill("#fm [name=valor]", "300")
    pg.select_option("#fm [name=plat]", "Loja física")
    save()
    check(f"{tag} 1 nova compra sem pagamento é recusada", err(), "Escolha a forma de pagamento da compra.")
    check(f"{tag} 1 cartão oculto fora do cartão", pg.is_visible("#w_cartao"), False)
    pg.select_option("#fm [name=pag]", "Pix"); save()
    check(f"{tag} 1 toast", pg.inner_text("#toast"), "Compra registrada")
    recarregar(); abrir("Abajur"); f = ficha()
    check(f"{tag} 1 ficha mostra Loja física", f[0].split("\n")[-1].startswith("Loja física ·"), True)
    check(f"{tag} 1 ficha mostra Pix", f[1].split("\n")[-1], "Pix")
    pg.screenshot(path=f"{OUT}/e1_{tag}_1_ficha_loja_pix.png")

    # 2. Outros + Feira local + cartão Cartão da loja; validações
    nova_compra()
    pg.fill("#fm [name=nome]", "Caixa organizadora G"); pg.fill("#fm [name=valor]", "450")
    check(f"{tag} 2 campo nome do canal oculto", pg.is_visible("#fm [name=platOutro]"), False)
    pg.select_option("#fm [name=plat]", "Outros")
    check(f"{tag} 2 campo nome do canal aparece", pg.is_visible("#fm [name=platOutro]"), True)
    pg.select_option("#fm [name=pag]", "Cartão de crédito")
    check(f"{tag} 2 campo nome do cartão aparece", pg.is_visible("#fm [name=cartao]"), True)
    save(); check(f"{tag} 2 Outros com nome em branco recusado", err(), "Informe o nome do canal.")
    pg.fill("#fm [name=platOutro]", "   "); save()
    check(f"{tag} 2 Outros só com espaços recusado", err(), "Informe o nome do canal.")
    pg.fill("#fm [name=platOutro]", "Feira local"); save()
    check(f"{tag} 2 cartão sem nome recusado", err(), "Informe o nome do cartão.")
    check(f"{tag} 2 nada salvo com erro", len(S()["p"]), 3)
    pg.fill("#fm [name=cartao]", "Cartão da loja")
    pg.screenshot(path=f"{OUT}/e1_{tag}_2_form_outros_cartao.png")
    save(); recarregar(); abrir("organizadora"); f = ficha()
    check(f"{tag} 2 ficha mostra Feira local (v2.6: só o nome)", f[0].split("\n")[-1].startswith("Feira local ·"), True)
    check(f"{tag} 2 ficha cartão", f[1].split("\n")[-1], "Cartão de crédito · Cartão da loja")
    pg.screenshot(path=f"{OUT}/e1_{tag}_2_ficha.png")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(150)
    check(f"{tag} 2 edição reabre Feira local", pg.input_value("#fm [name=platOutro]"), "Feira local")
    check(f"{tag} 2 edição reabre Cartão da loja", pg.input_value("#fm [name=cartao]"), "Cartão da loja")

    # 3. troca Outros→Indicação e cartão→Dinheiro: só valores atuais
    pg.select_option("#fm [name=plat]", "Indicação"); pg.select_option("#fm [name=pag]", "Dinheiro")
    check(f"{tag} 3 campo cartão some", pg.is_visible("#fm [name=cartao]"), False)
    save(); recarregar(); abrir("organizadora"); f = ficha(); txt = pg.inner_text("#mo")
    check(f"{tag} 3 ficha Indicação", f[0].split("\n")[-1].startswith("Indicação ·"), True)
    check(f"{tag} 3 ficha Dinheiro", f[1].split("\n")[-1], "Dinheiro")
    check(f"{tag} 3 sem Feira local na ficha", "Feira local" in txt, False)
    check(f"{tag} 3 sem nome do cartão na ficha", "Cartão da loja" in txt, False)
    p = S()["p"][pid_of("Caixa organizadora G")]
    check(f"{tag} 3 dado: platOutro limpo", p.get("platOutro"), "")
    check(f"{tag} 3 dado: cartão removido", "cartao" in p, False)
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(150)
    check(f"{tag} 3 edição: cartão vazio", pg.input_value("#fm [name=cartao]"), "")
    pg.click("#mo [data-a=fechar]")

    # 4. produtos antigos: sem pagamento e com canal antigo; edita só o nome
    antes1 = S()["p"]["old1"]; antes2 = S()["p"]["old2"]
    abrir("Poltrona"); f = ficha()
    check(f"{tag} 4 antigo abre: LOJA01 visível", "LOJA01" in f[0] and "registro antigo" in f[0], True)
    check(f"{tag} 4 antigo abre: Não informado", f[1].split("\n")[-1], "Não informado")
    pg.screenshot(path=f"{OUT}/e1_{tag}_4_ficha_antiga.png")
    pg.click("#mo [data-a=compraEd]"); pg.wait_for_timeout(150)
    check(f"{tag} 4 edição mantém LOJA01 selecionado", pg.input_value("#fm [name=plat]"), "LOJA01")
    check(f"{tag} 4 edição não supõe pagamento", pg.input_value("#fm [name=pag]"), "")
    pg.fill("#fm [name=nome]", "Poltrona de linho cinza"); save()
    check(f"{tag} 4 antigo salva sem exigir pagamento", pg.inner_text("#toast"), "Compra atualizada")
    editar("Espelho"); pg.fill("#fm [name=nome]", "Espelho redondo 60 cm"); save()
    recarregar()
    d1 = S()["p"]["old1"]; d2 = S()["p"]["old2"]
    check(f"{tag} 4 Poltrona: só o nome mudou", {k: v for k, v in d1.items() if k != "nome"}, {k: v for k, v in antes1.items() if k != "nome"})
    check(f"{tag} 4 Poltrona: sem pagamento atribuído", "pag" in d1 or "cartao" in d1, False)
    check(f"{tag} 4 Espelho: só o nome mudou", {k: v for k, v in d2.items() if k != "nome"}, {k: v for k, v in antes2.items() if k != "nome"})
    check(f"{tag} 4 Espelho: venda em LOJA02 preservada", d2["venda"]["plat"], "LOJA02")
    check(f"{tag} 4 nomes novos", (d1["nome"], d2["nome"]), ("Poltrona de linho cinza", "Espelho redondo 60 cm"))
    nav("Estoque"); pg.wait_for_timeout(100); sit(pg, "disp"); pg.fill("#q", "")
    filtro_plat(pg, mobile, "Loja física"); pg.wait_for_timeout(100)
    check(f"{tag} 4 filtro Loja física inclui LOJA01 antigo", pg.locator(sel).count(), 2)
    filtro_plat(pg, mobile, "")

    # 5. totais iguais ao editar só canal ou nome do cartão
    t1 = totais()
    check(f"{tag} 5 totais esperados após compras", (t1["disp"], t1["capital"], t1["caixa"]),
          (t0["disp"] + 2, t0["capital"] + 750, t0["caixa"] - 750))
    editar("organizadora"); pg.select_option("#fm [name=plat]", "Redes sociais"); save()
    check(f"{tag} 5 trocar canal não muda totais", totais(), t1)
    editar("Abajur"); pg.select_option("#fm [name=pag]", "Cartão de crédito"); pg.fill("#fm [name=cartao]", "Cartão da loja"); save()
    check(f"{tag} 5 trocar pagamento não muda totais", totais(), t1)
    editar("Abajur"); pg.fill("#fm [name=cartao]", "Cartão reserva"); save()
    check(f"{tag} 5 trocar nome do cartão não muda totais", totais(), t1)
    check(f"{tag} 5 nome do cartão atualizado", S()["p"][pid_of("Abajur de cerâmica")]["cartao"], "Cartão reserva")
    editar("Abajur"); save(); editar("Abajur"); save()
    check(f"{tag} 5 salvar a mesma edição 2x não muda totais", totais(), t1)
    check(f"{tag} 5 edição não cria produto", len(S()["p"]), 4)
    # clique duplo no salvar de uma compra nova: um registro, uma saída no caixa
    nova_compra(); pg.fill("#fm [name=nome]", "Vaso de barro"); pg.fill("#fm [name=valor]", "40")
    pg.select_option("#fm [name=plat]", "Indicação"); pg.select_option("#fm [name=pag]", "Pix")
    pg.dblclick("#mo .mf .btn.pri"); pg.wait_for_timeout(250)
    check(f"{tag} 5 clique duplo cria 1 produto", sum(1 for v in S()["p"].values() if v["nome"] == "Vaso de barro"), 1)
    check(f"{tag} 5 clique duplo: caixa sai 1 vez", totais()["caixa"], t1["caixa"] - 40)
    recarregar()
    check(f"{tag} 5 após recarregar: caixa", totais()["caixa"], t1["caixa"] - 40)

    # 6. selo beta = versão das notas
    ver = J("window.__sb.VERSAO")
    if mobile: pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)  # v2.35: versão no rodapé de "Mais"
    badge = "#mo .beta" if mobile else ".side .beta"
    check(f"{tag} 6 selo visível", pg.is_visible(badge), True)
    check(f"{tag} 6 selo com versão", pg.get_attribute(badge, "aria-label"), f"Beta v{ver} · ver novidades")
    check(f"{tag} 6 selo texto", pg.inner_text(badge).replace("\n", "").replace(" ", "").replace("StokBriK·", ""), f"Betav{ver}")
    pg.screenshot(path=f"{OUT}/e1_{tag}_6_selo.png")
    pg.click(badge); pg.wait_for_timeout(150)
    check(f"{tag} 6 notas: entrada atual = selo", pg.inner_text("#notaAtual").startswith(f"Beta v{ver} ·"), True)
    check(f"{tag} 6 notas anteriores preservadas", all(v in pg.inner_text("#mo") for v in ["v2.15 ·", "v2.12 ·", "v2.11 ·"]), True)
    pg.screenshot(path=f"{OUT}/e1_{tag}_6_notas.png")
    pg.click("#mo [data-a=fechar]")
    if not mobile:
        check(f"{tag} 6 rodapé Novidades", pg.inner_text(".sfoot [data-a=notas]"), f"Novidades · Beta v{ver}")
        pg.click("[data-a=mini]"); pg.wait_for_timeout(300)
        check(f"{tag} 6 selo no menu recolhido", pg.is_visible(".side .beta") and pg.inner_text(".side .beta").split() == ["Beta", f"v{ver}"], True)  # v2.7: menu recolhido mostra a versão
        pg.screenshot(path=f"{OUT}/e1_{tag}_6_mini.png"); pg.click("[data-a=mini]")
    sw = J("document.documentElement.scrollWidth"); vw = J("innerWidth")
    check(f"{tag} sem rolagem lateral", sw <= vw, True)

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
