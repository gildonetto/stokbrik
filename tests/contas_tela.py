"""v2.49 — telas de conta no app (modo --contas): criar senha pelo link do e-mail, entrar, esqueci a senha, sair,
e nada de uma conta aparece para outra no mesmo navegador. Servidor e pasta temporários; e-mails fictícios.
Uso: python tests/contas_tela.py   (capturas em tests/screens/ct_*.png)"""
import json, pathlib, re, shutil, socket, sys, tempfile, threading, time, uuid
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import servidor  # noqa: E402
from playwright.sync_api import sync_playwright

OUT = pathlib.Path(__file__).resolve().parent / "screens"; OUT.mkdir(exist_ok=True)
falhas = []
def check(nome, obtido, esperado):
    ok = obtido == esperado
    print(("OK   " if ok else "FALHA ") + f"{nome} -> {obtido!r}" + ("" if ok else f" (esperado {esperado!r})"))
    if not ok: falhas.append(nome)

s = socket.socket(); s.bind(("127.0.0.1", 0)); PORTA = s.getsockname()[1]; s.close()
PASTA = pathlib.Path(tempfile.mkdtemp(prefix="sbk-contas-tela-"))
srv, ct, parar = servidor.criar(PORTA, str(PASTA), host="127.0.0.1", contas=True)
srv.handle_error = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{PORTA}"
def ultimo_link(): return re.search(r"(http\S+/criar-senha#\S+)", ct.correio.enviados[-1]["texto"]).group(1)

erros = []
try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for tag, vp, tema in (("d", {"width": 1280, "height": 860}, "claro"), ("m", {"width": 390, "height": 844}, "escuro")):
            ctx = b.new_context(viewport=vp); pg = ctx.new_page()
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.add_init_script(f"try{{localStorage.setItem('stokbrik_v1_tema','{tema}')}}catch(e){{}}")
            ana = f"ana.{tag}@exemplo.com"; bruno = f"bruno.{tag}@exemplo.com"
            a, link = ct.criar(ana, "Ana")

            # sem sessão: tela de entrar, sem o app por trás
            pg.goto(URL + "/"); pg.wait_for_timeout(300)
            check(f"{tag} sem sessão vai para /entrar", pg.evaluate("location.pathname"), "/entrar")
            check(f"{tag} tela de entrar aparece", pg.locator("#ent h1").inner_text(), "Entrar")
            check(f"{tag} menu e telas do app escondidos", pg.locator("aside.side").is_visible() or pg.locator("main").is_visible(), False)
            check(f"{tag} sem link de cadastro", "criar conta" in pg.inner_text("#ent").lower() or "cadastr" in pg.inner_text("#ent").lower(), False)
            pg.screenshot(path=str(OUT / f"ct_{tag}_entrar.png"), full_page=True)
            check(f"{tag} painel da marca e formulário lado a lado (ou em cima, no celular)", pg.locator("#ent .eside").is_visible() and pg.locator("#ent .ebox").is_visible(), True)
            pg.evaluate("document.documentElement.dataset.tema=document.documentElement.dataset.tema==='escuro'?'claro':'escuro'"); pg.wait_for_timeout(100)
            pg.screenshot(path=str(OUT / f"ct_{tag}_entrar_outro_tema.png"), full_page=True)
            pg.evaluate(f"document.documentElement.dataset.tema='{tema}'")
            # contraste do texto do painel e do formulário (WCAG AA)
            cr = pg.evaluate("""()=>{const L=c=>{const m=c.match(/[\d.]+/g).map(Number).slice(0,3).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*m[0]+.7152*m[1]+.0722*m[2]};
              const r=(a,b)=>{const x=L(a),y=L(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05)};const bg=getComputedStyle(document.querySelector('#ent .eside')).backgroundColor,mb=getComputedStyle(document.querySelector('#ent')).backgroundColor;
              const els=[...document.querySelectorAll('#ent .ehero h2,#ent .ehero p,#ent .efeat span')].filter(e=>e.offsetParent).map(e=>r(getComputedStyle(e).color,bg));
              els.push(r(getComputedStyle(document.querySelector('#ent .esub')).color,mb),r(getComputedStyle(document.querySelector('#ent .efoot')).color,mb));return Math.min(...els)}""")
            check(f"{tag} contraste mínimo ≥ 4,5:1", cr >= 4.5, True)

            # link do e-mail: criar senha
            pg.goto(link); pg.wait_for_timeout(400)
            check(f"{tag} código some da barra de endereço", pg.evaluate("location.href"), URL + "/criar-senha")
            check(f"{tag} tela de criar senha com o e-mail", (pg.locator("#ent h1").inner_text(), pg.input_value("#entF [name=email]")), ("Crie sua senha", ana))
            pg.screenshot(path=str(OUT / f"ct_{tag}_criar.png"), full_page=True)
            pg.fill("#entF [name=senha]", "curta"); pg.fill("#entF [name=senha2]", "curta"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(150)
            check(f"{tag} senha curta: aviso", "8 caracteres" in pg.inner_text("#entF .err"), True)
            pg.fill("#entF [name=senha]", "senha-da-ana-1"); pg.fill("#entF [name=senha2]", "outra-coisa"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(150)
            check(f"{tag} senhas diferentes: aviso", pg.inner_text("#entF .err"), "As duas senhas não são iguais.")
            pg.click("#entF [data-ver]"); check(f"{tag} mostrar senha", pg.get_attribute("#entF [name=senha]", "type"), "text")
            pg.fill("#entF [name=senha2]", "senha-da-ana-1"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(900)
            check(f"{tag} senha criada: app abre", (pg.evaluate("location.pathname"), pg.locator("#ent").count(), pg.evaluate("document.body.dataset.v") is not None), ("/", 0, True))
            check(f"{tag} chaves locais da Ana separadas", pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('stokbrik_v1_c')).every(k=>k.startsWith('stokbrik_v1_c'+window.STOKBRIK_SERVIDOR.conta))"), True)

            # grava algo e confere que chegou na conta certa
            tid = "t" + uuid.uuid4().hex[:8]
            ct.banco(a["id"]).gravar(uuid.uuid4().hex, f"tp_{tid}", {"k": "tp", "v": {"id": tid, "nome": "Cadeira da Ana", "cat": "Móveis", "custoRef": 2000, "precoRef": 2600}}, 0, "teste")
            pg.goto(URL + "/#precos"); pg.wait_for_timeout(900)
            check(f"{tag} Ana vê o produto da conta dela", "Cadeira da Ana" in pg.inner_text("#view"), True)
            sync = pg.inner_text("#sync") if tag == "d" else ""
            if tag == "d": check(f"{tag} rodapé: salvo na sua conta / conectando", any(x in sync for x in ("Salvo na sua conta", "Conectando", "Conta sem dados")), True)
            # aba Minha conta: pelo menu lateral (computador) ou pelo Mais (celular)
            if tag == "d":
                loja = pg.evaluate("(window.__sb.S().cfg.loja||'').trim()||'Minha loja'")
                check(f"{tag} menu lateral sem o grupo Conta", pg.locator("#nav [data-v=conta]").count(), 0)
                check(f"{tag} rodapé: só a loja (sem backup, restaurar, novidades)", [pg.locator(f".sfoot>button[data-a={x}]").is_visible() for x in ("exportar","importar","notas")] + [pg.locator(".sfoot>.sync").is_visible()], [False]*4)
                check(f"{tag} rodapé: loja com nome e status embaixo", (pg.locator("#pfLoja").inner_text(), any(x in pg.inner_text("#pfSub") for x in ("Salvo na sua conta", "Conectando", "Conta sem dados"))), (loja, True))
                pg.click(".sfoot .usr")
            else:
                pg.goto(URL + "/#inicio"); pg.wait_for_timeout(500); pg.click("#avBtn"); pg.wait_for_timeout(200)
                check(f"{tag} perfil: sem 'Conectar ao computador'", pg.locator("#mo [data-a=srvPin]").count(), 0)
                pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(150)
                pg.click("#tabbar [data-a=mais]"); pg.wait_for_timeout(250)
                check(f"{tag} Mais: grupo Conta com Minha conta", pg.locator("#mo [data-v=conta]").count(), 1)
                pg.click("#mo [data-v=conta]")
            pg.wait_for_timeout(700)
            check(f"{tag} aba Minha conta abre", pg.evaluate("document.body.dataset.v"), "conta")
            v = pg.inner_text("#view")
            check(f"{tag} mostra e-mail, conta ativa e um aparelho", (ana in v, "Ativa" in v, "Só este aparelho" in v), (True, True, True))
            check(f"{tag} aba: Seus dados (backup, restaurar) e Novidades", [pg.locator(f"#{c} [data-a={x}]").count() for c, x in (("contaDados","exportar"),("contaDados","importar"),("contaSobre","notas"))], [1,1,1])
            if tag == "d": check(f"{tag} rodapé: loja marcada com a aba aberta", pg.locator(".sfoot .usr").get_attribute("aria-current"), "page")
            # renomear a loja pela aba
            pg.click("#contaLoja [data-a=perfil]"); pg.wait_for_timeout(200)
            check(f"{tag} renomear: janela com o nome atual", pg.locator("#mo h2").inner_text(), "Renomear loja")
            pg.fill("#fm [name=loja]", "Loja da Ana"); pg.click("#mo .btn.pri"); pg.wait_for_timeout(500)
            check(f"{tag} renomeada: título e cartão", (pg.locator("#view h1").first.inner_text() if tag == "d" else pg.locator("#view .mhd h1").inner_text(), "Loja da Ana" in pg.inner_text("#contaLoja")), ("Loja da Ana", True))
            if tag == "d": check(f"{tag} renomeada: rodapé e trilha", (pg.inner_text("#pfLoja"), pg.inner_text("#crumb b")), ("Loja da Ana", "Loja da Ana"))
            check(f"{tag} renomeada: salvo na conta", any(d["k"] == "cfg" and d["v"].get("loja") == "Loja da Ana" for d in ct.banco(a["id"]).estado()["docs"]), True)
            pg.screenshot(path=str(OUT / f"ct_{tag}_conta.png"), full_page=True)
            # trocar senha (com outra sessão aberta, que deve cair)
            outro = ct.entrar(ana, "senha-da-ana-1", "10.0.0.9")[2]
            pg.evaluate("()=>{window.__sb&&0}"); pg.reload(); pg.wait_for_timeout(1200)
            check(f"{tag} conta dois aparelhos", "2 aparelhos" in pg.inner_text("#view"), True)
            pg.click("#view [data-a=contaSenha]"); pg.wait_for_timeout(200)
            pg.fill("#fm [name=atual]", "errada-000"); pg.fill("#fm [name=nova]", "senha-nova-ana"); pg.fill("#fm [name=nova2]", "senha-nova-ana"); pg.click("#mo [data-a=contaSenhaOk]"); pg.wait_for_timeout(600)
            check(f"{tag} trocar senha: atual errada", pg.inner_text("#ferr"), "A senha atual não confere.")
            pg.fill("#fm [name=atual]", "senha-da-ana-1"); pg.click("#mo [data-a=contaSenhaOk]"); pg.wait_for_timeout(900)
            check(f"{tag} trocar senha: aviso e o outro aparelho saiu", ("outro aparelho saiu" in pg.inner_text("#toast"), ct.sessao(outro)), (True, None))
            check(f"{tag} trocar senha: este aparelho continua", pg.evaluate("location.pathname"), "/")
            outro = ct.entrar(ana, "senha-nova-ana", "10.0.0.9")[2]; pg.reload(); pg.wait_for_timeout(1200)
            pg.click("#view [data-a=contaSairOutros]"); pg.wait_for_timeout(800)
            check(f"{tag} sair dos outros aparelhos", (ct.sessao(outro), "Só este aparelho" in pg.inner_text("#view")), (None, True))
            ct.definir_senha(link_t := ct.link(a["id"], "redefinir").split("#", 1)[1], "senha-da-ana-1", "127.0.0.1")
            pg.goto(URL + "/entrar"); pg.wait_for_timeout(400); pg.fill("#entF [name=email]", ana); pg.fill("#entF [name=senha]", "senha-da-ana-1"); pg.keyboard.press("Enter"); pg.wait_for_timeout(900)
            pg.goto(URL + "/#conta"); pg.wait_for_timeout(700)
            pg.click("#view [data-a=contaSair]")
            pg.wait_for_timeout(700)
            check(f"{tag} sair: volta para /entrar", pg.evaluate("location.pathname"), "/entrar")
            check(f"{tag} sair: aviso 'Você saiu da conta'", "Você saiu da conta" in pg.inner_text("#ent .ebox"), True)
            check(f"{tag} sair: nada da conta fica no navegador", pg.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('stokbrik_v1_c')).length"), 0)

            # senha errada
            pg.fill("#entF [name=email]", ana); pg.fill("#entF [name=senha]", "errada-123"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(400)
            check(f"{tag} senha errada: mensagem", pg.inner_text("#entF .err").startswith("E-mail ou senha incorretos."), True)
            pg.screenshot(path=str(OUT / f"ct_{tag}_erro.png"), full_page=True)

            # esqueci
            pg.click("#entEsq"); pg.wait_for_timeout(150)
            check(f"{tag} esqueci: e-mail já preenchido", pg.input_value("#entF [name=email]"), ana)
            n = len(ct.correio.enviados); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(400)
            check(f"{tag} esqueci: aviso e volta para entrar", ("enviamos um link" in pg.inner_text("#ent .eav"), pg.locator("#ent h1").inner_text()), (True, "Entrar"))
            check(f"{tag} esqueci: e-mail de redefinir", (len(ct.correio.enviados) - n, "redefinir" in ct.correio.enviados[-1]["assunto"]), (1, True))
            pg.screenshot(path=str(OUT / f"ct_{tag}_esqueci.png"), full_page=True)
            pg.goto(ultimo_link()); pg.wait_for_timeout(400)
            check(f"{tag} redefinir: título", pg.locator("#ent h1").inner_text(), "Crie uma senha nova")
            pg.fill("#entF [name=senha]", "nova-senha-ana"); pg.fill("#entF [name=senha2]", "nova-senha-ana"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(900)
            check(f"{tag} redefinida: app abre", pg.evaluate("location.pathname"), "/")
            pg.goto(ultimo_link()); pg.wait_for_timeout(400)
            check(f"{tag} link usado: explica e oferece link novo", (pg.locator("#ent h1").inner_text(), pg.locator("#entNovo").count()), ("Link inválido", 1))

            # outra conta no mesmo navegador não vê nada da Ana
            bb, lb = ct.criar(bruno); pg.goto(lb); pg.wait_for_timeout(400)
            pg.fill("#entF [name=senha]", "senha-do-bruno"); pg.fill("#entF [name=senha2]", "senha-do-bruno"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(900)
            check(f"{tag} Bruno entra na conta dele", pg.evaluate("window.STOKBRIK_SERVIDOR.email"), bruno)
            check(f"{tag} Bruno não vê o produto da Ana", "Cadeira da Ana" in json.dumps(pg.evaluate("window.__sb.S().tp")), False)

            # entrar normal
            pg.evaluate("fetch('/api/conta/sair',{method:'POST',headers:{'X-StokBriK':'1','Content-Type':'application/json'},body:'{}'})"); pg.wait_for_timeout(200)
            pg.goto(URL + "/entrar"); pg.wait_for_timeout(300)
            pg.fill("#entF [name=email]", ana.upper()); pg.fill("#entF [name=senha]", "nova-senha-ana"); pg.keyboard.press("Enter"); pg.wait_for_timeout(900)
            check(f"{tag} entra com e-mail e senha (Enter)", (pg.evaluate("location.pathname"), pg.evaluate("window.STOKBRIK_SERVIDOR.email")), ("/", ana))

            # conta pausada
            ct.status(a["id"], "suspensa"); pg.reload(); pg.wait_for_timeout(1200)
            check(f"{tag} pausada: aviso ao abrir", pg.locator("#mo h2, #mo h3, #mo .mh").first.inner_text().strip() if pg.locator("#mo").is_visible() else "", "Conta pausada")
            check(f"{tag} pausada: sem aviso falso de 'sem conexão'", "Sem conexão" in (pg.inner_text("#toast") if pg.locator("#toast.on").count() else ""), False)
            pg.screenshot(path=str(OUT / f"ct_{tag}_pausada.png"))
            ct.status(a["id"], "ativa")
            # sessão encerrada em outro aparelho com um formulário aberto: não derruba o formulário
            pg.reload(); pg.wait_for_timeout(900)
            if not pg.locator("#mo").is_hidden(): pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(150)
            pg.evaluate("()=>{const b=document.createElement('button');b.dataset.a='perfil';document.querySelector('#view').appendChild(b);b.click();b.remove()}"); pg.wait_for_timeout(250)
            check(f"{tag} formulário aberto", pg.locator("#mo").is_visible(), True)
            with ct.lock: ct.c.execute("DELETE FROM sessoes WHERE conta=?", (a["id"],))
            pg.evaluate("()=>{Object.defineProperty(document,'visibilityState',{value:'visible',configurable:true});document.dispatchEvent(new Event('visibilitychange'))}"); pg.wait_for_timeout(1200)
            check(f"{tag} sessão caiu: formulário continua aberto", (pg.evaluate("location.pathname"), pg.locator("#mo").is_visible()), ("/", True))
            pg.click("#mo [data-a=fechar]"); pg.wait_for_timeout(1500)
            check(f"{tag} ao fechar o formulário: vai para entrar", pg.evaluate("location.pathname"), "/entrar")
            check(f"{tag} aviso de sessão terminada", "Sua sessão terminou" in pg.inner_text("#ent .ebox"), True)
            pg.screenshot(path=str(OUT / f"ct_{tag}_sessao.png"), full_page=True)
            # sem internet: aviso na tela e no envio
            ctx.set_offline(True); pg.evaluate("dispatchEvent(new Event('offline'))"); pg.wait_for_timeout(200)
            check(f"{tag} sem internet: aviso aparece", "sem internet" in pg.inner_text("#ent .ebox"), True)
            pg.fill("#entF [name=email]", ana); pg.fill("#entF [name=senha]", "senha-da-ana-1"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(200)
            check(f"{tag} sem internet: não tenta, a faixa explica (sem repetir)", (pg.inner_text("#entF .err"), pg.locator("#ent .enet").count(), pg.evaluate("location.pathname")), ("", 1, "/entrar"))
            pg.screenshot(path=str(OUT / f"ct_{tag}_offline.png"), full_page=True)
            ctx.set_offline(False); pg.evaluate("dispatchEvent(new Event('online'))"); pg.wait_for_timeout(200)
            check(f"{tag} internet voltou: aviso some", pg.locator("#ent .enet").count(), 0)
            # entrando…: o botão mostra o carregamento até trocar de página
            orig = ct.entrar; ct.entrar = lambda *a_, **k_: (time.sleep(0.8), orig(*a_, **k_))[1]  # servidor lento de propósito
            pg.fill("#entF [name=senha]", "nova-senha-ana"); pg.click("#entF button[type=submit]"); pg.wait_for_timeout(150)
            check(f"{tag} botão mostra 'Entrando…'", (pg.inner_text("#entF button[type=submit]"), pg.get_attribute("#entF button[type=submit]", "aria-busy")), ("Entrando…", "true"))
            pg.wait_for_timeout(1800); ct.entrar = orig
            check(f"{tag} entrou", (pg.evaluate("location.pathname"), pg.inner_text("#entF .err") if pg.locator("#entF .err").count() else ""), ("/", ""))
            check(f"{tag} rolagem lateral nas telas de conta", pg.evaluate("document.documentElement.scrollWidth>innerWidth"), False)
            ctx.close()
        b.close()
finally:
    srv.shutdown(); parar.set(); srv.server_close(); shutil.rmtree(PASTA, ignore_errors=True)

check("sem erros de JavaScript", erros, [])
print("\nFALHAS:", ", ".join(falhas) if falhas else "nenhuma")
sys.exit(1 if falhas else 0)
