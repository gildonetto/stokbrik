"""v2.38 — Produtos padrão (aba Produtos, coleção tp) ligados à compra (p.tp) e ranking "Produtos mais vendidos" em Vendas.
Uso: python tests/produtos_padrao.py   (capturas em tests/screens/pp_*.png). Dados fictícios."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from etapas_6_13 import check, prod, base, App, OUT, errors
from _nav import ir
from playwright.sync_api import sync_playwright

HOJE = "2026-11-28"
TP = {"mesa": {"id": "mesa", "nome": "Luminária de mesa", "cat": "Móveis", "cond": "Novo", "fonte": "manual", "criado": 1, "custoRef": None, "precoRef": None},
      "piso": {"id": "piso", "nome": "Luminária de piso", "cat": "Móveis", "cond": "Novo", "fonte": "manual", "criado": 1, "custoRef": None, "precoRef": None}}
V = lambda d, pr: {"data": d, "preco": pr, "plat": "Loja física", "platOutro": "", "taxas": 0, "frete": 0, "forma": "vista"}

def dados():
    p = {
        "a": prod("a", "Luminária de mesa + 2 lâmpadas", 1000, data="2026-11-01", venda=V("2026-11-11", 1400)),
        "b": prod("b", "Luminária de mesa", 900, data="2026-11-02", venda=V("2026-11-22", 1200)),
        "c": prod("c", "Luminária de piso com cúpula extra", 800, data="2026-11-03", venda=V("2026-11-05", 1500)),
        "d": prod("d", "Lâmpada avulsa", 100, cat="Acessórios", data="2026-11-04", venda=V("2026-11-06", 150)),
    }
    for k, t in (("a", "mesa"), ("b", "mesa"), ("c", "piso")): p[k]["tp"] = t
    d = base(p=p); d["tp"] = TP
    return d

def rodar(a):
    pg, t, mob = a.pg, a.tag, a.mobile
    a.carregar(dados(), HOJE); ir(pg, mob, "Vendas"); pg.wait_for_timeout(200)
    nomes = a.J("[...document.querySelectorAll('#rank .tbl tbody tr td:nth-child(2) b')].map(e=>e.innerText)") if not mob else \
        a.J("[...document.querySelectorAll('#rank .rkm b')].map(e=>e.innerText)")
    check(f"{t} ranking por quantidade (mesa 2, piso 1)", nomes, ["Luminária de mesa", "Luminária de piso"])
    check(f"{t} venda sem produto padrão avisada", "1 venda sem produto padrão fica fora do ranking" in pg.inner_text("#rank"), True)
    if not mob:
        linha = pg.inner_text("#rank .tbl tbody tr >> nth=0")
        check(f"{t} luminária de mesa: lucro 700 e 15 dias até vender", ("R$\xa0700,00" in linha, "15 dias" in linha), (True, True))
    pg.screenshot(path=f"{OUT}/pp_{t}_ranking.png", full_page=True)
    # compra nova criando o produto padrão pelo formulário
    a.nav("estoque"); pg.wait_for_timeout(100)
    pg.evaluate("window.__sb&&0"); pg.evaluate("()=>document.querySelector('[data-a=compra]').click()"); pg.wait_for_timeout(200)
    pg.select_option("#fm [name=tp]", "__novo")
    check(f"{t} campo do novo produto padrão aparece", pg.is_visible("#w_tpNovo"), True)
    pg.fill("#fm [name=tpNome]", "Abajur pequeno"); pg.locator("#fm [name=tpNome]").dispatch_event("change")
    check(f"{t} nome do item preenchido pelo produto padrão", pg.input_value("#fm [name=nome]"), "Abajur pequeno")
    pg.fill("#fm [name=acess]", "1 lâmpada")
    pg.fill("#fm [name=valor]", "700"); pg.select_option("#fm [name=plat]", index=1); pg.select_option("#fm [name=pag]", index=1)
    a.save()
    s = a.S; novo = next(x for x in s["tp"].values() if x["nome"] == "Abajur pequeno")
    item = next(x for x in s["p"].values() if x["nome"] == "Abajur pequeno")
    check(f"{t} compra ligada ao novo produto padrão", (item.get("tp"), item.get("acess")), (novo["id"], "1 lâmpada"))
    # escolher um padrão existente preenche o nome
    pg.evaluate("()=>document.querySelector('[data-a=compra]').click()"); pg.wait_for_timeout(200)
    pg.select_option("#fm [name=tp]", "piso")
    check(f"{t} escolher Luminária de piso preenche nome e categoria", (pg.input_value("#fm [name=nome]"), pg.input_value("#fm [name=cat]")), ("Luminária de piso", "Móveis"))
    a.recarregar()  # fechar() com o formulário alterado cai no confirm() nativo, que o Playwright recusa: o laço do fechar() não termina
    check(f"{t} aba Produtos na navegação", "Produtos" in pg.inner_text("#tabbar" if mob else "#nav"), True)

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mob in [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, locale="pt-BR"); pg = ctx.new_page()
        pg.on("pageerror", lambda e: errors.append("JS " + str(e)))
        rodar(App(pg, tag, mob)); ctx.close()
    b.close()
check("sem erros de JavaScript", [e for e in errors if e.startswith("JS")], [])
print("\nFALHAS:", [e for e in errors if not e.startswith("OK")] or "nenhuma")
