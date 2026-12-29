"""v2.49 — contas de clientes no servidor (modo --contas): login próprio, um banco por conta, links de senha de uso único,
limite de tentativas, suspensão e proteção contra gravar na conta errada. Pasta temporária e e-mails fictícios.
Uso: python tests/contas.py"""
import http.client, json, pathlib, re, shutil, socket, sys, tempfile, threading, time, uuid
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import servidor  # noqa: E402

falhas = []
def check(nome, obtido, esperado):
    ok = obtido == esperado
    print(("OK   " if ok else "FALHA ") + f"{nome} -> {obtido!r}" + ("" if ok else f" (esperado {esperado!r})"))
    if not ok: falhas.append(nome)

def porta_livre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

PASTA = pathlib.Path(tempfile.mkdtemp(prefix="sbk-contas-"))
PORTA = porta_livre()
srv, ct, parar = servidor.criar(PORTA, str(PASTA), host="127.0.0.1", contas=True)
srv.handle_error = lambda *a: None  # sondas externas na porta (ruído)
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOST = f"127.0.0.1:{PORTA}"

def req(metodo, caminho, corpo=None, cookie=None, conta=None, hdr=None, sem_x=False):
    c = http.client.HTTPConnection("127.0.0.1", PORTA, timeout=10)
    h = {"Host": HOST}
    if not sem_x: h["X-StokBriK"] = "1"
    if corpo is not None: h["Content-Type"] = "application/json"
    if cookie: h["Cookie"] = "sbk_sessao=" + cookie
    if conta: h["X-StokBriK-Conta"] = conta
    h.update(hdr or {})
    c.request(metodo, caminho, body=json.dumps(corpo) if corpo is not None else None, headers=h)
    r = c.getresponse(); b = r.read(); c.close()
    try: j = json.loads(b)
    except ValueError: j = b.decode("utf-8", "replace")
    ck = None
    for k, v in r.getheaders():
        if k.lower() == "set-cookie": ck = v
    return r.status, j, ck

def token_de(ck):
    m = re.match(r"sbk_sessao=([^;]*)", ck or ""); return m.group(1) if m else None
def link_t(link): return link.split("#", 1)[1]
def ultimo_link(): return re.search(r"(http\S+/criar-senha#\S+)", ct.correio.enviados[-1]["texto"]).group(1)

def gravar(cookie, conta, nome):
    pid = uuid.uuid4().hex[:10]
    return req("POST", "/api/gravar", {"op": uuid.uuid4().hex, "id": f"p_{pid}", "body": {"k": "p", "v": {"id": pid, "nome": nome}}, "base": 0}, cookie, conta)

try:
    # ---------- sem sessão ----------
    st, html, _ = req("GET", "/", sem_x=True)
    check("página abre sem sessão", st, 200)
    cfg = json.loads(re.search(r"window.STOKBRIK_SERVIDOR=(\{.*?\});", html).group(1))
    check("app sabe que é modo contas e não tem conta", (cfg.get("contas"), cfg.get("conta")), (True, None))
    check("tela /entrar é o app", req("GET", "/entrar", sem_x=True)[0], 200)
    st, j, _ = req("GET", "/api/estado")
    check("dados sem sessão: 401 pedindo login", (st, j.get("login")), (401, True))
    check("eventos sem sessão: 401", req("GET", "/api/eventos")[0], 401)
    check("pareamento por PIN fechado", req("POST", "/api/parear", {"pin": "123456"})[0], 404)
    check("trocar senha sem sessão: 401", req("POST", "/api/conta/trocar-senha", {"atual": "x", "nova": "yyyyyyyy"})[0], 401)
    check("sair dos outros sem sessão: 401", req("POST", "/api/conta/sair-outros", {})[0], 401)
    check("sem cabeçalho X-StokBriK: recusado", req("POST", "/api/conta/entrar", {"email": "a@a.com", "senha": "x"}, sem_x=True)[0], 403)
    check("origem de outro site: recusada", req("POST", "/api/conta/entrar", {"email": "a@a.com", "senha": "x"}, hdr={"Origin": "https://malicioso.example"})[0], 403)

    # ---------- conta criada pelo dono ----------
    a, link_a = ct.criar("Ana@Exemplo.com", "Ana")
    check("conta nasce pendente, e-mail minúsculo", (a["status"], a["email"], a["temSenha"]), ("pendente", "ana@exemplo.com", False))
    check("e-mail de boas-vindas enviado (DEV: só registrado)", (ct.correio.enviados[-1]["para"], "crie sua senha" in ct.correio.enviados[-1]["assunto"]), ("ana@exemplo.com", True))
    check("e-mail leva link, nunca senha", ultimo_link() == link_a and "senha:" not in ct.correio.enviados[-1]["texto"].lower(), True)
    check("gravado em emails.jsonl", (PASTA / "emails.jsonl").exists(), True)
    a2, _ = ct.criar("ana@exemplo.com"); check("criar de novo não duplica", (a2["id"] == a["id"], len(ct.listar())), (True, 1))
    link_a = ultimo_link()  # o segundo criar trocou o link: só o mais novo vale
    st, j, _ = req("POST", "/api/conta/entrar", {"email": "ana@exemplo.com", "senha": "qualquer123"})
    st2, j2, _ = req("POST", "/api/conta/entrar", {"email": "nao-existe@exemplo.com", "senha": "qualquer123"})
    check("conta sem senha e e-mail inexistente: mesma resposta (não revela quem comprou)", (st, j, "link do e-mail" in j["erro"]), (st2, j2, True))

    st, j, _ = req("POST", "/api/conta/link", {"t": link_t(link_a)}); check("link válido mostra o e-mail", (st, j.get("email")), (200, "ana@exemplo.com"))
    check("link inventado: 410", req("POST", "/api/conta/link", {"t": "x" * 43})[0], 410)
    st, j, _ = req("POST", "/api/conta/senha", {"t": link_t(link_a), "senha": "curta"}); check("senha curta recusada", st, 400)
    st, j, ck = req("POST", "/api/conta/senha", {"t": link_t(link_a), "senha": "senha-da-ana-1"})
    check("senha criada e já entra", (st, bool(token_de(ck))), (200, True))
    check("cookie HttpOnly e SameSite=Lax", ("HttpOnly" in ck, "SameSite=Lax" in ck), (True, True))
    ta = token_de(ck)
    check("conta fica ativa", ct.por_email("ana@exemplo.com")["status"], "ativa")
    check("link não vale duas vezes", req("POST", "/api/conta/senha", {"t": link_t(link_a), "senha": "outra-senha-99"})[0], 410)
    check("senha guardada embaralhada (scrypt)", ct.c.execute("SELECT senha FROM contas WHERE id=?", (a["id"],)).fetchone()[0].startswith("scrypt$"), True)

    st, html, _ = req("GET", "/", cookie=ta, sem_x=True)
    cfg = json.loads(re.search(r"window.STOKBRIK_SERVIDOR=(\{.*?\});", html).group(1))
    check("página com sessão traz a conta", (cfg.get("conta"), cfg.get("email")), (a["id"], "ana@exemplo.com"))
    st, j, _ = req("GET", "/api/conta/eu", cookie=ta); check("conta/eu", (st, j.get("email"), j.get("status")), (200, "ana@exemplo.com", "ativa"))

    # ---------- dados separados ----------
    check("Ana grava", gravar(ta, a["id"], "Luminária da Ana")[0], 200)
    b, link_b = ct.criar("bruno@exemplo.com")
    st, j, ck = req("POST", "/api/conta/senha", {"t": link_t(link_b), "senha": "senha-do-bruno"}); tb = token_de(ck)
    st, j, _ = req("GET", "/api/estado", cookie=tb, conta=b["id"])
    check("Bruno não vê nada da Ana", (st, j["docs"]), (200, []))
    gravar(tb, b["id"], "Poltrona do Bruno")
    nomes = lambda t, c: [d["v"]["nome"] for d in req("GET", "/api/estado", cookie=t, conta=c)[1]["docs"]]
    check("Ana vê só o dela", nomes(ta, a["id"]), ["Luminária da Ana"])
    check("Bruno vê só o dele", nomes(tb, b["id"]), ["Poltrona do Bruno"])
    check("um arquivo de banco por conta", sorted(p.name for p in (PASTA / "contas").iterdir()), sorted([a["id"], b["id"]]))

    # ---------- mesma conexão, pedidos de pessoas diferentes (o túnel reaproveita conexões) ----------
    cx = http.client.HTTPConnection("127.0.0.1", PORTA, timeout=10)
    def mesma(cookie, conta):
        h = {"Host": HOST, "X-StokBriK": "1"}
        if cookie: h["Cookie"] = "sbk_sessao=" + cookie; h["X-StokBriK-Conta"] = conta
        cx.request("GET", "/api/conta/eu", headers=h); r = cx.getresponse(); j = json.loads(r.read()); return r.status, j.get("email")
    check("mesma conexão: sem cookie, Ana, Bruno, sem cookie", [mesma(None, None), mesma(ta, a["id"]), mesma(tb, b["id"]), mesma(None, None)],
          [(401, None), (200, "ana@exemplo.com"), (200, "bruno@exemplo.com"), (401, None)])
    cx.close()

    # ---------- conta trocada no mesmo navegador ----------
    st, j, _ = gravar(tb, a["id"], "fila da Ana enviada com o cookie do Bruno")
    check("página da Ana com cookie do Bruno: recusa (contaMudou)", (st, j.get("contaMudou")), (409, True))
    check("nada entrou na conta do Bruno", nomes(tb, b["id"]), ["Poltrona do Bruno"])
    check("sem o id da conta: recusa", req("GET", "/api/estado", cookie=ta)[0], 409)

    # ---------- entrar ----------
    st, j, _ = req("POST", "/api/conta/entrar", {"email": "ana@exemplo.com", "senha": "errada-123"})
    st2, j2, _ = req("POST", "/api/conta/entrar", {"email": "ninguem@exemplo.com", "senha": "errada-123"})
    check("senha errada e e-mail inexistente: mesma mensagem", (st, st2, j["erro"] == j2["erro"], j["erro"].startswith("E-mail ou senha incorretos.")), (401, 401, True, True))
    st, j, ck = req("POST", "/api/conta/entrar", {"email": " ANA@exemplo.com ", "senha": "senha-da-ana-1"})
    check("entra com e-mail em maiúsculas e espaços", (st, bool(token_de(ck))), (200, True))
    ta2 = token_de(ck)
    st, j, ck = req("POST", "/api/conta/sair", {}, cookie=ta2)
    check("sair apaga o cookie", (st, "Max-Age=0" in ck), (200, True))
    check("sessão encerrada não vale", req("GET", "/api/conta/eu", cookie=ta2)[0], 401)
    for _ in range(8): req("POST", "/api/conta/entrar", {"email": "bruno@exemplo.com", "senha": "chute-errado"})
    st, j, _ = req("POST", "/api/conta/entrar", {"email": "bruno@exemplo.com", "senha": "senha-do-bruno"})
    check("8 erros seguidos: bloqueia o e-mail por um tempo (mesmo com a senha certa)", st, 429)
    ct.lim.limpa("entrar:bruno@exemplo.com")

    # ---------- esqueci a senha ----------
    n = len(ct.correio.enviados)
    st, j, _ = req("POST", "/api/conta/esqueci", {"email": "ninguem@exemplo.com"})
    st2, j2, _ = req("POST", "/api/conta/esqueci", {"email": "ana@exemplo.com"})
    check("esqueci: mesma resposta exista ou não", (st, j, st2), (200, j2, 200))
    check("esqueci: só a conta existente recebe e-mail", (len(ct.correio.enviados) - n, ct.correio.enviados[-1]["para"], "redefinir" in ct.correio.enviados[-1]["assunto"]), (1, "ana@exemplo.com", True))
    st, j, ck = req("POST", "/api/conta/senha", {"t": link_t(ultimo_link()), "senha": "nova-senha-da-ana"})
    check("senha redefinida", st, 200)
    check("trocar a senha encerra as sessões antigas", req("GET", "/api/conta/eu", cookie=ta)[0], 401)
    ta = token_de(ck)
    check("senha antiga não entra mais", req("POST", "/api/conta/entrar", {"email": "ana@exemplo.com", "senha": "senha-da-ana-1"})[0], 401)
    for _ in range(4): req("POST", "/api/conta/esqueci", {"email": "ana@exemplo.com"})
    check("esqueci: no máximo 3 e-mails por hora", sum(1 for m in ct.correio.enviados if m["para"] == "ana@exemplo.com" and "redefinir" in m["assunto"]), 3)

    # ---------- conta pausada / encerrada ----------
    ct.status(a["id"], "suspensa", "teste")
    st, j, _ = req("GET", "/api/estado", cookie=ta, conta=a["id"]); check("suspensa: ainda vê os dados", (st, len(j["docs"])), (200, 1))
    st, j, _ = gravar(ta, a["id"], "não pode"); check("suspensa: não grava (402)", (st, j.get("suspensa")), (402, True))
    check("suspensa: não restaura backup", req("POST", "/api/restaurar", {"p": {}}, cookie=ta, conta=a["id"])[0], 402)
    ct.status(a["id"], "ativa"); check("reativada: grava de novo", gravar(ta, a["id"], "voltou")[0], 200)
    ct.status(b["id"], "cancelada")
    check("cancelada: sessão deixa de valer", req("GET", "/api/conta/eu", cookie=tb)[0], 401)
    st, j, _ = req("POST", "/api/conta/entrar", {"email": "bruno@exemplo.com", "senha": "senha-do-bruno"})
    check("cancelada: não entra", (st, "encerrada" in j["erro"]), (403, True))
    c, _ = ct.criar("bruno@exemplo.com", origem="convite")
    check("convidado de novo: conta volta a ativa", ct.por_id(b["id"])["status"], "ativa")

    # ---------- script do dono ----------
    import subprocess
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parent.parent / "scripts" / "contas-admin.py"), "--dados", str(PASTA), "--base", f"http://{HOST}", "criar", "carla@exemplo.com", "--sem-email"], capture_output=True, text=True, encoding="utf-8")
    check("contas-admin criar mostra o link", ("criar-senha#" in r.stdout, r.returncode), (True, 0))
    r = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parent.parent / "scripts" / "contas-admin.py"), "--dados", str(PASTA), "listar"], capture_output=True, text=True, encoding="utf-8")
    check("contas-admin listar", ("carla@exemplo.com" in r.stdout and "ana@exemplo.com" in r.stdout), True)

    # ---------- rede local: o cabeçalho do Cloudflare é ignorado (ninguém escapa dos limites inventando um IP) ----------
    for i in range(30): req("POST", "/api/conta/entrar", {"email": f"x{i}@exemplo.com", "senha": "errada-1"}, hdr={"CF-Connecting-IP": f"203.0.113.{i}"})
    check("rede local: 30 erros com IPs inventados ainda contam juntos", req("POST", "/api/conta/entrar", {"email": "ana@exemplo.com", "senha": "nova-senha-da-ana"}, hdr={"CF-Connecting-IP": "198.51.100.7"})[0], 429)

    # ---------- modo público (pelo túnel): limites por visitante e cookie seguro ----------
    P3 = tempfile.mkdtemp(prefix="sbk-contas-pub-"); pp = porta_livre()
    s3, ct3, p3 = servidor.criar(pp, P3, host="127.0.0.1", publico="https://app.teste", contas=True); s3.handle_error = lambda *a: None
    threading.Thread(target=s3.serve_forever, daemon=True).start()
    def rp(caminho, corpo, ip):
        cx = http.client.HTTPConnection("127.0.0.1", pp, timeout=10)
        cx.request("POST", caminho, body=json.dumps(corpo), headers={"Host": "app.teste", "Origin": "https://app.teste", "X-StokBriK": "1", "Content-Type": "application/json", "CF-Connecting-IP": ip})
        r = cx.getresponse(); r.read(); ck = r.getheader("Set-Cookie"); cx.close(); return r.status, ck
    d, ld = ct3.criar("dani@exemplo.com"); ct3.definir_senha(link_t(ld), "senha-da-dani", "127.0.0.1")
    for i in range(30): rp("/api/conta/entrar", {"email": f"y{i}@exemplo.com", "senha": "errada-1"}, "203.0.113.50")
    check("público: o visitante que errou 30 vezes fica bloqueado", rp("/api/conta/entrar", {"email": "dani@exemplo.com", "senha": "senha-da-dani"}, "203.0.113.50")[0], 429)
    st, ck = rp("/api/conta/entrar", {"email": "dani@exemplo.com", "senha": "senha-da-dani"}, "198.51.100.9")
    check("público: outro visitante entra normalmente", st, 200)
    check("público: cookie __Host- com Secure", (ck or "").startswith("__Host-sbk=") and "Secure" in ck and "HttpOnly" in ck, True)
    for i in range(10): rp("/api/conta/esqueci", {"email": f"z{i}@exemplo.com"}, "203.0.113.60")
    n3 = len(ct3.correio.enviados); rp("/api/conta/esqueci", {"email": "dani@exemplo.com"}, "198.51.100.10")
    check("público: 'esqueci' de outro visitante ainda envia o e-mail", len(ct3.correio.enviados) - n3, 1)
    s3.shutdown(); p3.set(); s3.server_close(); shutil.rmtree(P3, ignore_errors=True)

    # ---------- o modo antigo não muda ----------
    P2 = tempfile.mkdtemp(prefix="sbk-sem-contas-"); po = porta_livre()
    s2, b2, p2 = servidor.criar(po, P2, host="127.0.0.1"); threading.Thread(target=s2.serve_forever, daemon=True).start()
    cx = http.client.HTTPConnection("127.0.0.1", po, timeout=10); cx.request("GET", "/api/estado", headers={"Host": f"127.0.0.1:{po}", "X-StokBriK": "1"})
    check("sem --contas: computador local continua entrando direto", cx.getresponse().status, 200)
    s2.shutdown(); p2.set(); s2.server_close()
finally:
    srv.shutdown(); parar.set(); srv.server_close()
    shutil.rmtree(PASTA, ignore_errors=True)

print("\nFALHAS:", ", ".join(falhas) if falhas else "nenhuma")
sys.exit(1 if falhas else 0)
