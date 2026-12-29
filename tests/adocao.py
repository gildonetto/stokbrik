"""v2.50.4 — adotar o banco único como conta do dono (scripts/adotar-banco.py) e isolamento entre contas.
Só dados FICTÍCIOS em pasta temporária. Uso: python tests/adocao.py"""
import http.client, importlib.util, json, pathlib, re, shutil, socket, sys, tempfile, threading, uuid
RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import servidor  # noqa: E402
sp = importlib.util.spec_from_file_location("adotar", RAIZ / "scripts" / "adotar-banco.py"); adotar = importlib.util.module_from_spec(sp); sp.loader.exec_module(adotar)

falhas = []
def check(nome, obtido, esperado):
    ok = obtido == esperado
    print(("OK   " if ok else "FALHA ") + f"{nome} -> {obtido!r}" + ("" if ok else f" (esperado {esperado!r})"))
    if not ok: falhas.append(nome)

PASTA = pathlib.Path(tempfile.mkdtemp(prefix="sbk-adocao-"))
# 1) banco único antigo, com registros, um excluído e revisões
velho = servidor.Banco(PASTA)
# mesma API que o servidor usa: gravar(op, id_, body, base, por)
def g(i, nome, base=0):
    r = velho.gravar(uuid.uuid4().hex, f"p_{i}", {"k": "p", "v": {"id": str(i), "nome": nome}}, base, "teste"); assert r[0] == 200, r
for i in range(6): g(i, f"Produto fictício {i}")
g(0, "Produto fictício 0 (editado)", 1)
assert velho.gravar(uuid.uuid4().hex, "p_5", None, 1, "teste")[0] == 200  # um excluído (tem que ser preservado)
velho.c.close()
(PASTA / "emails.jsonl").write_text("")
original = (PASTA / "stokbrik.db").read_bytes()
antes = adotar.conteudo(PASTA / "stokbrik.db")

# 2) adoção
check("simulação não cria nada", (adotar.adotar(PASTA, "dono@exemplo.com", simular=True)[0], (PASTA / "contas.db").exists()), (None, False))
r, vivos, apagados = adotar.adotar(PASTA, "Dono@Exemplo.com", "Dono", log=lambda t: None)
conta, link = r
destino = PASTA / "contas" / conta["id"] / "stokbrik.db"
check("5 registros vivos adotados", (sum(vivos.values()), vivos, apagados), (5, {"p": 5}, 1))
check("cópia idêntica ao original, tabela a tabela", adotar.conteudo(destino) == antes, True)
check("banco original intacto", (PASTA / "stokbrik.db").read_bytes() == original or adotar.conteudo(PASTA / "stokbrik.db") == antes, True)
check("conta do dono nasce pendente com link de senha", (conta["email"], conta["status"], bool(link)), ("dono@exemplo.com", "pendente", True))
try:
    adotar.adotar(PASTA, "dono@exemplo.com", log=lambda t: None); check("segunda adoção recusada", "não recusou", "SystemExit")
except SystemExit: check("segunda adoção recusada (não sobrescreve)", True, True)
check("dados da cópia seguem iguais após a recusa", adotar.conteudo(destino) == antes, True)

# 3) servidor em modo contas sobre essa pasta
s = socket.socket(); s.bind(("127.0.0.1", 0)); PORTA = s.getsockname()[1]; s.close()
srv, ct, parar = servidor.criar(PORTA, str(PASTA), host="127.0.0.1", contas=True); srv.handle_error = lambda *a: None
threading.Thread(target=srv.serve_forever, daemon=True).start()
HOST = f"127.0.0.1:{PORTA}"
def req(m, c, corpo=None, cookie=None, conta=None):
    cn = http.client.HTTPConnection("127.0.0.1", PORTA, timeout=10); h = {"Host": HOST, "X-StokBriK": "1"}
    if corpo is not None: h["Content-Type"] = "application/json"
    if cookie: h["Cookie"] = "sbk_sessao=" + cookie
    if conta: h["X-StokBriK-Conta"] = conta
    cn.request(m, c, body=json.dumps(corpo) if corpo is not None else None, headers=h); r = cn.getresponse(); b = r.read(); cn.close()
    ck = next((v for k, v in r.getheaders() if k.lower() == "set-cookie"), None)
    return r.status, json.loads(b or b"null"), ck
def tok(ck): return re.match(r"sbk_sessao=([^;]*)", ck).group(1)
try:
    t = link.split("#", 1)[1]
    st, j, ck = req("POST", "/api/conta/senha", {"t": t, "senha": "senha-ficticia-1"}); check("dono cria a senha", st, 200); td = tok(ck)
    st, j, _ = req("GET", "/api/estado", cookie=td, conta=conta["id"])
    check("dono vê os 5 registros adotados", (st, len(j["docs"])), (200, 5))
    check("edição preservada", [d["v"]["nome"] for d in j["docs"] if d["id"] == "p_0"], ["Produto fictício 0 (editado)"])
    # amigo: conta nova e vazia
    c2, l2 = ct.criar("amigo@exemplo.com", enviar=False)
    st, j, ck = req("POST", "/api/conta/senha", {"t": l2.split("#", 1)[1], "senha": "senha-ficticia-2"}); ta = tok(ck)
    st, j, _ = req("GET", "/api/estado", cookie=ta, conta=c2["id"]); check("amigo não vê nenhum dado do dono", (st, j["docs"]), (200, []))
    st, j, _ = req("GET", "/api/estado", cookie=ta, conta=conta["id"]); check("amigo apresentando o id do dono: recusado", st, 409)
    st, j, _ = req("POST", "/api/gravar", {"op": uuid.uuid4().hex, "id": "p_x", "body": {"k": "p", "v": {"id": "x", "nome": "do amigo"}}, "base": 0}, ta, c2["id"])
    st, j, _ = req("GET", "/api/estado", cookie=td, conta=conta["id"]); check("gravação do amigo não aparece para o dono", ("p_x" in [d["id"] for d in j["docs"]], len(j["docs"])), (False, 5))
    st, j, _ = req("POST", "/api/restaurar", {"docs": []}, ta, c2["id"]); st2, j2, _ = req("GET", "/api/estado", cookie=td, conta=conta["id"])
    check("restaurar do amigo não mexe nos dados do dono", len(j2["docs"]), 5)
    check("rotas do computador fechadas no modo contas", req("GET", "/api/info")[0] in (401, 403, 404), True)
    # cópia diária de fora (deploy/backup.py): uma por conta + registro de contas; restauração testável
    sb = importlib.util.spec_from_file_location("backup", RAIZ / "deploy" / "backup.py"); bk = importlib.util.module_from_spec(sb); sb.loader.exec_module(bk)
    saida = PASTA / "saida"; feitos = bk.copiar_contas(PASTA, saida)
    check("backup diário: contas.db + uma cópia por conta (dono e amigo)", sorted(f[0].parent.name for f in feitos), sorted(["contas", conta["id"], c2["id"]]))
    dono_bk = next(f for f in feitos if f[0].parent.name == conta["id"])
    check("cópia do dono restaura com os 5 registros", (dono_bk[2], bk.conferir(dono_bk[0])[0]), (5, {"p": 5}))
finally:
    parar.set(); srv.shutdown(); srv.server_close()
    shutil.rmtree(PASTA, ignore_errors=True)
print("\nFALHAS: " + (", ".join(falhas) if falhas else "nenhuma")); sys.exit(1 if falhas else 0)
