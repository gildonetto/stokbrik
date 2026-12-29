"""Servidor de desenvolvimento do StokBriK (modo DEV).

- Serve a pasta do repositório em http://127.0.0.1:5199 (só local), sempre sem cache.
- Hot reload: observa os arquivos do app e avisa a janela por SSE (/__dev/events) para recarregar.
  O app não tem build, então o "reload" é uma recarga da página; a aba aberta fica no #hash.
- Injeta, só na resposta do servidor, um selo "DEV" e o título "StokBriK — DEV". O index.html não muda.
- Uma instância por vez: se a porta estiver ocupada, sai com código 3.
- Encerra sozinho quando nenhuma janela DEV fica conectada por IDLE segundos.
Sem dependências além do Python. Uso: python scripts/dev_server.py [--porta 5199] [--ocioso 20]
"""
import http.server, json, os, pathlib, re, socketserver, sys, threading, time

RAIZ = pathlib.Path(__file__).resolve().parent.parent
ESTADO = pathlib.Path(os.environ.get("LOCALAPPDATA", str(pathlib.Path.home()))) / "StokBriK-DEV"
ESTADO.mkdir(parents=True, exist_ok=True)
args = sys.argv[1:]
PORTA = int(args[args.index("--porta") + 1]) if "--porta" in args else 5199
OCIOSO = int(args[args.index("--ocioso") + 1]) if "--ocioso" in args else 20
OBSERVAR = ["index.html", "logo.png", "sbk.png", "logo-escuro.png", "sbk-escuro.png", "icon.png"]

estado = {"geracao": 0, "clientes": 0, "ultimo_cliente": time.time(), "inicio": time.time(), "ja_conectou": False}
ESPERA_INICIAL = max(OCIOSO, 60)  # tempo para a primeira janela abrir (o Edge pode demorar ao criar o perfil)
trava = threading.Lock()
log_arq = open(ESTADO / "dev-server.log", "a", encoding="utf-8")
def log(msg):
    log_arq.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n"); log_arq.flush()

def versao():
    try:
        m = re.search(r"const VERSAO='([^']+)',BETA=(true|false)", (RAIZ / "index.html").read_text(encoding="utf-8"))
        return m.group(1) if m else "?"
    except OSError:
        return "?"

CLIENTE = """
<script>/* injetado pelo servidor DEV (scripts/dev_server.py); não faz parte do index.html */
(function(){var t='StokBriK \\u2014 DEV';document.title=t;new MutationObserver(function(){if(document.title!==t)document.title=t}).observe(document.querySelector('title'),{childList:true});
var b=document.createElement('div');b.id='devSelo';b.textContent='DEV';b.title='Ambiente de desenvolvimento \\u00b7 dados de teste';
b.style.cssText='position:fixed;top:4px;left:50%;transform:translateX(-50%);z-index:9999;background:#1c1b1d;color:#fff;font:700 10px/1.6 DM Sans,system-ui,sans-serif;letter-spacing:.08em;padding:0 8px;border-radius:99px;opacity:.85;pointer-events:none';
document.body.appendChild(b);var g=null;function con(){var es=new EventSource('/__dev/events');
es.addEventListener('gen',function(e){var n=+e.data;if(g!==null&&n!==g){location.reload()}g=n});es.onerror=function(){es.close();setTimeout(con,1500)}}con()})();
</script>
"""

class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".ico": "image/x-icon"}
    def __init__(self, *a, **k): super().__init__(*a, directory=str(RAIZ), **k)
    def log_message(self, fmt, *a): pass
    def end_headers(self):
        self.send_header("Cache-Control", "no-store"); super().end_headers()
    def _json(self, obj, code=200):
        b = json.dumps(obj).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/__dev/ping":
            return self._json({"app": "StokBriK-DEV", "pid": os.getpid(), "clientes": estado["clientes"], "versao": versao(), "geracao": estado["geracao"], "raiz": str(RAIZ)})
        if p == "/__dev/reload":
            with trava: estado["geracao"] += 1
            log("reload pedido"); return self._json({"ok": True, "geracao": estado["geracao"]})
        if p == "/__dev/parar":
            self._json({"ok": True}); log("parada pedida"); threading.Thread(target=parar, daemon=True).start(); return
        if p == "/__dev/events":
            return self._sse()
        if p in ("/", "/index.html"):
            html = (RAIZ / "index.html").read_text(encoding="utf-8")
            html = html.replace("</body>", CLIENTE + "</body>", 1) if "</body>" in html else html + CLIENTE
            b = html.encode("utf-8")
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if p.startswith("/.git") or p.startswith("/dist") or p.endswith((".py", ".ps1", ".json", ".md")):
            return self._json({"erro": "não servido no DEV"}, 404)
        return super().do_GET()
    def _sse(self):
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Connection", "keep-alive"); self.end_headers()
        with trava: estado["clientes"] += 1; estado["ja_conectou"] = True
        log(f"janela conectada ({estado['clientes']})")
        visto = None
        try:
            while not parando.is_set():
                g = estado["geracao"]
                if g != visto:
                    self.wfile.write(f"event: gen\ndata: {g}\n\n".encode()); self.wfile.flush(); visto = g
                else:
                    self.wfile.write(b": ok\n\n"); self.wfile.flush()
                time.sleep(0.4)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            with trava:
                estado["clientes"] -= 1; estado["ultimo_cliente"] = time.time()
            log(f"janela desconectada ({estado['clientes']})")

class Servidor(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)): return  # recarga no meio do envio: esperado
        log(f"erro ao atender {client_address}: {e!r}")

parando = threading.Event()
srv = None
def parar():
    parando.set(); time.sleep(0.6)
    if srv: srv.shutdown()

def observar():
    def assinatura():
        s = []
        for n in OBSERVAR:
            try: st = (RAIZ / n).stat(); s.append((n, st.st_mtime_ns, st.st_size))
            except OSError: s.append((n, 0, 0))
        return s
    ant = assinatura()
    while not parando.is_set():
        time.sleep(0.35)
        cur = assinatura()
        if cur != ant:
            time.sleep(0.15)  # espera o editor terminar de gravar
            ant = assinatura()
            with trava: estado["geracao"] += 1
            log(f"arquivo alterado -> reload (v{versao()})")

def vigiar_ocioso():
    while not parando.is_set():
        time.sleep(1)
        limite = OCIOSO if estado["ja_conectou"] else ESPERA_INICIAL
        if estado["clientes"] == 0 and time.time() - estado["ultimo_cliente"] > limite:
            log("nenhuma janela DEV aberta -> encerrando"); threading.Thread(target=parar, daemon=True).start(); return

if __name__ == "__main__":
    try:
        srv = Servidor(("127.0.0.1", PORTA), Handler)
    except OSError:
        log(f"porta {PORTA} ocupada; outra instância já está rodando"); sys.exit(3)
    (ESTADO / "dev-server.pid").write_text(str(os.getpid()))
    log(f"iniciado pid={os.getpid()} porta={PORTA} raiz={RAIZ} v{versao()}")
    threading.Thread(target=observar, daemon=True).start()
    threading.Thread(target=vigiar_ocioso, daemon=True).start()
    try:
        srv.serve_forever(poll_interval=0.3)
    finally:
        srv.server_close()
        try: (ESTADO / "dev-server.pid").unlink()
        except OSError: pass
        log("encerrado")
