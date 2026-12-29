"""v2.27 — BANCO ÚNICO (servidor central + SQLite) para Windows e iPhone. Testes por EMULAÇÃO, com dados fictícios,
servidor de teste em porta e pasta temporárias (o banco real em %LOCALAPPDATA% e a produção nunca são tocados).
Dois "aparelhos" ao mesmo tempo: W = janela do Windows (computador, confiável) e P = iPhone 14 Pro (393×852, Safari,
tratado como outro aparelho: precisa de PIN/token). Uso: python tests/banco.py"""
import json, pathlib, shutil, socket, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import etapas_6_13 as E
from etapas_6_13 import check, prod, base, App, OUT, errors, CLI
from playwright.sync_api import sync_playwright
import servidor, qr
from qr_leitura import ler as ler_qr

RAIZ = pathlib.Path(__file__).resolve().parent.parent
UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
PY = sys.executable

def porta_livre():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

class Srv:
    """Servidor de teste: só 127.0.0.1, pasta temporária, navegador 'iPhone' tratado como outro aparelho."""
    def __init__(s, dados=None, porta=None):
        s.dados = dados or tempfile.mkdtemp(prefix="sbk-banco-"); s.porta = porta or porta_livre(); s.url = f"http://127.0.0.1:{s.porta}/"; s.iniciar()
    def iniciar(s):
        s.pr = subprocess.Popen([PY, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(s.porta), "--dados", s.dados, "--host", "127.0.0.1", "--tratar-como-remoto", "iPhone"])
        for _ in range(100):
            try:
                if s.api("/api/ping")[0] == 200: return
            except OSError: pass
            time.sleep(0.1)
        raise RuntimeError("servidor de teste não iniciou")
    def api(s, rota, corpo=None, h=None, host=None, metodo=None, cru=None, tipo="application/json"):
        hh = {"X-StokBriK": "1", "Host": host or f"127.0.0.1:{s.porta}"}; hh.update(h or {})
        dados = cru if cru is not None else (json.dumps(corpo).encode() if corpo is not None else None)
        if dados is not None and tipo: hh["Content-Type"] = tipo
        r = urllib.request.Request(f"http://127.0.0.1:{s.porta}{rota}", data=dados, headers={k: v for k, v in hh.items() if v is not None}, method=metodo or ("POST" if dados is not None else "GET"))
        try:
            with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read() or b"null")
        except urllib.error.HTTPError as e:
            try: return e.code, json.loads(e.read() or b"null")
            except json.JSONDecodeError: return e.code, None
    def parar(s):
        try: s.api("/api/parar", {})
        except OSError: pass
        try: s.pr.wait(5)
        except subprocess.TimeoutExpired: s.pr.kill()
    def sql(s, q, *a):
        c = sqlite3.connect(f"file:{pathlib.Path(s.dados) / 'stokbrik.db'}?mode=ro", uri=True); r = c.execute(q, a).fetchall(); c.close(); return r
    def no_banco(s, k):
        return [json.loads(v) for (v,) in s.sql("SELECT v FROM docs WHERE k=? AND apagado=0", k)]

def api_seguranca():
    """Regras do servidor direto na API (sem navegador)."""
    s = Srv()
    try:
        doc = lambda nome, i="x1": {"k": "p", "v": {"id": i, "nome": nome, "valor": 10}}
        g = lambda op, body, base, i="p_x1": s.api("/api/gravar", {"op": op, "id": i, "body": body, "base": base})
        check("API criar com base 0", g("op000001", doc("A"), 0)[1]["rev"], 1)
        check("API mesmo op de novo: resultado guardado, sem duplicar", (g("op000001", doc("A"), 0)[1].get("repetido"), s.sql("SELECT count(*) FROM docs")[0][0]), (True, 1))
        check("API base velha → 409 com a versão atual", (g("op000002", doc("B"), 0)[0], g("op000002", doc("B"), 0)[1]["atual"]["v"]["nome"]), (409, "A"))
        check("API editar com a base certa", g("op000003", doc("C"), 1)[1]["rev"], 2)
        check("API excluir", g("op000004", None, 2)[1]["rev"], 3)
        check("API excluir de novo: sucesso sem mudança", g("op000005", None, 0)[1].get("semMudanca"), True)
        check("API recriar registro excluído com base 0", g("op000006", doc("D"), 0)[1]["rev"], 4)
        check("API base 0 contra registro vivo → 409", g("op000007", doc("E"), 0)[0], 409)
        check("API id que não corresponde ao registro → 400", g("op000008", doc("F", "zz"), 0)[0], 400)
        check("API coleção desconhecida → 400", s.api("/api/gravar", {"op": "op000009", "id": "xx_1", "body": {"k": "xx", "v": {"id": "1"}}, "base": 0})[0], 400)
        check("API Host forjado (DNS rebinding) → 421", s.api("/api/estado", host="ataque.example:80")[0], 421)
        check("API Origin de outro site (CSRF) → 403", s.api("/api/gravar", {"op": "op000010", "id": "p_x1", "body": doc("G"), "base": 4}, h={"Origin": "http://ataque.example"})[0], 403)
        check("API POST text/plain (formulário de outro site) → recusado", s.api("/api/gravar", cru=b'{"op":"op000011"}', tipo="text/plain")[0] in (400, 403), True)
        check("API sem o cabeçalho X-StokBriK → 403", s.api("/api/estado", h={"X-StokBriK": None})[0], 403)
        check("API outro aparelho sem token → 401", s.api("/api/estado", h={"User-Agent": UA_IPHONE})[0], 401)
        check("API PIN sem 'Conectar celular' aberto → recusado", s.api("/api/parear", {"pin": "000000"}, h={"User-Agent": UA_IPHONE})[0], 403)
        check("API abrir PIN só pelo computador (outro aparelho é recusado)", s.api("/api/parear/abrir", {}, h={"User-Agent": UA_IPHONE})[0] in (401, 404), True)
        st, j = s.api("/api/parear/abrir", {})
        check("API PIN: 6 dígitos, 10 min, endereço e QR", (st, len(j["pin"]), j["validade"], j["qr"].startswith("<svg")), (200, 6, 600, True))
        errado = "".join(str((int(c) + 1) % 10) for c in j["pin"])
        tents = [s.api("/api/parear", {"pin": errado}, h={"User-Agent": UA_IPHONE})[0] for _ in range(6)]
        check("API PIN errado: 5 tentativas e depois bloqueia", tents, [403] * 5 + [429])
        check("API PIN certo também bloqueado durante o bloqueio", s.api("/api/parear", {"pin": j["pin"]}, h={"User-Agent": UA_IPHONE})[0], 429)
        st, d = s.api("/api/dispositivos"); check("API nenhum aparelho pareado ainda", d["dispositivos"], [])
        check("API ip_permitido: rede local sim, internet não", [servidor.ip_permitido(i) for i in ("127.0.0.1", "192.168.0.20", "10.1.2.3", "172.20.0.5", "100.80.1.2", "8.8.8.8", "200.1.1.1", "::1")], [True, True, True, True, True, False, False, True])
        # segunda instância na mesma porta não sobe
        pr2 = subprocess.run([PY, str(RAIZ / "scripts" / "servidor.py"), "--porta", str(s.porta), "--dados", s.dados, "--host", "127.0.0.1"], timeout=20)
        check("API segunda instância na mesma porta é recusada (código 3)", pr2.returncode, 3)
        check("API log em arquivo (funciona sem console/pythonw)", (pathlib.Path(s.dados) / "servidor.log").stat().st_size > 0, True)
    finally: s.parar(); shutil.rmtree(s.dados, ignore_errors=True)
    # rotação de backups (20 últimos)
    d = tempfile.mkdtemp(prefix="sbk-bk-"); b = servidor.Banco(d)
    for i in range(25): b.backup(f"t{i}")
    check("Backups do banco: mantém os 20 últimos", len(list((pathlib.Path(d) / "backups").glob("*.db"))), 20)
    b.c.close(); shutil.rmtree(d, ignore_errors=True)
    # QR Code: lido de volta com o endereço
    for u in ("http://192.168.0.14:5200/", "http://100.101.102.103:5200/"):
        check(f"QR Code decodifica para {u}", ler_qr(qr.gerar(u))[0], u)

def backup_teste():
    return {"app": "StokBriK", "versao": "2.26.0", **base(c=CLI, p={"lum": prod("lum", "Luminária de mesa", 900, pret=1400), "mj": prod("mj", "Mesa de jantar", 1500)},
            tp={"cad": {"id": "cad", "nome": "Cadeira de madeira", "cat": "Móveis", "custoRef": 2000, "precoRef": 2500, "precosEm": "2026-11-20", "fonte": "manual"}},
            md={"m1": {"id": "m1", "nome": "Modelo Luminária", "titulo": "Luminária revisada", "desc": "", "preco": 1500, "fotos": [], "criado": 5, "mod": 5}})}

def importacao():
    """Ferramenta de migração: importa, confere contagem e hash, recusa sobrescrever sem --substituir, guarda backup."""
    d = tempfile.mkdtemp(prefix="sbk-imp-"); arq = pathlib.Path(d) / "backup.json"; arq.write_text(json.dumps(backup_teste()), encoding="utf-8")
    try:
        r = subprocess.run([PY, str(RAIZ / "scripts" / "importar-backup.py"), str(arq), "--dados", d, "--porta", str(porta_livre())], capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("Importar backup (servidor parado): todos os registros conferem", (r.returncode, "RESULTADO: OK" in r.stdout), (0, True))
        b = servidor.Banco(d); cont = b.contagem(); b.c.close()
        check("Importar: contagem por coleção no banco = arquivo", cont, {"c": 2, "p": 2, "tp": 1, "md": 1, "m": 1, "cfg": 1})
        r = subprocess.run([PY, str(RAIZ / "scripts" / "importar-backup.py"), str(arq), "--dados", d, "--porta", str(porta_livre())], capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("Importar de novo sem --substituir: recusado (nada muda)", (r.returncode, "RECUSADO" in r.stdout), (2, True))
        s = Srv(dados=d)
        try:
            r = subprocess.run([PY, str(RAIZ / "scripts" / "importar-backup.py"), str(arq), "--substituir", "--porta", str(s.porta)], capture_output=True, text=True, encoding="utf-8", timeout=60)
            check("Importar com o servidor rodando (--substituir): usa a rota atômica e confere", (r.returncode, "servidor em execução" in r.stdout, "RESULTADO: OK" in r.stdout), (0, True, True))
        finally: s.parar()
        check("Importar: backups do banco guardados antes de cada substituição", len(list((pathlib.Path(d) / "backups").glob("*.db"))) >= 3, True)
        check("Importar: arquivo de origem intacto", json.loads(arq.read_text(encoding="utf-8")) == backup_teste(), True)
    finally: shutil.rmtree(d, ignore_errors=True)

def esperar(pg, js, ms=6000):
    try: pg.wait_for_function(js, timeout=ms); return True
    except Exception: return False

def tem(pg, col, campo, valor):
    return f"Object.values(window.__sb.S().{col}).some(x=>x.{campo}===({json.dumps(valor)}))"

# falhas de rede provocadas de propósito nos cenários (sem rede, PIN errado, servidor parado, conflito, não pareado); erros de JS continuam reprovando
ESPERADO = lambda t: t.startswith("Failed to load resource") and any(x in t for x in ("ERR_INTERNET_DISCONNECTED", "ERR_CONNECTION_REFUSED", "(Forbidden)", "(Conflict)", "(Unauthorized)"))
def aparelhos(p):
    s = Srv(); b = p.chromium.launch(); pg_err = []
    W = b.new_context(viewport={"width": 1366, "height": 768}); P = b.new_context(viewport={"width": 393, "height": 852}, is_mobile=True, has_touch=True, device_scale_factor=3, user_agent=UA_IPHONE)
    w, ph = W.new_page(), P.new_page()
    for n, x in (("W", w), ("P", ph)):
        x.on("pageerror", lambda e, n=n: pg_err.append(f"{n}: {e}")); x.on("console", lambda m, n=n: m.type == "error" and not ESPERADO(m.text) and pg_err.append(f"{n} console: {m.text}"))
    aw, ap = App(w, "W", False), App(ph, "P", True)
    try:
        # 1. computador abre o banco central (vazio) e gera o PIN; o iPhone conecta
        w.goto(s.url); w.wait_for_timeout(600)
        check("1 W: modo servidor ativo, banco vazio informado", (w.evaluate("!!window.STOKBRIK_SERVIDOR"), w.inner_text("#sync")), (True, "Banco do computador vazio"))
        check("1 W: banco vazio sem dados locais não pergunta nada", w.locator("#mo .md").count(), 0)
        w.click("#conBtn"); w.wait_for_timeout(400)
        pin = w.inner_text("#pinTxt").replace(" ", "")
        check("1 W: 'Conectar celular' mostra QR, endereço e PIN", (w.locator("#mo .qr svg").count(), len(pin)), (1, 6))
        w.locator("#mo .qr").screenshot(path=f"{OUT}/banco_qr.png")
        ph.goto(s.url); ph.wait_for_timeout(700)
        check("1 P: iPhone não pareado pede o PIN", ph.is_visible("#fm[data-s=parear]"), True)
        ph.fill("#fm [name=pin]", "000000" if pin != "000000" else "111111"); ph.click("#mo .mf .btn.pri"); ph.wait_for_timeout(300)
        check("1 P: PIN errado avisa", ph.inner_text("#ferr"), "PIN incorreto.")
        ph.fill("#fm [name=pin]", pin); ph.click("#mo .mf .btn.pri")
        check("1 P: PIN certo conecta e guarda o token", esperar(ph, "!!localStorage.getItem('stokbrik_v1_token')&&document.querySelector('#mo').hidden"), True)
        w.click("#mo [data-a=fechar]"); w.wait_for_timeout(200)
        ph.screenshot(path=f"{OUT}/banco_iphone_conectado.png")
        # 2. cadastro pelo iPhone chega no banco do computador e na janela do Windows
        ap.nav("estoque"); ap.fab_ou("main [data-a=compra]"); ph.wait_for_timeout(250)
        ph.fill("#fm [name=nome]", "Poltrona do celular"); ph.fill("#fm [name=valor]", "1.300"); ph.select_option("#fm [name=plat]", "Loja física"); ph.select_option("#fm [name=pag]", "Pix"); aw.save() if False else ap.save()
        check("2 iPhone cadastra: produto no banco do computador (SQLite)", esperar(ph, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length") and [x["valor"] for x in s.no_banco("p") if x["nome"] == "Poltrona do celular"], [1300])
        check("2 iPhone cadastra: aparece no Windows sem recarregar", esperar(w, tem(w, "p", "nome", "Poltrona do celular")), True)
        pid = next(x["id"] for x in s.no_banco("p") if x["nome"] == "Poltrona do celular")
        # 3. edição no Windows aparece no iPhone
        aw.abrir("Poltrona do celular"); w.click("#mo [data-a=compraEd]"); w.wait_for_timeout(200); w.fill("#fm [name=valor]", "1.250"); aw.save()
        check("3 Windows edita: banco atualizado", esperar(w, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length") and [x["valor"] for x in s.no_banco("p") if x["id"] == pid], [1250])
        check("3 Windows edita: iPhone recebe a alteração", esperar(ph, f"(window.__sb.S().p['{pid}']||{{}}).valor===1250"), True)
        # 4. compras, vendas (fiado + recebimento), clientes e catálogo de Produtos pelo iPhone
        ap.abrir("Poltrona do celular"); ph.click("#mo .mf >> text=Registrar venda"); ph.wait_for_timeout(200)
        ph.fill("#fm [name=preco]", "2000"); ph.select_option("#fm [name=plat]", "Loja física"); ph.select_option("#fm [name=cli]", "__novo"); ph.fill("#fm [name=cliNome]", "Cliente celular")
        ph.click("#fm .seg label:has(input[value=fiado]) span"); ph.fill("#fm [name=entrada]", "500"); ph.fill("#fm [name=np]", "3"); ph.fill("#fm [name=venc1]", "10/12/2026"); ph.wait_for_timeout(100); ap.save()
        ap.abrir("Poltrona do celular"); ph.click("#mo [data-a=receber] >> nth=0"); ph.wait_for_timeout(200)
        if ph.locator("#mo .mf .btn.pri").count(): ap.save()
        ap.fechar(); ap.nav("precos"); ap.fab_ou("main [data-a=tpNovo]"); ph.wait_for_timeout(200)
        ph.fill("#fm [name=nome]", "Cadeira do celular"); ph.fill("#fm [name=custoRef]", "2000"); ph.fill("#fm [name=precoRef]", "2500"); ap.save()
        ap.nav("clientes"); ap.fab_ou("main [data-a=cliNovo]"); ph.wait_for_timeout(200); ph.fill("#fm [name=nome]", "Outro Cliente celular"); ap.save()
        esperar(ph, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length")
        v = next(x for x in s.no_banco("p") if x["id"] == pid)["venda"]
        check("4 venda fiada pelo iPhone no banco (entrada + 3 parcelas, 1 recebida)", (v["preco"], v.get("entrada"), len(v["parc"]), sum(1 for x in v["parc"] if x.get("pago"))), (2000, 500, 3, 1))
        check("4 clientes e Produtos no banco", (sorted(x["nome"] for x in s.no_banco("c")), [x["nome"] for x in s.no_banco("tp")]), (["Cliente celular", "Outro Cliente celular"], ["Cadeira do celular"]))
        check("4 Windows vê venda, clientes e produtos", (esperar(w, f"!!(window.__sb.S().p['{pid}']||{{}}).venda"), esperar(w, tem(w, "c", "nome", "Outro Cliente celular")), esperar(w, tem(w, "tp", "nome", "Cadeira do celular"))), (True, True, True))
        check("4 Windows: caixa igual ao do iPhone", w.evaluate("window.__sb.caixa().saldo"), ph.evaluate("window.__sb.caixa().saldo"))
        # 5. edição simultânea do mesmo registro (iPhone sem rede edita; Windows edita; iPhone volta)
        P.set_offline(True); ph.wait_for_timeout(300)
        aw.nav("precos"); w.click("#tpTab tbody tr >> text=Cadeira do celular"); w.wait_for_timeout(150); w.fill("#fm [name=precoRef]", "2.600"); aw.save()
        ap.nav("precos"); ph.click("#tpLista .cards .mc >> nth=0"); ph.wait_for_timeout(150); ph.fill("#fm [name=precoRef]", "2.700"); ap.save()
        check("5 iPhone sem rede: alteração fica pendente e aparece na tela", (ph.evaluate("JSON.parse(localStorage.getItem('stokbrik_v1_fila')).length"), ph.evaluate("Object.values(window.__sb.S().tp)[0].precoRef")), (1, 2700))
        P.set_offline(False); ph.evaluate("dispatchEvent(new Event('online'))")
        ok = esperar(ph, "JSON.parse(localStorage.getItem('stokbrik_v1_conflitos')||'[]').length===1", 15000)
        check("5 conflito detectado: a versão do iPhone vai para 'Conflitos', nada é sobrescrito em silêncio", (ok, [x["precoRef"] for x in s.no_banco("tp")]), (True, [2600]))
        check("5 os dois aparelhos convergem para a versão do computador", esperar(ph, "Object.values(window.__sb.S().tp)[0].precoRef===2600"), True)
        ap.nav("inicio"); ph.click(".mtop [data-a=menuM]"); ph.wait_for_timeout(150); ph.click("#mo [data-a=conflitos]"); ph.wait_for_timeout(150)
        ph.screenshot(path=f"{OUT}/banco_iphone_conflito.png"); ph.click("#mo [data-a=confReap]");
        check("5 reaplicar a versão do iPhone: vale no banco e no Windows", (esperar(w, "Object.values(window.__sb.S().tp)[0].precoRef===2700", 10000), [x["precoRef"] for x in s.no_banco("tp")]), (True, [2700]))
        ap.fechar()
        # 6. queda de conexão: várias alterações offline, mesma ficha editada 2×, nada duplica nem conflita à toa
        P.set_offline(True)
        for nome in ("Offline A", "Offline B"):
            ap.nav("clientes"); ap.fab_ou("main [data-a=cliNovo]"); ph.wait_for_timeout(150); ph.fill("#fm [name=nome]", nome); ap.save()
        cid = ph.evaluate("Object.values(window.__sb.S().c).find(c=>c.nome==='Offline A').id")
        for nome in ("Offline A1", "Offline A2"):
            ph.locator(f"[data-a=fichaCli][data-id='{cid}']:visible").first.click(); ph.wait_for_timeout(150); ph.click("#mo [data-a=cliEd]"); ph.wait_for_timeout(150); ph.fill("#fm [name=nome]", nome); ap.save(); ap.fechar()
        check("6 sem rede: 4 alterações na fila, tela já mostra tudo", (ph.evaluate("JSON.parse(localStorage.getItem('stokbrik_v1_fila')).length"), ph.evaluate(f"window.__sb.S().c['{cid}'].nome")), (4, "Offline A2"))
        check("6 sem rede: status avisa pendências", "pendente" in ph.evaluate("document.querySelector('#sync').innerText"), True)
        P.set_offline(False); ph.evaluate("dispatchEvent(new Event('online'))")
        check("6 reconectado: fila enviada", esperar(ph, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length", 15000), True)
        nomes = sorted(x["nome"] for x in s.no_banco("c"))
        check("6 sem duplicar e sem conflito falso (2 edições seguidas da mesma ficha)", (nomes, ph.evaluate("JSON.parse(localStorage.getItem('stokbrik_v1_conflitos')||'[]').length")), (["Cliente celular", "Offline A2", "Offline B", "Outro Cliente celular"], 0))
        check("6 ids únicos no banco", s.sql("SELECT count(*)=count(DISTINCT id) FROM docs")[0][0], 1)
        # 7. snapshot atrasado (fora de ordem) é ignorado
        inst = ph.evaluate("SRV.inst") if ph.evaluate("typeof SRV!=='undefined'") else None
        ph.route("**/api/estado", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({"instancia": s.api("/api/ping")[1]["instancia"], "seq": 0, "docs": []})))
        ph.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); ph.wait_for_timeout(600)
        check("7 resposta antiga do servidor não apaga os dados da tela", ph.evaluate("Object.keys(window.__sb.S().c).length"), 4)
        ph.unroute("**/api/estado")
        # 8. reiniciar o servidor: dados persistem e os aparelhos reconectam sozinhos
        n_antes = s.sql("SELECT count(*) FROM docs WHERE apagado=0")[0][0]; s.parar(); w.wait_for_timeout(800)
        check("8 servidor parado: Windows mostra 'Sem conexão'", "Sem conexão" in w.inner_text("#sync"), True)
        s.iniciar()
        check("8 servidor reiniciado: Windows reconecta sozinho", esperar(w, "document.querySelector('#sync').innerText.includes('Conectado')", 25000), True)
        check("8 dados preservados após reiniciar", (s.sql("SELECT count(*) FROM docs WHERE apagado=0")[0][0], esperar(ph, tem(ph, "c", "nome", "Offline B"), 20000)), (n_antes, True))
        # 9. edição antes do 1º estado chegar (resposta do servidor atrasada) não se perde
        ph.route("**/api/estado", lambda r: (time.sleep(2.5), r.continue_()))
        ph.reload(); ph.wait_for_timeout(200); ap.nav("precos"); ap.fab_ou("main [data-a=tpNovo]"); ph.wait_for_timeout(200); ph.fill("#fm [name=nome]", "Antes do estado"); ph.fill("#fm [name=custoRef]", "100"); ph.fill("#fm [name=precoRef]", "150"); ap.save()
        ph.unroute("**/api/estado")
        check("9 cadastro feito antes do 1º estado: chega ao banco", esperar(ph, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length&&document.querySelector('#sync').innerText.includes('Conectado')", 15000) and "Antes do estado" in [x["nome"] for x in s.no_banco("tp")], True)
        # 10. falta de espaço no aparelho: avisa e não finge que salvou
        ph.evaluate("(()=>{const o=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='stokbrik_v1_fila')throw new DOMException('cheio','QuotaExceededError');return o.call(this,k,v)};window.__restaura=()=>{Storage.prototype.setItem=o}})()")
        ap.nav("clientes"); ap.fab_ou("main [data-a=cliNovo]"); ph.wait_for_timeout(150); ph.fill("#fm [name=nome]", "Sem espaço"); ap.save(); ph.wait_for_timeout(200)
        check("10 sem espaço no iPhone: avisa que NÃO foi enviado", "Sem espaço neste aparelho" in ph.inner_text("#toast"), True)
        ph.evaluate("()=>{window.__restaura()}"); ph.reload(); ph.wait_for_timeout(1200)
        check("10 depois de recarregar, a tela mostra o que está no banco (sem o registro não salvo)", ph.evaluate("Object.values(window.__sb.S().c).some(c=>c.nome==='Sem espaço')"), False)
        # 11. restaurar backup pelo app (modo servidor): substitui tudo de forma atômica, remove o que não está no backup
        P.set_offline(True); ap.nav("clientes"); ap.fab_ou("main [data-a=cliNovo]"); ph.wait_for_timeout(150); ph.fill("#fm [name=nome]", "Pendente antigo"); ap.save()
        bk = pathlib.Path(tempfile.gettempdir()) / "stokbrik-backup-teste-banco.json"; bk.write_text(json.dumps(backup_teste()), encoding="utf-8")
        w.set_input_files("#impFile", str(bk)); w.wait_for_timeout(200); w.click("#okc")
        check("11 restaurar no Windows: banco igual ao backup (o resto sai)", esperar(w, tem(w, "p", "nome", "Luminária de mesa"), 10000) and sorted(x["nome"] for x in s.no_banco("p")), ["Luminária de mesa", "Mesa de jantar"])
        check("11 Windows mostra só o conteúdo do backup", w.evaluate("Object.values(window.__sb.S().p).map(p=>p.nome).sort()"), ["Luminária de mesa", "Mesa de jantar"])
        with ph.expect_download(timeout=15000) as dl:
            P.set_offline(False); ph.evaluate("dispatchEvent(new Event('online'))")
        check("11 iPhone com fila de antes da restauração: não reenvia, salva num arquivo", ("nao-enviadas" in dl.value.suggested_filename, esperar(ph, "!JSON.parse(localStorage.getItem('stokbrik_v1_fila')||'[]').length"), "Pendente antigo" in [x["nome"] for x in s.no_banco("c")]), (True, True, False))
        bk.unlink()
        # 12. migração de Modelos rodando nos dois aparelhos ao mesmo tempo: um anúncio só, sem conflito falso
        check("12 modelo do backup migrado uma vez só", esperar(w, "!!window.__sb.S().an['md_m1']", 10000) and esperar(ph, "!!window.__sb.S().an['md_m1']", 10000) and (len([x for x in s.no_banco("an")]), s.no_banco("md")[0].get("migrado")), (1, "md_m1"))
        w.wait_for_timeout(800)
        check("12 sem conflito falso nos dois aparelhos", (w.evaluate("JSON.parse(localStorage.getItem('stokbrik_v1_conflitos')||'[]').length"), ph.evaluate("JSON.parse(localStorage.getItem('stokbrik_v1_conflitos')||'[]').length")), (0, 0))
        # 13. aparelho revogado perde o acesso
        did = s.api("/api/dispositivos")[1]["dispositivos"][0]["id"]; s.api("/api/dispositivos/revogar", {"id": did})
        ph.reload(); ph.wait_for_timeout(1000)
        check("13 aparelho desconectado no computador volta a pedir PIN", ph.is_visible("#fm[data-s=parear]"), True)
        w.screenshot(path=f"{OUT}/banco_windows.png")
    finally:
        b.close(); s.parar(); shutil.rmtree(s.dados, ignore_errors=True)
    check("sem erros de JavaScript nem no console", pg_err, [])

def banco_vazio(p):
    """Aparelho com dados antigos + banco central vazio: nada é enviado sozinho; só com ação explícita."""
    s = Srv(); b = p.chromium.launch()
    try:
        ctx = b.new_context(viewport={"width": 1366, "height": 768}); pg = ctx.new_page()
        pg.add_init_script("if(!sessionStorage.getItem('sbkSemente')){sessionStorage.setItem('sbkSemente','1');localStorage.setItem('stokbrik_v1'," + json.dumps(json.dumps(backup_teste())) + ")}")
        pg.goto(s.url); pg.wait_for_timeout(900)
        check("V banco vazio + aparelho com dados: pergunta antes de enviar", (pg.is_visible("#mo [data-a=srvEnviarLocal]"), s.sql("SELECT count(*) FROM docs")[0][0]), (True, 0))
        pg.screenshot(path=f"{OUT}/banco_vazio_pergunta.png")
        pg.click("#mo [data-a=srvEnviarLocal]")
        check("V 'Enviar os dados deste aparelho': tudo vai para o banco", esperar(pg, "document.querySelector('#sync').innerText.includes('Conectado')", 10000) and sorted(x["nome"] for x in s.no_banco("p")), ["Luminária de mesa", "Mesa de jantar"])
    finally: b.close(); s.parar(); shutil.rmtree(s.dados, ignore_errors=True)

def sem_servidor(p):
    """Produção (file://) e DEV continuam iguais: sem servidor central, sem fila, sem botões novos."""
    b = p.chromium.launch(); ctx = b.new_context(); pg = ctx.new_page(); pg.goto((RAIZ / "index.html").as_uri()); pg.wait_for_timeout(400)
    check("Sem servidor (file://): modo servidor desligado, sem 'Conectar celular', status local", (pg.evaluate("!!window.STOKBRIK_SERVIDOR"), pg.is_hidden("#conBtn"), "Versão local" in pg.inner_text("#sync")), (False, True, True))
    b.close()

with sync_playwright() as p:
    api_seguranca(); importacao(); sem_servidor(p); banco_vazio(p); aparelhos(p)
print("\nFALHAS:", errors or "nenhuma"); sys.exit(1 if errors else 0)
