"""Modo hospedado (VPS atrás de proxy com login): servidor de teste em porta e pasta temporárias, dados fictícios.
Confere que o Host público é aceito sem PIN, que Origin/Host estranhos continuam barrados e que as rotas do
"computador" (pareamento, aparelhos, info, parar) ficam fechadas. Uso: python tests/hospedado.py"""
import base64, json, pathlib, shutil, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PUB = "sbk.exemplo.test"
AUD = "aud-de-teste"
def jwt(aud=AUD, exp=3600):
    """Token fictício no formato do Access (a assinatura é conferida pelo cloudflared, não pelo app)."""
    parte = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return ".".join([parte({"alg": "RS256"}), parte({"aud": [aud], "exp": time.time() + exp, "email": "teste@exemplo.test"}), "assinatura"])
falhas = []

def check(nome, obtido, esperado):
    ok = obtido == esperado
    print(("OK   " if ok else "FALHA"), nome, "" if ok else f"(obtido {obtido!r}, esperado {esperado!r})")
    if not ok: falhas.append(nome)

def porta_livre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

def api(porta, rota, corpo=None, host=PUB, h=None, token=True):
    hh = {"X-StokBriK": "1", "Host": host}
    if token: hh["Cf-Access-Jwt-Assertion"] = jwt() if token is True else token
    hh.update(h or {})
    dados = json.dumps(corpo).encode() if corpo is not None else None
    if dados is not None: hh["Content-Type"] = "application/json"
    r = urllib.request.Request(f"http://127.0.0.1:{porta}{rota}", data=dados, headers=hh, method="POST" if dados is not None else "GET")
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"null")
        except ValueError: return e.code, None

def main():
    pasta = tempfile.mkdtemp(prefix="sbk-hospedado-"); porta = porta_livre()
    pr = subprocess.Popen([sys.executable, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(porta), "--dados", pasta,
                           "--host", "127.0.0.1", "--publico", f"https://{PUB}", "--aud", AUD])
    try:
        for _ in range(100):
            try:
                if api(porta, "/api/ping")[0] == 200: break
            except OSError: pass
            time.sleep(0.1)
        st, ping = api(porta, "/api/ping")
        check("ping pelo Host público", (st, ping["local"], ping["autenticado"]), (200, False, True))
        check("estado sem PIN (o Access já exigiu login)", api(porta, "/api/estado")[0], 200)
        doc = {"k": "p", "v": {"id": "x1", "nome": "Produto fictício", "valor": 10}}
        g = api(porta, "/api/gravar", {"op": "hosp0001", "id": "p_x1", "body": doc, "base": 0}, h={"Origin": f"https://{PUB}"})
        check("gravar com Origin do próprio endereço", (g[0], g[1].get("rev")), (200, 1))
        check("Origin de outro site (CSRF) → 403", api(porta, "/api/gravar", {"op": "hosp0002", "id": "p_x1", "body": doc, "base": 1}, h={"Origin": "https://ataque.example"})[0], 403)
        check("Host desconhecido → 421", api(porta, "/api/estado", host="ataque.example")[0], 421)
        check("Origin http (sem TLS) do mesmo nome → 403", api(porta, "/api/gravar", {"op": "hosp0003", "id": "p_x1", "body": doc, "base": 1}, h={"Origin": f"http://{PUB}:80"})[0], 403)
        check("Host local não vale no modo público → 421", api(porta, "/api/ping", host=f"127.0.0.1:{porta}")[0], 421)
        for nome, tk in (("sem token", False), ("token de outra aplicação", jwt(aud="outra")), ("token vencido", jwt(exp=-3600)), ("token mal formado", "abc")):
            check(f"Access: estado {nome} → 403", api(porta, "/api/estado", token=tk)[0], 403)
        check("Access: gravar sem token → 403", api(porta, "/api/gravar", {"op": "hosp0004", "id": "p_x1", "body": doc, "base": 1}, token=False)[0], 403)
        check("Access: restaurar sem token → 403", api(porta, "/api/restaurar", {"p": {}}, token=False)[0], 403)
        for rota in ("/", "/sw.js", "/manifest.webmanifest", "/icons/icon-192.png"):
            check(f"Access: {rota} sem token → 403", api(porta, rota, token=False)[0], 403)
        check("info fechada", api(porta, "/api/info")[0], 404)
        check("aparelhos fechada", api(porta, "/api/dispositivos")[0], 404)
        check("abrir pareamento fechado", api(porta, "/api/parear/abrir", {})[0], 404)
        check("parar fechado", api(porta, "/api/parar", {})[0], 404)
        check("servidor continua no ar", api(porta, "/api/ping")[0], 200)
        req = urllib.request.Request(f"http://127.0.0.1:{porta}/", headers={"Host": PUB, "Cf-Access-Jwt-Assertion": jwt()})
        with urllib.request.urlopen(req, timeout=10) as x: html = x.read().decode(); cab = x.headers
        check("página injeta local=false e publico=true", ('"local": false' in html, '"publico": true' in html), (True, True))
        import re; m = re.search(r'rel="apple-touch-icon" href="data:image/png;base64,([^"]+)"', html)
        check("ícone do iPhone vai dentro da página (o iOS busca sem o login)", bool(m) and base64.b64decode(m.group(1)) == (pathlib.Path(__file__).resolve().parent.parent / "icons" / "apple-touch-icon.png").read_bytes(), True)
        check("página sem cache e sem iframe", (cab["Cache-Control"], cab["X-Frame-Options"]), ("no-store", "DENY"))
        req = urllib.request.Request(f"http://127.0.0.1:{porta}/sw.js", headers={"Host": PUB, "Cf-Access-Jwt-Assertion": jwt()})
        with urllib.request.urlopen(req, timeout=10) as x: sw, tipo = x.read().decode(), x.headers["Content-Type"]
        check("service worker versionado", ("__CASCO__" in sw, tipo.startswith("text/javascript")), (False, True))
        r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(porta_livre()), "--dados", pasta, "--publico", f"https://{PUB}"], capture_output=True, timeout=20)
        check("--publico sem --aud é recusado", r.returncode != 0, True)
        r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(porta_livre()), "--dados", pasta, "--publico", f"http://{PUB}"], capture_output=True, timeout=20)
        check("--publico sem https é recusado", r.returncode != 0, True)
    finally:
        pr.terminate(); pr.wait(10); shutil.rmtree(pasta, ignore_errors=True)
    print(f"\n{'TODOS OK' if not falhas else str(len(falhas)) + ' FALHA(S)'}")
    sys.exit(1 if falhas else 0)

if __name__ == "__main__":
    main()
