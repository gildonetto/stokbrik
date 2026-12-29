"""Estados vazios (v2.22): todos usam o componente EmptyState com ícone, título, descrição e ações ABAIXO, centralizados.
Mede a posição real dos elementos em cada aba/subaba/modal vazio, em várias larguras e com o menu aberto e recolhido.
Uso: python tests/empty_states.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from etapas_6_13 import check, prod, base, App, OUT, errors, venda_fiada, CLI
from playwright.sync_api import sync_playwright

VAZIO = {"p": {}, "m": {}, "c": {}, "b": {}, "md": {}, "an": {}, "tp": {}, "cfg": {"loja": "Loja Teste"}}

# mede cada .empty visível: filhos centralizados e empilhados; botões abaixo da descrição
MEDIR = """()=>[...document.querySelectorAll('.empty')].filter(e=>e.offsetParent).map(e=>{
  const r=e.getBoundingClientRect(),cs=getComputedStyle(e),cx=r.left+parseFloat(cs.paddingLeft)+(r.width-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight))/2;
  const kids=[...e.children].map(k=>({c:k.className,r:k.getBoundingClientRect()}));
  const btns=[...e.querySelectorAll('.ea .btn')].map(b=>b.getBoundingClientRect()),ed=e.querySelector('.ed'),edr=ed&&ed.getBoundingClientRect();
  return{titulo:(e.querySelector('.et')||{}).textContent,classes:kids.map(k=>k.c),
    centro:kids.every(k=>Math.abs((k.r.left+k.r.width/2)-cx)<=1.5),
    empilhado:kids.every((k,i)=>i===0||k.r.top>=kids[i-1].r.bottom-0.5),
    botaoAbaixo:btns.every(b=>!edr||b.top>=edr.bottom-0.5),
    dentro:kids.every(k=>k.r.left>=r.left-0.5&&k.r.right<=r.right+0.5),nbtn:btns.length}})"""

def medir(a, onde):
    t = a.tag; ms = a.J(MEDIR)
    if not ms: check(f"{t} {onde}: estado vazio presente", False, True); return []
    for m in ms:
        nome = f"{t} {onde} · {m['titulo']}"
        check(f"{nome}: estrutura ícone→título→descrição→ações", [c for c in m["classes"]][:2], ["ei", "et"])
        check(f"{nome}: centralizado, empilhado, botão abaixo, sem vazar", (m["centro"], m["empilhado"], m["botaoAbaixo"], m["dentro"]), (True, True, True, True))
    return ms

# aba/subaba -> (preparo, botões esperados {texto: formulário/efeito})
def telas(a):
    pg = a.pg
    def sub(sel):
        def f(): pg.locator(sel).locator("visible=true").first.click(); pg.wait_for_timeout(120)
        return f
    return [
        ("geral", None, {"Registrar primeira compra": "form[data-s=compra]"}),
        ("estoque", None, {"Registrar primeira compra": "form[data-s=compra]"}),
        ("vendas", None, {"Registrar primeira compra": "form[data-s=compra]"}),
        ("clientes", None, {"Novo cliente": "form[data-s=cli]"}),
        ("clientes", sub("[data-a=cliTab][data-k=vend]"), {}),
        ("caixa", None, {"Lançar capital inicial": "form[data-s=mov]"}),
        ("anuncios", None, {"Novo anúncio": "form[data-s=anuncio]"}),
        ("pessoal", None, {"Cadastrar bem": "form[data-s=bem]"}),
    ]

def percorrer(a, rotulo, acoes=True):
    pg = a.pg
    for v, prep, btns in telas(a):
        a.nav(v)
        if prep: prep()
        ms = medir(a, f"{rotulo} {v}{'/' + pg.locator('.tabs .on').first.inner_text().split('(')[0].strip() if prep else ''}")
        if acoes:
            for txt, alvo in btns.items():
                pg.click(f".empty .ea .btn:visible >> text={txt}"); pg.wait_for_timeout(150)
                check(f"{a.tag} {rotulo} {v}: botão “{txt}” abre o formulário certo", pg.locator(f"#mo {alvo}").count(), 1)
                a.fechar()
                if prep: a.nav(v); prep()
        check(f"{a.tag} {rotulo} {v}: sem rolagem lateral", a.J("document.documentElement.scrollWidth<=innerWidth"), True)

def run(pg, tag, mobile, vp):
    a = App(pg, tag, mobile)
    a.carregar(VAZIO)
    percorrer(a, "vazio")
    # modal: registrar venda sem estoque
    a.nav("vendas"); a.fab_ou("main [data-a=vender]") if True else None
    medir(a, "vazio modal Registrar venda")
    pg.click("#mo .empty .ea .btn"); pg.wait_for_timeout(150)
    check(f"{tag} modal sem estoque: botão leva ao cadastro de compra", pg.locator("#mo form[data-s=compra]").count(), 1); a.fechar()
    # estoque com produtos, busca sem resultado
    a.carregar(base(p={"x": prod("x", "Mesa", 500)}))
    a.nav("estoque"); pg.fill("#q", "zzz"); pg.wait_for_timeout(100)
    medir(a, "busca sem resultado")
    # descrição e botão longos (quebra de linha)
    a.nav("geral")
    pg.evaluate("""()=>{const d=document.createElement('section');d.className='card';d.id='teste-longo';d.innerHTML=window.__sb.EmptyState({icone:'alert',titulo:'Título de teste bem comprido para verificar a quebra de linha do estado vazio',
      descricao:'Descrição muito longa para testar a quebra de linha: '+'palavra '.repeat(40)+'e um termoSemEspacosMuitoMuitoMuitoMuitoMuitoLongoQuePrecisaQuebrar.',botao:'Botão com um texto também comprido para testar a quebra',acao:'fechar'});document.querySelector('#view').prepend(d)}""")
    ms = medir(a, "texto longo")
    check(f"{tag} texto longo: botão abaixo e sem vazar a tela", (bool(ms), a.J("document.documentElement.scrollWidth<=innerWidth")), (True, True))
    # com dados: as listas aparecem e nenhum estado vazio indevido
    dados = base(c=CLI, p={"x": prod("x", "Mesa", 500), "v": venda_fiada("v", "Aparador", 900, ["2027-01-10"], data="2026-11-10", custo=600)},
                 b={"b1": {"id": "b1", "nome": "Relógio", "valor": 300, "data": "2026-11-01"}},
                 md={"m1": {"id": "m1", "nome": "Modelo", "titulo": "Título", "desc": "", "preco": 100, "fotos": [], "criado": 1}},
                 an={"a1": {"id": "a1", "titulo": "Anúncio", "desc": "", "preco": 100, "fotos": [], "criado": 1}})
    dados["p"]["x"]["vend"] = "c1"
    a.carregar(dados)
    for v, prep, _ in telas(a):
        a.nav(v)
        if prep: prep()
        n = a.J("[...document.querySelectorAll('.empty')].filter(e=>e.offsetParent).map(e=>e.querySelector('.et').textContent)")
        check(f"{tag} com dados {v}{' (subaba)' if prep else ''}: sem estado vazio indevido", n, [])
    a.nav("geral"); pg.screenshot(path=f"{OUT}/es_{tag}_com_dados.png")

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mob, mini in [("desk1440", {"width": 1440, "height": 900}, False, False), ("desk1440-recolhido", {"width": 1440, "height": 900}, False, True),
                               ("desk1024", {"width": 1024, "height": 768}, False, False), ("mob390", {"width": 390, "height": 844}, True, False),
                               ("mob320", {"width": 320, "height": 640}, True, False)]:
        ctx = b.new_context(viewport=vp, locale="pt-BR", device_scale_factor=2 if mob else 1)
        pg = ctx.new_page(); pg.on("pageerror", lambda e: errors.append("JS " + str(e)) or print("JS", e))
        if mini: pg.add_init_script("try{localStorage.setItem('stokbrik_v1_mini','1')}catch(e){}")
        run(pg, tag, mob, vp)
        if mini: check(f"{tag}: menu lateral estava recolhido", pg.evaluate("document.body.classList.contains('mini')"), True)
        ctx.close()
    b.close()
print("\nFALHAS:", errors or "nenhuma")
raise SystemExit(1 if errors else 0)
