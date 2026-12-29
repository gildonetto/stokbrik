"""Etapa 5 (v2.7 beta): indicação "Beta vX.Y" junto à versão atual.
Testa a versão real e cópias temporárias do app com versão e status alterados
(o index.html do projeto não é modificado). Computador, celular 390 px e tela estreita 320 px.
Uso: python tests/etapa5.py"""
from playwright.sync_api import sync_playwright
import pathlib, re, shutil, tempfile

RAIZ = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
SRC = (RAIZ / "index.html").read_text(encoding="utf-8")
LINHA = re.compile(r"const VERSAO='([^']*)',BETA=(true|false);")
REAL_VER, REAL_BETA = LINHA.search(SRC).groups()
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)

TMP = pathlib.Path(tempfile.mkdtemp(prefix="stokbrik-versao-"))
for img in ("logo.png", "sbk.png", "icon.png"): shutil.copy(RAIZ / img, TMP / img)
def variante(nome, ver, beta):
    f = TMP / f"{nome}.html"
    f.write_text(LINHA.sub(f"const VERSAO='{ver}',BETA={beta};", SRC, count=1), encoding="utf-8")
    return f.as_uri()

def norm(t): return " ".join(t.split())

def textos(pg, mobile):
    if mobile: pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)  # v2.35: versão no rodapé de "Mais"
    badge = "#mo .beta" if mobile else ".side .beta"
    d = {"selo": norm(pg.inner_text(badge)).replace("StokBriK · ", ""), "aria": pg.get_attribute(badge, "aria-label")}
    pg.click(badge); pg.wait_for_timeout(120)
    d["titulo"] = norm(pg.inner_text("#mo .mh h2")); d["nota"] = norm(pg.inner_text("#notaAtual")).split(" · ")[0]
    pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(80)
    if mobile:
        pg.click(".mtop [data-a=menuM]"); pg.wait_for_timeout(120)
        d["menu"] = norm(pg.inner_text("#mo [data-a=notas]")); pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(80)
    else:
        d["menu"] = norm(pg.inner_text(".sfoot [data-a=notas]"))
    return d

def esperado(ver, beta):
    num = ver[1:] if ver.lower().startswith("v") else ver
    lbl = ("Beta " if beta == "true" else "") + "v" + num
    return {"selo": lbl, "aria": lbl + " · ver novidades", "titulo": "Novidades · " + lbl, "nota": lbl, "menu": "Novidades · " + lbl}

def layout(pg, tag, mobile):
    """selo inteiro, dentro da tela, sem cobrir botões vizinhos"""
    if mobile:  # v2.35: o selo saiu do cabeçalho; no celular ele vive no rodapé do sheet "Mais" (coberto em textos())
        pg.click('#tabbar button:has-text("Mais")'); pg.wait_for_timeout(150)
        el = pg.locator("#mo .beta.mver"); bb = el.bounding_box(); vw = pg.evaluate("innerWidth")
        check(f"{tag} layout: versão no rodapé de Mais cabe na tela", bb["x"] >= 0 and bb["x"] + bb["width"] <= vw and el.evaluate("e=>e.scrollWidth<=e.clientWidth+1"), True)
        pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(80); return
    badge = ".side .beta"
    bb = pg.locator(badge).bounding_box()
    vw = pg.evaluate("innerWidth")
    inteiro = pg.evaluate(f"(()=>{{const e=document.querySelector('{badge}');return e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1}})()")
    check(f"{tag} layout: selo inteiro, sem corte", inteiro, True)
    check(f"{tag} layout: selo dentro da tela", bb["x"] >= 0 and bb["x"] + bb["width"] <= vw, True)
    # v2.27: no celular o botão do selo tem 44 px de área de toque; o que se vê é a pílula interna (.bb), que continua discreta
    alvo = ".mtop .beta .bb" if pg.locator(".mtop .beta .bb").count() else ".mtop .beta .bv"  # sem Beta, só o texto da versão
    vis = pg.locator(alvo).bounding_box() if mobile else bb
    check(f"{tag} layout: selo discreto (altura visível < 40 px)", vis["height"] < 40, True)
    viz = ".mtop [data-a=menuM]" if mobile else ".side [data-a=mini]"
    vb = pg.locator(viz).bounding_box()
    sobrepoe = not (bb["x"] + bb["width"] <= vb["x"] or vb["x"] + vb["width"] <= bb["x"] or bb["y"] + bb["height"] <= vb["y"] or vb["y"] + vb["height"] <= bb["y"])
    check(f"{tag} layout: não cobre o botão vizinho", sobrepoe, False)
    alvo = pg.evaluate(f"(()=>{{const r=document.querySelector('{viz}').getBoundingClientRect();const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!e.closest('{viz}')}})()")
    check(f"{tag} layout: botão vizinho clicável", alvo, True)
    nav = "#tabbar" if mobile else "#nav"
    check(f"{tag} layout: navegação intacta", pg.locator(f"{nav} button").count(), 5 if mobile else pg.evaluate("document.querySelectorAll('#nav button').length"))
    check(f"{tag} layout: sem rolagem lateral", pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), True)

with sync_playwright() as p:
    b = p.chromium.launch()
    telas = [("desk", {"width": 1440, "height": 900}, False), ("mob", {"width": 390, "height": 844}, True), ("m320", {"width": 320, "height": 640}, True)]
    for tag, vp, mob in telas:
        ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=2 if mob else 1)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
        # versão real do projeto
        pg.goto((RAIZ / "index.html").as_uri()); pg.wait_for_timeout(300)
        t = textos(pg, mob)
        check(f"{tag} real: textos = versão do projeto ({REAL_VER})", t, esperado(REAL_VER, REAL_BETA))
        check(f"{tag} real: beta ativo", REAL_BETA, "true")
        check(f"{tag} real: um único 'v'", t["selo"].count("v"), 1)
        layout(pg, tag, mob)
        pg.screenshot(path=f"{OUT}/e5_{tag}_real.png")
        if not mob:
            pg.click("[data-a=mini]"); pg.wait_for_timeout(300)
            check(f"{tag} recolhido: Beta + versão", pg.inner_text(".side .beta").split(), ["Beta", "v" + REAL_VER])
            check(f"{tag} recolhido: selo inteiro", pg.evaluate("(()=>{const e=document.querySelector('.side .beta');const r=e.getBoundingClientRect();return e.scrollWidth<=e.clientWidth+1&&r.right<=76})()"), True)
            pg.screenshot(path=f"{OUT}/e5_{tag}_mini.png", clip={"x": 0, "y": 0, "width": 240, "height": 200})
            pg.click("[data-a=mini]"); pg.wait_for_timeout(300)
        # simulações (cópias temporárias)
        for nome, ver, beta in [("v241", "2.4.1", "true"), ("v3", "3.0", "true"), ("comv", "v2.4.1", "true"), ("semBeta", REAL_VER, "false"), ("semBeta241", "2.4.1", "false")]:
            pg.goto(variante(nome, ver, beta)); pg.wait_for_timeout(300)
            t = textos(pg, mob)
            check(f"{tag} simulado {ver} beta={beta}", t, esperado(ver, beta))
            check(f"{tag} simulado {ver} beta={beta}: um único 'v'", t["selo"].count("v"), 1)
            if beta == "false": check(f"{tag} simulado sem beta: nenhum 'Beta'", any("Beta" in x for x in t.values()), False)
            layout(pg, f"{tag} [{nome}]", mob)
            if nome in ("v241", "semBeta"): pg.screenshot(path=f"{OUT}/e5_{tag}_{nome}.png", clip={"x": 0, "y": 0, "width": vp["width"], "height": 120})
        ctx.close()
    b.close()
shutil.rmtree(TMP, ignore_errors=True)
check("index.html do projeto continua com beta ativo", LINHA.search((RAIZ / "index.html").read_text(encoding="utf-8")).group(2), "true")
print("\nFALHAS:", errors or "nenhuma")
raise SystemExit(1 if errors else 0)
