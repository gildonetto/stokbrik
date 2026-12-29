"""Etapa 3 (v2.5 beta): aba Pessoal e capital potencial.
Roda no computador (1440 px) e no celular (390 px), com dados fictícios no formato da v2.4.
Uso: python tests/etapa3.py"""
from playwright.sync_api import sync_playwright
from _nav import ir
import json, pathlib

URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
N = "\xa0"
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)

def prod(i, nome, valor, **kw):
    d = {"id": i, "nome": nome, "cat": "Móveis", "cond": "Novo", "acess": "", "data": "2026-11-01", "valor": valor,
         "pret": 0, "plat": "Loja física", "platOutro": "", "pag": "Pix", "obs": "", "foto": None, "desp": [], "criado": 1}
    d.update(kw); return d

DADOS = {
  "p": {
    "p1": prod("p1", "Estante de ferro", 500, pret=900, desp=[{"id": "d1", "desc": "Limpeza", "valor": 40, "data": "2026-11-02"}]),
    "p2": prod("p2", "Mesa de jantar", 1200, pret=1800),
    "v1": prod("v1", "Cômoda", 400, venda={"data": "2026-11-20", "preco": 650, "plat": "LOJA02", "platOutro": "", "taxas": 0, "frete": 20, "cli": "", "forma": "vista"}),
    "v2": prod("v2", "Banqueta", 700, venda={"data": "2026-11-21", "preco": 1000, "plat": "REDE02", "platOutro": "", "taxas": 0, "frete": 0, "cli": "c1", "forma": "fiado",
               "entrada": 200, "parc": [{"id": "x1", "valor": 400, "venc": "2026-12-21", "pago": {"data": "2026-11-25", "valor": 400}}, {"id": "x2", "valor": 400, "venc": "2027-01-21", "pago": None}]}),
  },
  "m": {"m1": {"id": "m1", "tipo": "entrada", "desc": "Capital inicial", "valor": 10000, "data": "2026-10-01"}},
  "c": {"c1": {"id": "c1", "nome": "Maria Teste", "tel": "", "criado": 1}},
  "cfg": {"loja": "Loja Teste"},
}

def run(pg, tag, mobile):
    S = lambda: pg.evaluate("window.__sb.S()")
    J = lambda js: pg.evaluate(js)
    def fechar_modal():
        if not pg.locator("#mo").is_hidden(): pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(80)
    def nav(name):
        fechar_modal(); ir(pg, mobile, name); pg.wait_for_timeout(120)
    def save(): pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(200)
    def err(): return pg.inner_text("#ferr") if pg.locator("#ferr").count() else ""
    def recarregar(): pg.reload(); pg.wait_for_timeout(400)
    def novo_bem(nome, valor):
        nav("Pessoal"); pg.click("main [data-a=bemNovo] >> nth=0"); pg.wait_for_timeout(100)
        pg.fill("#fm [name=nome]", nome); pg.fill("#fm [name=valor]", valor); save()
    def editar_bem(nome):
        nav("Pessoal"); bid = next(k for k, v in S()["b"].items() if v["nome"] == nome)
        pg.click(f"#bens .li[data-id='{bid}'] .tx"); pg.wait_for_timeout(120); return bid
    totais = lambda: J("""({caixa:window.__sb.caixa().saldo, capital:window.__sb.capital(),
        estoque:Object.values(window.__sb.S().p).filter(p=>!p.venda).length,
        lucro:window.__sb.stats(Object.values(window.__sb.S().p).filter(p=>p.venda)).lucro,
        movs:window.__sb.movs().length, aReceber:window.__sb.abertas().reduce((s,x)=>s+x.pc.valor,0)})""")
    financeiro = lambda: json.dumps({k: S()[k] for k in ("p", "m", "c")}, sort_keys=True)
    cap = lambda: J("window.__sb.capPot()")

    pg.goto(URL); pg.evaluate("d=>localStorage.setItem('stokbrik_v1',JSON.stringify(d))", DADOS); recarregar()
    check(f"{tag} dados v2.4: bens vazio", S().get("b"), {})
    t0, f0 = totais(), financeiro()
    check(f"{tag} totais iniciais", (t0["caixa"], t0["capital"], t0["estoque"], t0["lucro"]), (10000 - (500 + 40 + 1200 + 400 + 700) + 630 + 200 + 400, 1740, 2, 230 + 300))
    nav("Pessoal")
    check(f"{tag} aba Pessoal vazia", pg.is_visible("text=Nenhum bem pessoal"), True)
    if mobile: check(f"{tag} barra inferior = 5 abas fixas, todas visíveis", (pg.locator("#tabbar button").count(), all(b.is_visible() for b in pg.locator("#tabbar button").all())), (5, True))

    # 1. aquário 4.000 + relógio 800
    novo_bem("Aquário", "4.000"); check(f"{tag} 1 toast", pg.inner_text("#toast"), "Bem pessoal cadastrado")
    novo_bem("Relógio", "800")
    check(f"{tag} 1 capital potencial 4.800", (cap(), pg.inner_text("#capPot")), (4800, f"R${N}4.800,00"))
    check(f"{tag} 1 caixa, estoque e lucro iguais", totais(), t0)
    check(f"{tag} 1 dados financeiros intactos", financeiro(), f0)
    pg.screenshot(path=f"{OUT}/e3_{tag}_1_pessoal.png", full_page=True)
    nav("Visão geral")
    kp = pg.inner_text("#geralPot")
    check(f"{tag} 1 visão geral: capital potencial separado", ("Capital potencial" in kp, f"R${N}4.800,00" in kp), (True, True))
    check(f"{tag} 1 visão geral: caixa não soma bens", f"R${N}{t0['caixa']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") in pg.inner_text("#kCaixa"), True)  # v2.24: caixa saiu do 1º bloco de indicadores; lido pelo id
    pg.screenshot(path=f"{OUT}/e3_{tag}_1_geral.png", full_page=True)
    nav("Estoque")
    check(f"{tag} 1 estoque comercial não conta bens", pg.inner_text(".ph p").startswith(("2 itens disponíveis", "2 disponíveis")), True)

    # 2. relógio → 650, recarregar
    editar_bem("Relógio")
    check(f"{tag} 2 edição abre com valor", pg.input_value("#fm [name=valor]"), "800,00")
    pg.fill("#fm [name=valor]", "650"); save()
    check(f"{tag} 2 capital potencial 4.650", (cap(), pg.inner_text("#capPot")), (4650, f"R${N}4.650,00"))
    recarregar(); nav("Pessoal")
    check(f"{tag} 2 após recarregar: 4.650", (cap(), pg.inner_text("#capPot")), (4650, f"R${N}4.650,00"))
    check(f"{tag} 2 reavaliação marcada", "Reavaliado em" in pg.inner_text("#bens"), True)
    check(f"{tag} 2 totais iguais", totais(), t0)

    # 3. remover relógio
    bid = next(k for k, v in S()["b"].items() if v["nome"] == "Relógio")
    pg.click(f"#bens [data-a=bemDel][data-id='{bid}']"); pg.click("#okc"); pg.wait_for_timeout(200)
    check(f"{tag} 3 total volta a 4.000", (cap(), pg.inner_text("#capPot")), (4000, f"R${N}4.000,00"))
    check(f"{tag} 3 nenhum lançamento financeiro criado", (totais(), financeiro()), (t0, f0))
    nav("Caixa")
    check(f"{tag} 3 caixa sem menção a bens", any(w in pg.inner_text("#view") for w in ("Aquário", "Relógio")), False)

    # 4. mesmo nome de um produto do estoque
    p1 = json.dumps(S()["p"]["p1"], sort_keys=True)
    novo_bem("Estante de ferro", "1500")
    editar_bem("Estante de ferro"); pg.fill("#fm [name=nome]", "Estante de ferro (minha)"); pg.fill("#fm [name=valor]", "1.400"); save()
    check(f"{tag} 4 produto comercial intacto", json.dumps(S()["p"]["p1"], sort_keys=True), p1)
    check(f"{tag} 4 bem editado", sorted((v["nome"], v["valor"]) for v in S()["b"].values()), [("Aquário", 4000), ("Estante de ferro (minha)", 1400)])
    nav("Estoque"); pg.fill("#q", "Estante"); pg.wait_for_timeout(100)
    sel = ".plist .prow" if mobile else ".tblw tbody tr"
    check(f"{tag} 4 estoque mostra só o produto", (pg.locator(sel).count(), "1.400" in pg.inner_text("#lista")), (1, False))
    check(f"{tag} 4 totais iguais", totais(), t0)

    # 5. validações e centavos
    nav("Pessoal"); pg.click("main [data-a=bemNovo] >> nth=0"); pg.wait_for_timeout(100)
    pg.fill("#fm [name=nome]", "   "); pg.fill("#fm [name=valor]", "100"); save()
    check(f"{tag} 5 nome em branco recusado", err(), "Informe o nome do bem.")
    pg.fill("#fm [name=nome]", "Bicicleta"); pg.fill("#fm [name=valor]", "-100"); save()
    check(f"{tag} 5 valor negativo recusado", err(), "O valor estimado não pode ser negativo.")
    pg.fill("#fm [name=valor]", "0"); save()
    check(f"{tag} 5 valor zero recusado", err(), "Informe o valor estimado.")
    check(f"{tag} 5 nada salvo com erro", len(S()["b"]), 2)
    pg.fill("#fm [name=valor]", "R$ 1.250,50"); save()
    bic = next(v for v in S()["b"].values() if v["nome"] == "Bicicleta")
    check(f"{tag} 5 armazenado 1250.5", bic["valor"], 1250.5)
    check(f"{tag} 5 exibido R$ 1.250,50", (f"R${N}1.250,50" in pg.inner_text("#bens"), pg.is_visible(f"#bens >> text=R${N}1.250,50")), (True, True))
    check(f"{tag} 5 capital 4.000 + 1.400 + 1.250,50", (cap(), pg.inner_text("#capPot")), (6650.5, f"R${N}6.650,50"))
    recarregar(); editar_bem("Bicicleta")
    check(f"{tag} 5 reabre como 1.250,50", pg.input_value("#fm [name=valor]"), "1.250,50")
    pg.screenshot(path=f"{OUT}/e3_{tag}_5_form.png")
    fechar_modal(); pg.screenshot(path=f"{OUT}/e3_{tag}_5_lista.png", full_page=True)
    check(f"{tag} 5 totais iguais no fim", (totais(), financeiro()), (t0, f0))

    ver = J("window.__sb.VERSAO")
    if mobile: pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)  # v2.35: no celular a versão fica no rodapé de "Mais"
    check(f"{tag} selo Beta v{ver} = notas", (pg.get_attribute("#mo .beta" if mobile else ".side .beta", "aria-label"), J("document.createElement('div')") is not None), (f"Beta v{ver} · ver novidades", True))
    pg.click("#mo .beta" if mobile else ".side .beta"); pg.wait_for_timeout(120)
    check(f"{tag} notas começam pela versão atual", pg.inner_text("#notaAtual").startswith(f"Beta v{ver} ·"), True)
    fechar_modal(); nav("Pessoal")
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
