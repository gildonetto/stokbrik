"""v2.27 — Favicon, versão mobile (iPhone 14 Pro e outras larguras) e PWA. Testes por EMULAÇÃO (Playwright/Chromium com
viewport, toque e áreas seguras simuladas); o iPhone físico é validado à parte.
   python tests/mobile.py            -> tudo
   python tests/mobile.py fav        -> só favicon/manifest
   python tests/mobile.py ui         -> só interface mobile
   python tests/mobile.py ui --diag  -> lista problemas sem reprovar (diagnóstico)"""
import functools, http.server, json, pathlib, struct, sys, threading, zlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import etapas_6_13 as E
from etapas_6_13 import check, prod, base, App, OUT, errors, venda_fiada, CLI
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
HOJE = "2026-11-28"
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")] or ["fav", "ui"]
DIAG = "--diag" in sys.argv
VIEWS = [("375x812", 375, 812), ("390x844", 390, 844), ("393x852", 393, 852), ("430x932", 430, 932), ("768x1024", 768, 1024)]
DESK = [("1366x768", 1366, 768), ("1920x1080", 1920, 1080)]

def png_info(b):
    """(largura, altura, tem_alfa, alfa do canto superior esquerdo) de um PNG simples (sem decodificar tudo quando não precisa)."""
    w, h, prof, cor = struct.unpack(">IIBB", b[16:26]); idat = b""; i = 8
    while i < len(b):
        n, t = struct.unpack(">I4s", b[i:i + 8]); idat += b[i + 8:i + 8 + n] if t == b"IDAT" else b""; i += 12 + n
    raw = zlib.decompress(idat); bpp = 4 if cor == 6 else 3
    return w, h, cor == 6, (raw[1 + 3] if cor == 6 and raw[0] in (0, 2) else None)

def servidor_http():
    """Serve o repositório por HTTP numa porta livre só para o teste (o manifest só é ligado em HTTP)."""
    class H(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RAIZ)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}/"

def favicon(p):
    ic = RAIZ / "icons"
    esperado = {"favicon-16.png": 16, "favicon-32.png": 32, "favicon-48.png": 48, "apple-touch-icon.png": 180, "icon-192.png": 192, "icon-512.png": 512}
    for n, l in esperado.items():
        w, h, alfa, canto = png_info((ic / n).read_bytes())
        transp = n.startswith("favicon")
        check(f"FAV {n}: {l}x{l}, {'fundo transparente' if transp else 'fundo gelo opaco'}", (w, h, canto == 0 if transp else (canto in (None, 255))), (l, l, True))
    ico = (ic / "favicon.ico").read_bytes(); n = struct.unpack("<HHH", ico[:6])[2]
    lados = [ico[6 + 16 * i] for i in range(n)]
    check("FAV favicon.ico com 16, 32 e 48", (n, lados), (3, [16, 32, 48]))
    html = (RAIZ / "index.html").read_text(encoding="utf-8")
    check("FAV sem referência obsoleta ao favicon antigo (icon.png)", ('rel="icon" href="icon.png"' in html, 'rel="apple-touch-icon" href="icon.png"' in html), (False, False))
    mf = json.loads((RAIZ / "manifest.webmanifest").read_text(encoding="utf-8"))
    check("PWA manifest: nome, nome curto, standalone, cores, ícones 192/512", (mf["name"], mf["short_name"], mf["display"], mf["theme_color"], sorted(i["sizes"] for i in mf["icons"] if i["purpose"] == "any"), sorted(i["sizes"] for i in mf["icons"] if i["purpose"] == "maskable")), ("StokBriK", "StokBriK", "standalone", "#F3F5F7", ["180x180", "192x192", "512x512"], ["192x192", "512x512"]))
    s, url = servidor_http()
    try:
        b = p.chromium.launch(); erros = []
        for esq in ("light", "dark"):
            ctx = b.new_context(color_scheme=esq); pg = ctx.new_page(); pg.on("console", lambda m: m.type == "error" and erros.append(m.text))
            pg.goto(url); pg.wait_for_timeout(500)
            links = pg.evaluate("[...document.querySelectorAll('link[rel~=icon],link[rel=apple-touch-icon],link[rel=manifest]')].map(l=>l.rel+' '+l.getAttribute('href').split('?')[0])")
            check(f"FAV HTTP {esq}: links de ícones e manifest", links, ["icon icons/favicon.ico", "icon icons/favicon.svg", "icon icons/favicon-32.png", "icon icons/favicon-16.png", "apple-touch-icon icons/apple-touch-icon.png", "manifest manifest.webmanifest"])
            st = pg.evaluate("Promise.all(['icons/favicon.ico','icons/favicon.svg','icons/favicon-16.png','icons/favicon-32.png','icons/favicon-48.png','icons/apple-touch-icon.png','icons/icon-192.png','icons/icon-512.png','manifest.webmanifest'].map(u=>fetch(u).then(r=>r.status+' '+(r.headers.get('content-type')||'').split(';')[0])))")
            check(f"FAV HTTP {esq}: todos os arquivos respondem", [x.split()[0] for x in st], ["200"] * 9)
            # SVG: no escuro aparece o contorno gelo; no claro não (mesmo B vermelho)
            pg.goto(url + "icons/favicon.svg"); pg.set_viewport_size({"width": 256, "height": 256}); pg.wait_for_timeout(200)
            pg.evaluate("document.body?document.body.style.background='#202124':document.documentElement.style.background='#202124'")
            shot = pg.screenshot(clip={"x": 0, "y": 0, "width": 256, "height": 256}); (OUT / f"mob_fav_svg_{esq}.png").write_bytes(shot)
            ctx.close()
        ctx = b.new_context(); pg = ctx.new_page(); pg.goto((RAIZ / "index.html").as_uri()); pg.wait_for_timeout(400)
        check("FAV file:// (produção): sem manifest e sem erro de CORS", (pg.locator("link[rel=manifest]").count(), [e for e in erros if "anifest" in e]), (0, []))
        ctx.close(); b.close()
        check("FAV sem erros no console (HTTP, claro e escuro)", erros, [])
    finally: s.shutdown()

def dados():
    d = base(c=CLI, p={
        "x": prod("x", "Luminária de mesa articulada com duas lâmpadas", 1200, pret=1800, data="2026-09-01"),
        "y": prod("y", "Espelho redondo 60 cm", 1400, cat="Decoração", data="2026-11-10", pret=2100),
        "w": prod("w", "Mesa de jantar", 1500, cat="Cozinha", data="2026-10-02", venda={"data": "2026-11-20", "preco": 2300, "plat": "Loja física", "platOutro": "", "taxas": 50, "frete": 30, "cli": "c2", "forma": "vista"}),
        "v": venda_fiada("v", "Poltrona de linho", 2000, ["2026-12-10", "2027-01-10"], data="2026-11-12", entrada=500, custo=1300)},
        b={"b1": {"id": "b1", "nome": "Relógio de pulso", "valor": 300, "data": "2026-11-01"}},
        an={"a1": {"id": "a1", "titulo": "Luminária de mesa revisada", "desc": "Com 2 lâmpadas.", "preco": 1800, "fotos": [], "criado": 1}},
        tp={"cad": {"id": "cad", "nome": "Cadeira de madeira", "cat": "Móveis", "custoRef": 200, "precoRef": 400, "precosEm": "2026-11-20", "fonte": "manual"}})
    d["p"]["x"]["vend"] = "c1"; return d

TELAS = [("geral", None), ("estoque", None), ("vendas", None), ("clientes", None), ("clientes", "[data-a=cliTab][data-k=vend]"), ("caixa", None),
         ("anuncios", None), ("precos", None), ("pessoal", None)]
MODAIS = [("estoque", "compra", "Registrar compra"), ("vendas", "vender", "Registrar venda"), ("clientes", "cliNovo", "Novo cliente"), ("anuncios", "anNovo", "Novo anúncio"),
          ("precos", "tpNovo", "Adicionar produto"), ("caixa", "mov", "Lançamento")]

AUDITAR = """(raiz)=>{const out=[];const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&!e.closest('[hidden],.sr')};
 const nome=e=>(e.tagName.toLowerCase()+'.'+[...e.classList].join('.')+(e.dataset.a?'['+e.dataset.a+']':'')+' "'+(e.innerText||e.value||e.getAttribute('aria-label')||'').trim().slice(0,22)+'"');
 const R=document.querySelector(raiz);if(!R)return['raiz ausente '+raiz];
 if(document.documentElement.scrollWidth>innerWidth+1)out.push('rolagem lateral: '+document.documentElement.scrollWidth+' > '+innerWidth);
 R.querySelectorAll('button,a[href],select,input:not([type=hidden]):not([type=file]),textarea,[data-a],label.chip,summary').forEach(e=>{if(!vis(e))return;
   if(e.matches('input[type=checkbox],input[type=radio]')){const l=e.closest('label');if(l&&vis(l)){const r=l.getBoundingClientRect();if(r.height<44)out.push('toque<44 (rótulo da caixa) '+nome(l)+' '+Math.round(r.width)+'x'+Math.round(r.height))}return}
   if(e.closest('.vplot')||e.matches('tr,td,.li,.tx,.pn,.mc *'))return;
   const r=e.getBoundingClientRect();if(r.height<43.5||r.width<43.5)out.push('toque<44 '+nome(e)+' '+Math.round(r.width)+'x'+Math.round(r.height));
   if(e.matches('input,select,textarea')&&parseFloat(getComputedStyle(e).fontSize)<16)out.push('fonte<16 (zoom do Safari) '+nome(e))});
 R.querySelectorAll('.btn,.chip,.flag,.tabs button,select,.kv,h1,h2,h3,.et').forEach(e=>{if(!vis(e)||e.matches('select'))return;if(e.scrollWidth>e.clientWidth+1)out.push('texto cortado '+nome(e)+' '+e.scrollWidth+'>'+e.clientWidth)});
 return [...new Set(out)]}"""

def interface(p):
    b = p.chromium.launch(); pg_err = []
    for tag, w, h in VIEWS:
        ctx = b.new_context(viewport={"width": w, "height": h}, is_mobile=True, has_touch=True, device_scale_factor=3 if w < 500 else 2)
        pg = ctx.new_page(); pg.on("pageerror", lambda e, tag=tag: pg_err.append(f"{tag}: {e}")); pg.on("console", lambda m, tag=tag: m.type == "error" and pg_err.append(f"{tag} console: {m.text}"))
        a = App(pg, tag, True); a.carregar(dados(), HOJE)
        # áreas seguras simuladas (Dynamic Island 59 px, indicador inicial 34 px) para conferir o uso de env(safe-area-inset-*)
        if tag == "393x852":
            pg.add_style_tag(content=":root{--sim-top:59px;--sim-bot:34px}")
        for tema in ("claro", "escuro"):
            if a.J("document.documentElement.dataset.tema") != tema: pg.evaluate("document.querySelector('.mtop [data-a=tema]').click()"); pg.wait_for_timeout(120)
            for v, sub in TELAS:
                a.nav(v)
                if sub:
                    alvo_sub = pg.locator(sub).locator("visible=true")
                    if alvo_sub.count(): alvo_sub.first.click(); pg.wait_for_timeout(100)  # já na sub-aba: o botão visível é o da outra
                nome = v + ("-sub" if sub else "")
                prob = a.J(AUDITAR, "body")
                if DIAG: print(f"DIAG {tag} {tema} {nome}: {prob}") if prob else None
                else: check(f"{tag} {tema} {nome}: toque ≥44, campos ≥16 px, sem cortes nem rolagem lateral", prob, [])
                if tema == "claro" or tag == "393x852": pg.screenshot(path=f"{OUT}/mob_{tag}_{tema}_{nome}.png", full_page=True)
            for v, acao, _ in MODAIS:
                a.nav(v); pg.locator(f"main [data-a={acao}]:visible, #fab:visible").first.click(); pg.wait_for_timeout(250)  # v2.35: botão do cabeçalho (sem FAB)
                if acao == "mov" and not pg.is_visible("#mo .md"): continue
                prob = a.J(AUDITAR, "#mo")
                if DIAG: print(f"DIAG {tag} {tema} modal {acao}: {prob}") if prob else None
                else: check(f"{tag} {tema} modal {acao}: toque ≥44, campos ≥16 px, sem cortes", prob, [])
                if tag == "393x852": pg.screenshot(path=f"{OUT}/mob_{tag}_{tema}_modal_{acao}.png")
                a.fechar()
        ctx.close()
    b.close()
    if not DIAG: check("UI sem erros de JavaScript nem no console", pg_err, [])
    elif pg_err: print("DIAG erros:", pg_err)

with sync_playwright() as p:
    if "fav" in ARGS: favicon(p)
    if "ui" in ARGS: interface(p)
print("\nFALHAS:", errors or "nenhuma"); sys.exit(1 if errors else 0)
