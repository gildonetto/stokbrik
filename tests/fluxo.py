from playwright.sync_api import sync_playwright
from _nav import clicar_compra
from _nav import ir, filtro_plat
import pathlib
URL = (pathlib.Path(__file__).resolve().parent.parent / "index.html").as_uri()
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)
N = "\xa0"

def fluxo(pg, tag, mobile):
    S = lambda: pg.evaluate("window.__sb.S()")
    J = lambda js: pg.evaluate(js)
    pg.goto(URL); pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/s_{tag}_00_vazio.png", full_page=True)
    # estoque vazio mostra Registrar primeira compra
    ir(pg, mobile, "Estoque")
    check(f"{tag} vazio: botão primeira compra", pg.is_visible("text=Registrar primeira compra"), True)
    # caixa inicial
    ir(pg, mobile, "Caixa")
    pg.locator("button:visible:has-text(\"Lançar entrada\"), button:visible:has-text(\"Nova entrada\")").first.click()
    pg.fill("#fm [name=desc]", "Capital inicial"); pg.fill("#fm [name=valor]", "5.000"); pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(150)
    # 1 registrar compra
    ir(pg, mobile, "Visão geral")
    clicar_compra(pg, "Registrar compra")
    pg.fill("#fm [name=nome]", "Cadeira de madeira maciça"); pg.fill("#fm [name=valor]", "3550")
    pg.fill("#fm [name=data]", ""); pg.type("#fm [name=data]", "20112026")
    check(f"{tag} máscara data", pg.input_value("#fm [name=data]"), "20/11/2026")
    pg.select_option("#fm [name=plat]", "Loja física"); pg.select_option("#fm [name=pag]", "Pix")
    pg.fill("#fm [name=pret]", "4.000,00")
    pg.screenshot(path=f"{OUT}/s_{tag}_01_compra.png")
    pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(200)
    check(f"{tag} toast compra", pg.inner_text("#toast"), "Compra registrada")
    pid = list(S()["p"].keys())[0]
    check(f"{tag} data ISO", S()["p"][pid]["data"], "2026-11-20")
    # outro produto para busca
    clicar_compra(pg, "Registrar compra")
    pg.fill("#fm [name=nome]", "Banqueta alta giratória"); pg.fill("#fm [name=valor]", "1200"); pg.select_option("#fm [name=plat]", "Redes sociais"); pg.select_option("#fm [name=pag]", "Dinheiro"); pg.select_option("#fm [name=cat]", "Móveis")
    pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(200)
    # 2 localizar no estoque
    pg.fill("#q", "cadeira"); pg.wait_for_timeout(100)
    sel = ".plist .prow" if mobile else ".tblw tbody tr"
    check(f"{tag} busca encontra 1", pg.locator(sel).count(), 1)
    pg.fill("#q", ""); filtro_plat(pg, mobile, "Redes sociais"); pg.wait_for_timeout(100)
    check(f"{tag} filtro canal", pg.locator(sel).count(), 1)
    filtro_plat(pg, mobile, ""); pg.fill("#q", "cadeira")
    pg.screenshot(path=f"{OUT}/s_{tag}_02_estoque.png", full_page=True)
    # ficha
    pg.click(sel + " >> nth=0" if mobile else ".tblw tbody tr .pn"); pg.wait_for_timeout(150)
    pg.screenshot(path=f"{OUT}/s_{tag}_03_ficha.png")
    pg.click("#mo .mf >> text=Registrar venda"); pg.wait_for_timeout(150)
    check(f"{tag} venda pré-preenchida", pg.input_value("#fm [name=preco]"), "4.000,00")
    pg.select_option("#fm [name=plat]", "Redes sociais"); pg.wait_for_timeout(80)
    pg.screenshot(path=f"{OUT}/s_{tag}_04_venda.png")
    pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(200)
    check(f"{tag} toast venda", pg.inner_text("#toast").startswith("Venda registrada"), True)
    r = J(f"window.__sb.res(window.__sb.S().p['{pid}'])")
    check(f"{tag} lucro 450", r["lucro"], 450); check(f"{tag} margem", round(r["margem"],2), 11.25)
    # sai dos disponíveis
    pg.fill("#q", ""); pg.wait_for_timeout(100)
    check(f"{tag} disponíveis agora 1", pg.locator(sel).count(), 1)
    check(f"{tag} capital", J("window.__sb.capital()"), 1200)
    check(f"{tag} caixa", J("window.__sb.caixa().saldo"), 5000-3550-1200+4000)
    # 4 consultar lucro
    ir(pg, mobile, "Vendas"); pg.wait_for_timeout(200)
    txt = pg.inner_text("#view")
    check(f"{tag} vendas mostra lucro", f"R${N}450,00" in txt, True)
    pg.screenshot(path=f"{OUT}/s_{tag}_05_vendas.png", full_page=True)
    ir(pg, mobile, "Visão geral"); pg.wait_for_timeout(200)
    txt = pg.inner_text("#view")
    check(f"{tag} visão geral lucro realizado", f"R${N}450,00" in txt, True)
    pg.screenshot(path=f"{OUT}/s_{tag}_06_geral.png", full_page=True)
    # desfazer
    ir(pg, mobile, "Vendas")
    if mobile:
        pg.click(".cards .mc >> nth=0"); pg.click("#mo .mf >> text=Desfazer venda")
    else:
        pg.click("button[data-a=desfazer]")
    pg.click("#okc"); pg.wait_for_timeout(150)
    check(f"{tag} desfeito capital", J("window.__sb.capital()"), 4750)
    check(f"{tag} desfeito caixa", J("window.__sb.caixa().saldo"), 250)
    sw = J("document.documentElement.scrollWidth"); vw = J("innerWidth")
    check(f"{tag} sem rolagem lateral", sw <= vw, True)

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mob in [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=1 if not mob else 2)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
        fluxo(pg, tag, mob)
        if not mob:
            pg.click("[data-a=mini]"); pg.wait_for_timeout(300); pg.screenshot(path=f"{OUT}/s_desk_07_mini.png")
            pg.click("[data-a=notas]"); pg.wait_for_timeout(100); pg.screenshot(path=f"{OUT}/s_desk_08_notas.png")
        ctx.close()
    b.close()
print("\nFALHAS:", errors or "nenhuma")
