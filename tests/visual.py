"""Redesign visual (v2.23): padrões compartilhados aplicados em todas as abas.
Para cada tela, com e sem dados, em janela do Windows maximizada (1920x1040), reduzida (1024x700 e 1280x720)
e no celular (390x844), mede:
  - sem rolagem lateral; hierarquia de títulos (h1 > título de cartão > corpo);
  - botões no mesmo padrão de altura e raio; campos de formulário iguais;
  - estado vazio: botão de cadastro centralizado abaixo do texto, dentro da tela, sem ficar atrás do botão flutuante/barra;
  - modal entra com animação curta e termina opaco; com "reduzir movimento" não há deslocamento.
Também salva capturas em tests/screens/visual_<modo>_<tela>.png.
Uso: python tests/visual.py            (verifica + capturas)
     python tests/visual.py --antes    (só capturas, para comparar com uma versão anterior)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from etapas_6_13 import check, prod, base, App, OUT, errors, venda_fiada, CLI
from playwright.sync_api import sync_playwright

ANTES = "--antes" in sys.argv
PREF = "visual_antes" if ANTES else "visual"
VAZIO = {"p": {}, "m": {}, "c": {}, "b": {}, "md": {}, "an": {}, "tp": {}, "cfg": {"loja": "Loja Teste"}}

def dados():
    d = base(c=CLI, p={
        "x": prod("x", "Luminária de mesa articulada com duas lâmpadas", 1200, pret=1800, data="2026-09-01"),
        "y": prod("y", "Espelho redondo 60 cm", 1400, cat="Decoração", data="2026-11-10", pret=2100),
        "z": prod("z", "Abajur de cerâmica", 220, cat="Acessórios", data="2026-11-15"),
        "w": prod("w", "Mesa de jantar", 1500, cat="Cozinha", data="2026-10-02",
                  venda={"data": "2026-11-20", "preco": 2300, "plat": "Loja física", "platOutro": "", "taxas": 0, "frete": 0, "cli": "c2", "forma": "vista"}),
        "v": venda_fiada("v", "Poltrona de linho", 2000, ["2026-12-10", "2027-01-10"], data="2026-11-12", entrada=500, custo=1300)},
        b={"b1": {"id": "b1", "nome": "Relógio de pulso", "valor": 300, "data": "2026-11-01"}},
        md={"m1": {"id": "m1", "nome": "Peça de mostruário", "titulo": "Peça revisada com garantia", "desc": "Testado.", "preco": 1800, "fotos": [], "criado": 1}},
        an={"a1": {"id": "a1", "titulo": "Luminária de mesa revisada", "desc": "", "preco": 1800, "fotos": [], "criado": 1}})
    d["p"]["x"]["vend"] = "c1"
    return d

TELAS = [("geral", None), ("estoque", None), ("vendas", None), ("clientes", None), ("caixa", None),
         ("anuncios", None), ("pessoal", None)]

MEDIR = """()=>{const px=v=>parseFloat(v),cs=e=>getComputedStyle(e),vis=e=>e&&e.offsetParent!==null;
 const h1=document.querySelector('#view h1'),h3=[...document.querySelectorAll('#view .card h3,#view .ch h3')].find(vis),body=cs(document.body);
 const btns=[...document.querySelectorAll('#view .btn')].filter(vis).filter(b=>!b.classList.contains('sm')&&!b.classList.contains('lgb')&&!b.classList.contains('fab'));
 const alturas=[...new Set(btns.map(b=>Math.round(b.getBoundingClientRect().height)))],raios=[...new Set(btns.map(b=>cs(b).borderTopLeftRadius))];
 const fab=document.querySelector('#fab'),tb=document.querySelector('#tabbar'),obst=[fab,tb].filter(vis).map(e=>e.getBoundingClientRect());
 const vazios=[...document.querySelectorAll('#view .empty')].filter(vis).map(e=>{const bt=[...e.querySelectorAll('.ea .btn')];if(!bt.length)return null;
   bt[0].scrollIntoView({block:'center'});const r=bt[0].getBoundingClientRect(),er=e.getBoundingClientRect(),ed=e.querySelector('.ed')||e.querySelector('.et'),dr=ed.getBoundingClientRect();
   const cx=r.left+r.width/2,ecx=er.left+er.width/2;
   return{centro:Math.abs(cx-ecx)<=2,abaixo:r.top>=dr.bottom-0.5,naTela:r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight,
     livre:obst.every(o=>r.right<=o.left||r.left>=o.right||r.bottom<=o.top||r.top>=o.bottom),ok:bt[0].classList.contains('pri')}}).filter(Boolean);
 scrollTo(0,0);
 return{semLateral:document.documentElement.scrollWidth<=innerWidth,
  h1:h1?px(cs(h1).fontSize):0,h3:h3?px(cs(h3).fontSize):0,corpo:px(body.fontSize),track:h1?px(cs(h1).letterSpacing):0,
  alturas,raios,vazios}}"""

def run(pg, tag, mobile):
    a = App(pg, tag, mobile)
    for modo, d in (("vazio", VAZIO), ("dados", dados())):
        a.carregar(d, data="2026-11-28")
        for v, sub in TELAS:
            a.nav(v)
            if sub: pg.click(sub); pg.wait_for_timeout(150)
            nome = v + ("-" + sub.split("=")[-1].rstrip("]") if sub else "")
            pg.wait_for_timeout(260)
            pg.screenshot(path=f"{OUT}/{PREF}_{tag}_{modo}_{nome}.png")
            if ANTES: continue
            m = a.J(MEDIR); t = f"{tag} {modo} {nome}"
            check(f"{t}: sem rolagem lateral", m["semLateral"], True)
            check(f"{t}: hierarquia título > cartão > corpo", m["h1"] > (m["h3"] or m["corpo"]) >= m["corpo"], True)
            check(f"{t}: título grande com tracking negativo", m["track"] < 0, True)
            check(f"{t}: botões com uma altura e um raio", (len(m["alturas"]) <= 1, len(m["raios"]) <= 1), (True, True))
            for i, e in enumerate(m["vazios"]):
                check(f"{t}: estado vazio {i+1} — botão centralizado, abaixo do texto, visível e livre", (e["centro"], e["abaixo"], e["naTela"], e["livre"]), (True, True, True, True))
    # modal: animação curta, termina opaco e no lugar
    a.nav("estoque"); a.fab_ou("main [data-a=compra]")
    if not ANTES:
        pg.wait_for_timeout(400)
        st = a.J("(()=>{const m=document.querySelector('#mo .md'),c=getComputedStyle(m);return{op:c.opacity,tr:c.transform,an:c.animationName,dur:parseFloat(c.animationDuration)}})()")
        check(f"{tag} modal: anima ao abrir (curta, ≤ 0,3 s) e termina opaco e no lugar", (st["an"] != "none", 0 < st["dur"] <= 0.3, st["op"], st["tr"] in ("none", "matrix(1, 0, 0, 1, 0, 0)")), (True, True, "1", True))
        alt = a.J("(()=>{const r=[...document.querySelectorAll('#mo input:not([type=checkbox]):not([type=radio]):not([type=file]),#mo select')].filter(e=>e.offsetParent).map(e=>Math.round(e.getBoundingClientRect().height));return[...new Set(r)]})()")
        check(f"{tag} formulário: campos com a mesma altura", len(alt), 1)
    pg.screenshot(path=f"{OUT}/{PREF}_{tag}_modal_compra.png"); a.fechar()
    # fluxo principal continua: cadastrar compra pelo formulário e vender
    if not ANTES:
        a.carregar(VAZIO, data="2026-11-28"); a.nav("estoque"); a.fab_ou("main [data-a=compra]")
        pg.fill("#fm [name=nome]", "Item visual"); pg.fill("#fm [name=valor]", "100")
        pg.select_option("#fm [name=plat]", "Loja física"); pg.select_option("#fm [name=pag]", "Pix"); a.save()
        check(f"{tag} fluxo: compra cadastrada aparece no estoque", "Item visual" in pg.inner_text("#view"), True)

def movimento_reduzido(b):
    ctx = b.new_context(viewport={"width": 1280, "height": 720}, reduced_motion="reduce"); pg = ctx.new_page()
    a = App(pg, "reduzido", False); a.carregar(VAZIO); a.nav("estoque"); pg.locator("main [data-a=compra]").first.click()
    st = pg.evaluate("(()=>{const m=document.querySelector('#mo .md'),c=getComputedStyle(m);return{an:c.animationName}})()")
    check("reduzir movimento: modal sem animação de deslocamento", st["an"] in ("none", "sbk-fade"), True)
    ctx.close()

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mob in [("win1920", {"width": 1920, "height": 1040}, False), ("win1280", {"width": 1280, "height": 720}, False),
                         ("win1024", {"width": 1024, "height": 700}, False), ("mob390", {"width": 390, "height": 844}, True)]:
        ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=1)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
        run(pg, tag, mob); ctx.close()
    if not ANTES: movimento_reduzido(b)
    b.close()
print("\nFALHAS:", errors or "nenhuma")
raise SystemExit(1 if errors else 0)
