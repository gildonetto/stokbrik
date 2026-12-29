"""PWA no modo hospedado, no navegador, com dados fictícios. Um "túnel" de mentira na frente do servidor faz o papel
do Cloudflare Access: troca Host/Origin pelos públicos, põe o token, e simula sessão expirada e queda de conexão.
Uso: python tests/pwa.py"""
import base64, http.client, http.server, json, pathlib, shutil, socket, subprocess, sys, tempfile, threading, time
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PUB, AUD = "sbk.exemplo.test", "aud-de-teste"
falhas = []
estado = {"expirada": False, "fora": False}

def check(nome, obtido, esperado):
    ok = obtido == esperado
    print(("OK   " if ok else "FALHA"), nome, "" if ok else f"(obtido {obtido!r}, esperado {esperado!r})")
    if not ok: falhas.append(nome)

def porta_livre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

def jwt():
    parte = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return ".".join([parte({"alg": "RS256"}), parte({"aud": [AUD], "exp": time.time() + 3600}), "assinatura"])

def tunel(destino):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def passar(self):
            n = int(self.headers.get("Content-Length") or 0); corpo = self.rfile.read(n) if n else None
            if estado["fora"]: self.close_connection = True; return  # conexão caída: nenhuma resposta
            if estado["expirada"]:
                self.send_response(302); self.send_header("Location", "http://login.exemplo.test/"); self.send_header("Content-Length", "0"); self.end_headers(); return
            h = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "origin", "connection", "content-length")}
            h["Host"] = PUB; h["Cf-Access-Jwt-Assertion"] = jwt()
            if self.headers.get("Origin"): h["Origin"] = f"https://{PUB}"
            c = http.client.HTTPConnection("127.0.0.1", destino, timeout=30)
            try:
                c.request(self.command, self.path, corpo, h); r = c.getresponse()
                self.send_response(r.status)
                for k, v in r.getheaders():
                    if k.lower() not in ("connection", "server", "date"): self.send_header(k, v)
                self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
                while not estado["fora"] and not estado["expirada"]:
                    p = r.read1(65536)
                    if not p: break
                    self.wfile.write(p); self.wfile.flush()
            except OSError: pass
            finally: c.close()
        do_GET = do_POST = passar
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s

def main():
    pasta = tempfile.mkdtemp(prefix="sbk-pwa-"); porta = porta_livre()
    pr = subprocess.Popen([sys.executable, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(porta), "--dados", pasta,
                           "--host", "127.0.0.1", "--publico", f"https://{PUB}", "--aud", AUD])
    t = tunel(porta); url = f"http://127.0.0.1:{t.server_address[1]}/"
    def no_banco(nome):
        c = http.client.HTTPConnection("127.0.0.1", porta, timeout=10)
        c.request("GET", "/api/estado", headers={"Host": PUB, "X-StokBriK": "1", "Cf-Access-Jwt-Assertion": jwt()})
        docs = json.loads(c.getresponse().read())["docs"]; c.close()
        return any(d["v"].get("nome") == nome for d in docs)
    def ate(f, s=20):
        fim = time.time() + s
        while time.time() < fim:
            try:
                if f(): return True
            except Exception: pass
            time.sleep(0.25)
        return False
    def novo_cliente(pg, nome):
        pg.evaluate("location.hash='clientes'"); pg.wait_for_timeout(300); pg.click("main [data-a=cliNovo] >> nth=0"); pg.wait_for_timeout(250)
        pg.fill("#fm [name=nome]", nome); pg.click("#mo .mf .btn.pri"); pg.wait_for_timeout(300)
    chaves = "Object.keys(localStorage)"
    try:
        time.sleep(1)
        with sync_playwright() as p:
            b = p.chromium.launch()
            ctx = b.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True)
            ctx.add_init_script("""if(!sessionStorage.getItem('semente')){sessionStorage.setItem('semente','1');
              localStorage.setItem('stokbrik_v1','{"p":{"velho":{"id":"velho","nome":"Cópia antiga"}}}');localStorage.setItem('stokbrik_v1_token','x')}""")
            pg = ctx.new_page(); erros = []; pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.goto(url)
            check("abre conectado (banco ainda vazio)", ate(lambda: pg.evaluate("document.querySelector('#sync').textContent.includes('Banco do computador vazio')")), True)
            check("cópia antiga e token apagados do aparelho", [k for k in pg.evaluate(chaves) if k in ("stokbrik_v1", "stokbrik_v1_token", "stokbrik_v1_semBanco")], [])
            check("banco vazio não oferece enviar a cópia do aparelho", pg.is_visible("#mo [data-a=srvEnviarLocal]"), False)
            check("service worker ativo", ate(lambda: pg.evaluate("!!navigator.serviceWorker.controller")), True)
            check("manifest com credenciais e ícones maskable", pg.evaluate("""async()=>{const l=document.querySelector('link[rel=manifest]');
              const m=await (await fetch(l.href,{credentials:'include'})).json();return [l.crossOrigin,m.display,m.icons.filter(i=>i.purpose==='maskable').length]}"""), ["use-credentials", "standalone", 2])
            novo_cliente(pg, "Cliente Fictício PWA")
            check("gravação chega ao banco central", ate(lambda: no_banco("Cliente Fictício PWA")), True)
            check("nenhuma cópia dos dados no aparelho depois de gravar", pg.evaluate("Object.entries(localStorage).filter(([k,v])=>v.includes('Cliente Fictício PWA')).map(([k])=>k)"), [])
            urls = pg.evaluate("(async()=>{const o=[];for(const n of await caches.keys())for(const r of await (await caches.open(n)).keys())o.push(new URL(r.url).pathname);return o})()")
            check("cache tem o casco", ("/" in urls, "/icons/icon-192.png" in urls), (True, True))
            check("cache não tem nada da API", [u for u in urls if "api" in u], [])
            dados_cache = pg.evaluate("(async()=>{for(const n of await caches.keys()){const c=await caches.open(n);for(const r of await c.keys())if((await (await c.match(r)).text()).includes('Cliente Fictício PWA'))return true}return false})()")
            check("nenhum dado dentro do cache", dados_cache, False)

            pg2 = b.new_context(viewport={"width": 1280, "height": 820}).new_page(); pg2.goto(url)
            check("outro aparelho vê o mesmo dado", ate(lambda: pg2.evaluate("Object.values(window.__sb.S().c).some(c=>c.nome==='Cliente Fictício PWA')")), True)
            pg2.evaluate("location.hash='clientes'"); pg2.wait_for_timeout(300)
            check("computador mostra o registro feito no celular", pg2.evaluate("document.querySelector('#view').textContent.includes('Cliente Fictício PWA')"), True)

            estado["fora"] = True; pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); pg.wait_for_timeout(1000)
            novo_cliente(pg, "Pendente sem internet")
            check("sem conexão com o app aberto: fica na fila", pg.evaluate("(JSON.parse(localStorage.getItem('stokbrik_v1_fila'))||[]).length"), 1)
            estado["fora"] = False
            check("fila enviada ao reconectar", ate(lambda: no_banco("Pendente sem internet"), 40), True)
            check("fila fica vazia", ate(lambda: pg.evaluate("(JSON.parse(localStorage.getItem('stokbrik_v1_fila'))||[]).length") == 0), True)

            estado["fora"] = True; pg.reload(); pg.wait_for_timeout(1500)
            check("reaberto sem conexão: o casco abre e avisa", (pg.is_visible("#semcon"), pg.evaluate("Object.keys(window.__sb.S().c).length")), (True, 0))
            pg.click("#mo [data-a=fechar]"); novo_cliente(pg, "Não pode salvar")
            check("reaberto sem conexão: não grava nada", pg.evaluate("(JSON.parse(localStorage.getItem('stokbrik_v1_fila'))||[]).length"), 0)
            estado["fora"] = False
            check("volta sozinho quando a conexão volta", ate(lambda: pg.evaluate("Object.keys(window.__sb.S().c).length") == 2, 40), True)

            if pg.is_visible("#mo [data-a=fechar]"): pg.click("#mo [data-a=fechar]")
            estado["expirada"] = True; pg.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            check("sessão expirada: pede para entrar (não é 'offline')", ate(lambda: pg.is_visible("#mo [data-a=recarregar]")), True)
            check("sessão expirada aparece no status", pg.evaluate("document.querySelector('#sync').textContent.includes('Sessão expirada')"), True)
            estado["expirada"] = False
            check("sem erros de JavaScript", erros, [])
            b.close()
    finally:
        t.shutdown(); pr.terminate(); pr.wait(10); shutil.rmtree(pasta, ignore_errors=True)
    print(f"\n{'TODOS OK' if not falhas else str(len(falhas)) + ' FALHA(S)'}")
    sys.exit(1 if falhas else 0)

if __name__ == "__main__":
    main()
