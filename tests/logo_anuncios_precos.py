"""v2.26 — Logo no tema escuro, Anúncios sem Modelos e catálogo de Produtos. Uma função por etapa:
   python tests/logo_anuncios_precos.py 1      -> etapa 1 (logo)
   python tests/logo_anuncios_precos.py 2 3    -> etapas escolhidas;  sem argumentos -> todas
Dados fictícios; capturas em tests/screens/lap_*.png"""
import json, pathlib, shutil, struct, sys, tempfile, zlib
from _nav import an_del
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import etapas_6_13 as E
from etapas_6_13 import check, prod, base, App, OUT, errors, CLI
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HOJE = "2026-11-28"
ETAPAS = [int(x) for x in sys.argv[1:] if x.isdigit()] or [1, 2, 3]

def png_rgba(dados):
    """Decodifica um PNG RGBA/RGB de 8 bits (capturas do Playwright) -> (largura, altura, pixels[(r,g,b,a)])."""
    assert dados[:8] == b"\x89PNG\r\n\x1a\n"; i = 8; idat = b""
    while i < len(dados):
        n, tipo = struct.unpack(">I4s", dados[i:i + 8]); corpo = dados[i + 8:i + 8 + n]; i += 12 + n
        if tipo == b"IHDR": w, h, prof, cor = struct.unpack(">IIBB", corpo[:10])
        elif tipo == b"IDAT": idat += corpo
    assert prof == 8 and cor in (2, 6); bpp = 4 if cor == 6 else 3
    raw = zlib.decompress(idat); passo = w * bpp; ant = bytearray(passo); px = []; p = 0
    for _ in range(h):
        f = raw[p]; lin = bytearray(raw[p + 1:p + 1 + passo]); p += 1 + passo
        for x in range(passo):
            a = lin[x - bpp] if x >= bpp else 0; b = ant[x]; c = ant[x - bpp] if x >= bpp else 0
            if f == 1: lin[x] = (lin[x] + a) & 255
            elif f == 2: lin[x] = (lin[x] + b) & 255
            elif f == 3: lin[x] = (lin[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                lin[x] = (lin[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        px += [tuple(lin[x:x + bpp]) + ((255,) if bpp == 3 else ()) for x in range(0, passo, bpp)]; ant = lin
    return w, h, px

def cores_logo(pg, sel):
    """Classifica os pixels renderizados da logo: fundo (cor da barra), escuro (preto do texto), claro (texto em gelo), vermelho."""
    w, h, px = png_rgba(pg.locator(sel).screenshot())
    fundo = px[0][:3]; n = {"fundo": 0, "preto": 0, "claro": 0, "vermelho": 0}
    for r, g, b, _ in px:
        if max(abs(r - fundo[0]), abs(g - fundo[1]), abs(b - fundo[2])) < 12: n["fundo"] += 1
        elif r - g > 60: n["vermelho"] += 1
        elif max(r, g, b) < min(fundo) - 10 and max(r, g, b) < 70: n["preto"] += 1  # mais escuro que a barra (bordas suaves misturam com o fundo e ficam acima dele)
        elif r > 200 and g > 200 and b > 200: n["claro"] += 1
    cantos = [px[0][:3], px[w - 1][:3], px[(h - 1) * w][:3], px[-1][:3]]
    return n, fundo, cantos

def dados():
    return base(c=CLI, p={"x": prod("x", "Luminária de mesa articulada", 1200, pret=1800)})

def etapa1(a):
    pg, t = a.pg, a.tag
    a.carregar(dados(), HOJE); a.nav("inicio" if a.mobile else "geral")  # v2.35: no celular a logo fica no cabeçalho do Início
    logos = [s for s in (".brand .lg", ".brand .sm", ".mtop img") if pg.is_visible(s)]  # 1024 px mostra só o monograma
    check(f"{t} E1 logos visíveis nesta largura", len(logos) >= 1, True)
    for i in range(3):  # alterna várias vezes
        for alvo in ("escuro", "claro"):
            if a.J("document.documentElement.dataset.tema") != alvo: (pg.click("#temaBtn") if not a.mobile else pg.evaluate("document.querySelector('.mtop [data-a=tema]').click()")); pg.wait_for_timeout(150)
            for sel in logos:
                cont = a.J(f"getComputedStyle(document.querySelector('{sel}')).content")
                fundo_css = a.J(f"getComputedStyle(document.querySelector('{sel}')).backgroundColor")
                n, fundo, cantos = cores_logo(pg, sel)
                barra = a.J(f"getComputedStyle(document.querySelector('{sel}').closest('.side,.mtop')).backgroundColor")
                if i == 0 or i == 2:
                    arq = "sbk" if sel.endswith(".sm") else "logo"
                    if alvo == "escuro" or sel.startswith(".brand"):  # v2.37: a lateral é bordô nos dois temas, então usa a versão clara da logo também no tema claro
                        check(f"{t} E1 [{i}] {alvo} {sel}: versão escura, sem fundo/plaquinha", (f"{arq}-escuro.png" in cont, fundo_css), (True, "rgba(0, 0, 0, 0)"))
                        check(f"{t} E1 [{i}] escuro {sel}: texto em gelo, B em vermelho claro, nada preto", (n["claro"] > 100, n["vermelho"] > 50, n["preto"]), (True, True, 0))
                    else:
                        check(f"{t} E1 [{i}] claro {sel}: logo original intacta", ("-escuro" not in cont, a.J(f"document.querySelector('{sel}').getAttribute('src')"), fundo_css), (True, f"{arq}.png", "rgba(0, 0, 0, 0)"))
                        check(f"{t} E1 [{i}] claro {sel}: texto preto e B vermelho", (n["preto"] > 100, n["vermelho"] > 50), (True, True))
                    check(f"{t} E1 [{i}] {alvo} {sel}: cantos com a cor da barra (sem retângulo)", len(set(cantos)) == 1, True)
                    pg.locator(sel).screenshot(path=f"{OUT}/lap_e1_{t}_{alvo}_{sel.replace(' ', '').replace('.', '_')}.png")
    if not a.mobile and a.J("innerWidth>1100"):  # menu recolhido manualmente: monograma SBK (em 861–1100 px ele já aparece sozinho)
        pg.click("[data-a=mini]"); pg.wait_for_timeout(300)
        for alvo in ("escuro", "claro"):
            if a.J("document.documentElement.dataset.tema") != alvo: pg.click("#temaBtn"); pg.wait_for_timeout(150)
            cont = a.J("getComputedStyle(document.querySelector('.brand .sm')).content"); n, _, cantos = cores_logo(pg, ".brand .sm")
            esperado = ("sbk-escuro.png" in cont, n["preto"] == 0, n["claro"] > 100)  # v2.37: lateral bordô nos dois temas
            check(f"{t} E1 {alvo} monograma SBK (menu recolhido)", esperado, (True, True, True))
            pg.locator(".brand .sm").screenshot(path=f"{OUT}/lap_e1_{t}_{alvo}_monograma.png")
        pg.click("[data-a=mini]"); pg.wait_for_timeout(200)
    nit = a.J("(()=>{const i=document.querySelector('.brand .lg, .mtop img');return [i.naturalWidth, Math.round(i.getBoundingClientRect().height)]})()")
    check(f"{t} E1 nitidez: arquivo em alta resolução para a altura exibida", nit[0] >= 3 * nit[1], True)

def arquivos_logo():
    """As versões escuras têm a mesma forma da original: mesmo tamanho e mesmos pixels transparentes."""
    for o, e in (("logo.png", "logo-escuro.png"), ("sbk.png", "sbk-escuro.png")):
        w1, h1, p1 = png_rgba((RAIZ / o).read_bytes()); w2, h2, p2 = png_rgba((RAIZ / e).read_bytes())
        mesma_forma = (w1, h1) == (w2, h2) and all((x[3] == 0) == (y[3] == 0) and x[3] == y[3] for x, y in zip(p1, p2))
        pretos = sum(1 for r, g, b, al in p2 if al > 20 and r < 70 and g < 70 and b < 70)
        check(f"E1 {e}: mesmas dimensões e mesma transparência (alfa) que {o}, sem preto", (mesma_forma, pretos, p2[0][3]), (True, 0, 0))

def reinicio(p):
    """Reinicia o app (mesmo perfil de teste) no escuro e confere a logo já na abertura."""
    perfil = tempfile.mkdtemp(prefix="sbk-logo-")
    try:
        ctx = p.chromium.launch_persistent_context(perfil, viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); pg.goto(E.URL); pg.wait_for_timeout(300)
        if pg.evaluate("document.documentElement.dataset.tema") != "escuro": pg.click("#temaBtn"); pg.wait_for_timeout(150)
        ctx.close()
        ctx = p.chromium.launch_persistent_context(perfil, viewport={"width": 1440, "height": 900}); pg = ctx.new_page(); pg.goto(E.URL); pg.wait_for_timeout(400)
        n, _, cantos = cores_logo(pg, ".brand .lg")
        check("E1 reiniciado no escuro: logo escura já na abertura, sem fundo", (pg.evaluate("document.documentElement.dataset.tema"), "logo-escuro.png" in pg.evaluate("getComputedStyle(document.querySelector('.brand .lg')).content"), n["preto"], len(set(cantos))), ("escuro", True, 0, 1))
        ctx.close()
    finally: shutil.rmtree(perfil, ignore_errors=True)

FOTO = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAALCAABAAEBAREA/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAD8AKp//2Q=="
def com_modelos():
    d = base(p={"x": prod("x", "Luminária de mesa", 900)},
             md={"m1": {"id": "m1", "nome": "Modelo Luminária", "titulo": "Luminária de mesa 40 cm revisada", "desc": "Com 1 lâmpada.", "preco": 1800, "fotos": [FOTO, FOTO], "criado": 1, "mod": 1},
                 "m2": {"id": "m2", "nome": "Modelo Poltrona", "titulo": "", "desc": "", "preco": 0, "fotos": [], "criado": 2}},
             an={"a1": {"id": "a1", "titulo": "Luminária anunciada", "desc": "", "preco": 1750, "fotos": [FOTO], "criado": 3, "mod": 3, "modelo": "m1", "modeloNome": "Modelo Luminária", "pid": "x"}})
    return d

def etapa2(a):
    pg, t = a.pg, a.tag
    a.carregar(com_modelos(), HOJE); pg.wait_for_timeout(500)
    S = a.S
    check(f"{t} E2 modelos viraram anúncios (2 novos + 1 existente)", sorted(S["an"]), ["a1", "md_m1", "md_m2"])
    m = S["an"]["md_m1"]
    check(f"{t} E2 anúncio migrado com título, texto, valor e fotos do modelo", (m["titulo"], m["desc"], m["preco"], len(m["fotos"]), m["exModelo"]), ("Luminária de mesa 40 cm revisada", "Com 1 lâmpada.", 1800, 2, "Modelo Luminária"))
    check(f"{t} E2 modelo sem título usa o nome", S["an"]["md_m2"]["titulo"], "Modelo Poltrona")
    check(f"{t} E2 registros de Modelos preservados (só marcados)", (sorted(S["md"]), S["md"]["m1"]["migrado"], S["md"]["m1"]["preco"], len(S["md"]["m1"]["fotos"])), (["m1", "m2"], "md_m1", 1800, 2))
    check(f"{t} E2 anúncio antigo intacto", (S["an"]["a1"]["preco"], S["an"]["a1"]["pid"], S["an"]["a1"]["modelo"]), (1750, "x", "m1"))
    check(f"{t} E2 aviso único da migração", "2 modelos agora estão em Anúncios" in pg.inner_text("#toast"), True)
    a.nav("anuncios")
    txt = pg.inner_text("#anuncios")
    check(f"{t} E2 lista única com os 3 anúncios", pg.locator("#anuncios .li").count(), 3)
    if not a.mobile: check(f"{t} E2 origem de cada anúncio indicada", ("Veio de Modelos: Modelo Luminária" in txt, "Criado do modelo Modelo Luminária" in txt), (True, True))  # v2.35: o cartão do celular não mostra a origem
    check(f"{t} E2 nenhum resto de Modelos (abas, botões, seção)", pg.locator("#view .tabs, [data-a=anTab], [data-a=mdNovo], [data-a=mdUsar], #modelos").count(), 0)
    if a.mobile: check(f"{t} E2 ação Novo anúncio no cabeçalho (sem botão flutuante)", (pg.locator("main .ph [data-a=anNovo]").count() >= 1, pg.is_visible("#fab")), (True, False))
    pg.screenshot(path=f"{OUT}/lap_e2_{t}_anuncios.png", full_page=True)
    a.recarregar(); pg.wait_for_timeout(500)
    check(f"{t} E2 recarregar não duplica nem repete o aviso", (sorted(a.S["an"]), "modelos agora" in pg.inner_text("#toast")), (["a1", "md_m1", "md_m2"], False))
    a.nav("anuncios"); an_del(pg, a.mobile, 'md_m2'); pg.click("#okc"); pg.wait_for_timeout(200); a.recarregar()
    check(f"{t} E2 anúncio migrado excluído não volta ao recarregar", (sorted(a.S["an"]), "m2" in a.S["md"]), (["a1", "md_m1"], True))
    # restaurar backup antigo (com Modelos, sem migração) -> migra ao restaurar, sem duplicar
    bk = pathlib.Path(tempfile.gettempdir()) / f"stokbrik-backup-teste-modelos-{t}.json"
    bk.write_text(json.dumps({"app": "StokBriK", "versao": "2.25.0", **com_modelos()}), encoding="utf-8")
    pg.set_input_files("#impFile", str(bk)); pg.wait_for_timeout(200); pg.click("#okc"); pg.wait_for_timeout(400)
    check(f"{t} E2 backup antigo com Modelos: migrado ao restaurar", (sorted(a.S["an"]), sorted(a.S["md"]), a.S["md"]["m2"].get("migrado")), (["a1", "md_m1", "md_m2"], ["m1", "m2"], "md_m2"))
    bk.unlink()
    a.nav("anuncios"); check(f"{t} E2 sem rolagem lateral", a.J("document.documentElement.scrollWidth<=innerWidth"), True)

# auditoria de contraste reaproveitada de tests/tema.py (mesma regra WCAG), sem executar aquele arquivo
_src = (pathlib.Path(__file__).resolve().parent / "tema.py").read_text(encoding="utf-8")
AUDIT = _src.split('AUDIT = """', 1)[1].split('"""', 1)[0].replace("\\\\", "\\")
R = E.R
LINHAS = """()=>[...document.querySelectorAll('#tpTab tbody tr')].map(tr=>[...tr.children].slice(0,6).map(td=>td.innerText.replace(/[ \\t\\n]+/g,' ').trim()))"""  # mantém o espaço sem quebra do R$

def tp_dados():
    x = lambda i, nome, cat, custo, preco, n, **kw: {"id": i, "nome": nome, "cat": cat, "marca": "", "variacao": "", "cond": "Novo", "obs": "", "custoRef": custo, "precoRef": preco,
                                                     "precosEm": "2026-11-20", "fonte": "manual", "criado": n, **kw}
    tp = {"cad": x("cad", "Cadeira de madeira", "Móveis", 200, 400, 1, marca="Linha Clássica", variacao="45 cm"),
          "ban": x("ban", "Banqueta alta", "Móveis", 100, 150, 2, variacao="assento estofado", cond="Mostruário"),
          "esp": x("esp", "Espelho redondo", "Decoração", 300, 270, 3, variacao="60 cm"),
          "rel": x("rel", "Relógio de parede", "Outros", None, 90, 4)}
    return base(p={"x": prod("x", "Luminária de mesa", 900)}, tp=tp)

def etapa3_calculos(a):
    """Mesma função de cálculo usada em toda a tela: casos-limite, divisão por zero, negativos e arredondamento."""
    t = a.tag; a.carregar(base(), HOJE)
    c = lambda **k: a.J("x=>{const r=window.__sb.tpCalc(x);return [r.ok,r.lucro,r.markup===null?null:Math.round(r.markup*1e6)/1e6,r.margem===null?null:Math.round(r.margem*1e6)/1e6,r.faixa&&r.faixa.k]}", k)
    check(f"{t} E3 exemplo: lucro 80, markup 80%, margem 44,44%, verde", c(custoRef=100, precoRef=180), [True, 80, 80, 44.444444, "verde"])
    check(f"{t} E3 markup 50%: amarelo", c(custoRef=100, precoRef=150)[4], "amarelo")
    check(f"{t} E3 markup exatamente 40%: amarelo (limite inclusivo)", c(custoRef=100, precoRef=140)[4], "amarelo")
    check(f"{t} E3 markup 79,99%: amarelo; 80%: verde", (c(custoRef=10000, precoRef=17999)[4], c(custoRef=10000, precoRef=18000)[4]), ("amarelo", "verde"))
    check(f"{t} E3 markup 10%: vermelho", c(custoRef=100, precoRef=110)[4], "vermelho")
    check(f"{t} E3 prejuízo: markup negativo permitido, vermelho", c(custoRef=300, precoRef=270), [True, -30, -10, -11.111111, "vermelho"])
    check(f"{t} E3 sem custo: não calculado", c(custoRef=None, precoRef=180)[0], False)
    check(f"{t} E3 custo zero: não calculado (sem divisão por zero)", c(custoRef=0, precoRef=180), [False, None, None, None, None])
    check(f"{t} E3 preço zero: markup −100%, margem não calculada (sem divisão por zero)", c(custoRef=100, precoRef=0), [True, -100, -100, None, "vermelho"])
    check(f"{t} E3 valor negativo ou texto não entra no cálculo", (c(custoRef=-5, precoRef=100)[0], c(custoRef="abc", precoRef=100)[0]), (False, False))
    check(f"{t} E3 precisão: cálculo exato, exibição com 2 casas", (c(custoRef=3, precoRef=4)[2], a.J("window.__sb.pct2(100/3)"), a.J("window.__sb.pct2(-10)")), (33.333333, "33,33%", "− 10,00%"))
    check(f"{t} E3 faixas num lugar só (limites 80 e 40)", a.J("window.__sb.TP_FAIXAS.map(f=>[f.k,f.min===-Infinity?null:f.min])"), [["verde", 80], ["amarelo", 40], ["vermelho", None]])

def etapa3(a):
    pg, t = a.pg, a.tag
    a.carregar(base(p={"x": prod("x", "Luminária de mesa", 900)}), HOJE); a.nav("precos")
    if not a.mobile:
        check(f"{t} E3 menu: Anúncios e Produtos no grupo Catálogo", a.J("[...document.querySelectorAll('#nav .ng')].map(g=>[g.querySelector('.ngl').textContent,[...g.querySelectorAll('button')].map(b=>b.dataset.v)]).find(g=>g[0]==='Catálogo')[1]"), ["anuncios", "precos"])
        check(f"{t} E3 cabeçalho mostra onde estou", pg.inner_text("#crumb").replace("\n", " "), "Catálogo › Produtos")
    else: check(f"{t} E3 Produtos é uma das abas do celular", (pg.locator("#tabbar [data-v=precos]").count(), pg.get_attribute("#tabbar [data-v=precos]", "aria-current")), (1, "page"))
    check(f"{t} E3 vazio: um botão de cadastro, abaixo do texto", (pg.locator("#view .empty .ea [data-a=tpNovo]").count(), pg.locator("#view .ph [data-a=tpNovo]").count()), (1, 0))
    pg.screenshot(path=f"{OUT}/lap_e3_{t}_vazio.png")
    # cadastro com prévia ao vivo
    pg.click("#view .empty [data-a=tpNovo]"); pg.wait_for_timeout(150)
    a.save(); check(f"{t} E3 nome obrigatório", a.err(), "Informe o nome do produto.")
    pg.fill("#fm [name=nome]", "Cadeira de madeira"); pg.select_option("#fm [name=cat]", "Móveis"); pg.fill("#fm [name=marca]", "Linha Clássica"); pg.fill("#fm [name=variacao]", "45 cm")
    pg.fill("#fm [name=custoRef]", "-10"); a.save(); check(f"{t} E3 preço negativo recusado", (a.err(), "não podem ser negativos" in pg.inner_text("#tpPrev")), ("Os preços não podem ser negativos.", True))
    check(f"{t} E3 prévia: não calculado sem os dois preços", (pg.fill("#fm [name=custoRef]", ""), pg.inner_text("#pvClasse"))[1], "Não calculado")
    pg.fill("#fm [name=custoRef]", "1.000"); pg.fill("#fm [name=precoRef]", "1.800,00")
    pv = (pg.inner_text("#pvLucro"), pg.inner_text("#pvMk"), pg.inner_text("#pvMargem"), pg.inner_text("#pvClasse"))
    check(f"{t} E3 prévia recalcula ao digitar", pv, (R(800), "80,00%", "44,44%", "Alta"))
    pg.fill("#fm [name=precoRef]", "1.400"); check(f"{t} E3 prévia muda na hora (markup 40%)", (pg.inner_text("#pvMk"), pg.inner_text("#pvClasse")), ("40,00%", "Média"))
    pg.fill("#fm [name=precoRef]", "1.800"); a.save()
    x = next(iter(a.S["tp"].values()))
    check(f"{t} E3 produto salvo com valores e data dos preços", (x["nome"], x["cat"], x["custoRef"], x["precoRef"], x["precosEm"], x["fonte"]), ("Cadeira de madeira", "Móveis", 1000, 1800, HOJE, "manual"))
    if not a.mobile:
        check(f"{t} E3 colunas da tabela", a.J("[...document.querySelectorAll('#tpTab thead th')].filter(e=>getComputedStyle(e).display!=='none').map(e=>e.innerText.trim())"),
              ["Produto", "Custo", "Preço", "Lucro bruto", "Markup", "Classificação", "Ações"])
        lin = a.J(LINHAS)[0]
        check(f"{t} E3 linha: R$ brasileiro, lucro, markup com margem e rótulo", lin[1:], [R(1000), R(1800), R(800), "80,00% margem 44,44%", "Alta"])
    else:
        check(f"{t} E3 celular: cartão com markup e classificação", ("80,00%" in pg.inner_text("#tpLista .cards"), "Alta" in pg.inner_text("#tpLista .cards")), (True, True))
    # mais dados: filtros, busca, ordenação
    a.carregar(tp_dados(), HOJE); a.nav("precos")
    vis = lambda: a.J("[...document.querySelectorAll('#tpLista '+(innerWidth>860?'tbody tr':'.cards .mc'))].map(e=>e.querySelector('b').textContent)")
    cad, ban, esp, rel = "Cadeira de madeira", "Banqueta alta", "Espelho redondo", "Relógio de parede"
    check(f"{t} E3 ordem padrão: maior markup, não calculado no fim", vis(), [cad, ban, esp, rel])
    for k, ordem in (("nome", [ban, cad, esp, rel]), ("lucro", [cad, ban, esp, rel]), ("mkAsc", [esp, ban, cad, rel]), ("venda", [cad, esp, ban, rel]), ("compra", [ban, cad, esp, rel])):
        pg.select_option("#view select[data-c=tpord]", k); pg.wait_for_timeout(80); check(f"{t} E3 ordenar por {k}", vis(), ordem)
    pg.select_option("#view select[data-c=tpord]", "mk")
    pg.fill("#tpq", "banqueta"); pg.wait_for_timeout(80)
    check(f"{t} E3 busca instantânea (foco mantido)", (vis(), a.J("document.activeElement.id"), pg.inner_text("#tpQtd")), ([ban], "tpq", "1 de 4 produtos"))
    pg.fill("#tpq", ""); pg.select_option("#view select[data-c=tpcat]", "Decoração"); pg.wait_for_timeout(80)
    check(f"{t} E3 filtro por categoria", vis(), [esp])
    pg.select_option("#view select[data-c=tpcat]", "")
    for k, ordem in (("verde", [cad]), ("amarelo", [ban]), ("vermelho", [esp]), ("nc", [rel]), ("todas", [cad, ban, esp, rel])):
        pg.click(f"#tpChips [data-k={k}]"); pg.wait_for_timeout(80); check(f"{t} E3 filtro por classificação: {k}", vis(), ordem)
    txt = pg.inner_text("#view")
    check(f"{t} E3 sem NaN/Infinity e com 'Não calculado'", ("NaN" in txt, "Infinity" in txt, "Não calculado" in txt), (False, False, True))
    check(f"{t} E3 legenda explica markup × margem e que é bruto", ("Markup" in txt and "Margem bruta" in txt and "não descontam taxas" in txt), True)
    if not a.mobile:
        # edição rápida dos valores
        pg.click("#tpTab [data-a=tpVal][data-id=ban]"); pg.wait_for_timeout(150)
        check(f"{t} E3 edição rápida abre só com os valores", (pg.inner_text("#mo .mh h2"), pg.locator("#fm [name=nome]").count(), pg.input_value("#fm [name=precoRef]")), ("Editar valores", 0, "150,00"))
        pg.fill("#fm [name=precoRef]", "190"); check(f"{t} E3 edição rápida recalcula na hora", (pg.inner_text("#pvMk"), pg.inner_text("#pvClasse")), ("90,00%", "Alta"))
        a.save()
        b = a.S["tp"]["ban"]; lin = [l for l in a.J(LINHAS) if l[0].startswith(ban)][0]
        check(f"{t} E3 valores salvos, data atualizada e tabela recalculada", (b["precoRef"], b["precosEm"], lin[3], lin[5]), (190, HOJE, R(90), "Alta"))
        pg.click(f"#tpTab tbody tr >> text={esp}"); pg.wait_for_timeout(150)
        check(f"{t} E3 clicar na linha abre a edição completa", (pg.inner_text("#mo .mh h2"), pg.input_value("#fm [name=nome]")), ("Editar produto", esp))
        pg.fill("#fm [name=obs]", "Conferir a moldura"); a.save()
        check(f"{t} E3 editar sem mudar preços mantém a data dos preços", (a.S["tp"]["esp"]["obs"], a.S["tp"]["esp"]["precosEm"]), ("Conferir a moldura", "2026-11-20"))
        pg.click("#tpTab [data-a=tpDel][data-id=rel]"); pg.wait_for_timeout(120)
        check(f"{t} E3 exclusão pede confirmação", (pg.is_visible("#okc"), "Relógio" in pg.inner_text("#mo")), (True, True))
        pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(100); check(f"{t} E3 cancelar não exclui", "rel" in a.S["tp"], True)
        pg.click("#tpTab [data-a=tpDel][data-id=rel]"); pg.click("#okc"); pg.wait_for_timeout(150)
        check(f"{t} E3 excluído após confirmar", "rel" in a.S["tp"], False)
    else:
        pg.click("#tpLista .cards [data-id=ban]"); pg.wait_for_timeout(150); pg.fill("#fm [name=precoRef]", "190"); a.save()
        check(f"{t} E3 celular: editar pelo cartão", a.S["tp"]["ban"]["precoRef"], 190)
        pg.click("#tpLista .cards [data-id=rel]"); pg.click("#mo [data-a=tpDel]"); pg.click("#okc"); pg.wait_for_timeout(150)
        check(f"{t} E3 celular: excluir pela ficha, com confirmação", "rel" in a.S["tp"], False)
    # persistência
    a.recarregar(); a.nav("precos")
    check(f"{t} E3 persiste após recarregar", (sorted(a.S["tp"]), a.S["tp"]["ban"]["precoRef"]), (["ban", "cad", "esp"], 190))
    check(f"{t} E3 outros dados intactos", (list(a.S["p"]), a.S["m"]["m1"]["valor"]), (["x"], 3000))
    # responsividade e temas
    sel_cabe = a.J("""[...document.querySelectorAll('#view select')].filter(e=>e.offsetWidth).every(e=>{const s=getComputedStyle(e),m=document.createElement('span');m.style.cssText=`position:absolute;visibility:hidden;white-space:nowrap;font:${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;m.textContent=e.options[e.selectedIndex].text;document.body.append(m);const w=m.offsetWidth;m.remove();return w<=e.clientWidth-parseFloat(s.paddingLeft)-parseFloat(s.paddingRight)+1})""")
    check(f"{t} E3 listas suspensas mostram o texto inteiro", sel_cabe, True)
    check(f"{t} E3 sem rolagem lateral nem cortes", (a.J("document.documentElement.scrollWidth<=innerWidth"), a.J("(()=>{const w=document.querySelector('#tpLista .tblw');return !w||!w.offsetWidth||w.scrollWidth<=w.clientWidth+1})()"),
          a.J("[...document.querySelectorAll('#view .flag, #view .btn, #view .chip, #view select')].filter(e=>e.offsetWidth).every(e=>e.scrollWidth<=e.clientWidth+1)")), (True, True, True))
    for tema in ("claro", "escuro"):
        if a.J("document.documentElement.dataset.tema") != tema: (pg.click("#temaBtn") if not a.mobile else pg.evaluate("document.querySelector('.mtop [data-a=tema]').click()")); pg.wait_for_timeout(150)
        check(f"{t} E3 {tema}: contraste de todos os textos da tela", a.J(AUDIT, "#view"), [])
        pg.screenshot(path=f"{OUT}/lap_e3_{t}_{tema}.png", full_page=True)
        if not a.mobile:
            pg.click("#tpTab [data-a=tpVal][data-id=cad]"); pg.wait_for_timeout(150)
            check(f"{t} E3 {tema}: formulário de valores legível", a.J(AUDIT, "#mo"), []); pg.screenshot(path=f"{OUT}/lap_e3_{t}_{tema}_valores.png"); a.fechar()
    # backup: o catálogo vai e volta no arquivo
    bk = pathlib.Path(tempfile.gettempdir()) / f"stokbrik-backup-teste-tp-{t}.json"
    bk.write_text(json.dumps({"app": "StokBriK", "versao": "2.26.0", **tp_dados()}), encoding="utf-8")
    pg.set_input_files("#impFile", str(bk)); pg.wait_for_timeout(200); pg.click("#okc"); pg.wait_for_timeout(400); bk.unlink()
    check(f"{t} E3 restaurar backup traz o catálogo", (sorted(a.S["tp"]), a.S["tp"]["ban"]["precoRef"]), (["ban", "cad", "esp", "rel"], 150))

with sync_playwright() as p:
    b = p.chromium.launch(); pg_err = []
    if 1 in ETAPAS: arquivos_logo()
    for tag, vp, mob in [("win1440", {"width": 1440, "height": 900}, False), ("win1024", {"width": 1024, "height": 700}, False), ("mob390", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob); pg = ctx.new_page()
        pg.on("pageerror", lambda e, tag=tag: pg_err.append(f"{tag}: {e}")); pg.on("console", lambda m, tag=tag: m.type == "error" and pg_err.append(f"{tag} console: {m.text}"))
        a = App(pg, tag, mob)
        if 1 in ETAPAS: etapa1(a)
        if 2 in ETAPAS: etapa2(a)
        if 3 in ETAPAS:
            if tag == "win1440": etapa3_calculos(a)
            etapa3(a)
        ctx.close()
    b.close()
    if 1 in ETAPAS: reinicio(p)
    check("sem erros de JavaScript nem no console", pg_err, [])
print("\nFALHAS:", errors or "nenhuma"); sys.exit(1 if errors else 0)
