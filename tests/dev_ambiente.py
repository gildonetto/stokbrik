"""Ambiente DEV: servidor, hot reload, persistência, instância única e encerramento.
Usa uma porta de teste (5299) e não abre janelas nem toca na produção.
Uso: python tests/dev_ambiente.py"""
import json, os, pathlib, subprocess, sys, time, urllib.request
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PORTA = 5299; BASE = f"http://127.0.0.1:{PORTA}"
errors = []
def check(label, got, want):
    ok = got == want
    print(("OK  " if ok else "FAIL"), label, "->", repr(got), "" if ok else f"(esperado {want!r})")
    if not ok: errors.append(label)
def ping():
    try: return json.load(urllib.request.urlopen(BASE + "/__dev/ping", timeout=2))
    except Exception: return None
def status(path):
    try: return urllib.request.urlopen(BASE + path, timeout=2).status
    except urllib.error.HTTPError as e: return e.code
def subir():
    return subprocess.Popen([sys.executable, str(RAIZ / "scripts" / "dev_server.py"), "--porta", str(PORTA), "--ocioso", "4"], cwd=RAIZ)

check("porta de teste livre", ping(), None)
srv = subir()
for _ in range(50):
    if ping(): break
    time.sleep(0.1)
p = ping()
check("servidor DEV responde", (p or {}).get("app"), "StokBriK-DEV")
versao = __import__("re").search(r"const VERSAO='([^']+)'", (RAIZ / "index.html").read_text(encoding="utf-8")).group(1)
check("ping informa a versão do código atual", (p or {}).get("versao"), versao)
dup = subir(); dup.wait(timeout=10)
check("segunda instância recusada (porta ocupada, código 3)", dup.returncode, 3)
check("arquivos internos não são servidos", (status("/scripts/dev_server.py"), status("/README.md"), status("/.git/HEAD")), (404, 404, 404))
check("imagens são servidas", status("/icon.png"), 200)
html = (RAIZ / "index.html").read_text(encoding="utf-8")
check("index.html do repositório não contém o código DEV", "injetado pelo servidor DEV" in html, False)

with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page()
    pg.goto(BASE + "/#estoque"); pg.wait_for_timeout(600)
    check("título da janela DEV", pg.title(), "StokBriK — DEV")
    check("selo DEV visível", pg.is_visible("#devSelo"), True)
    check("rodapé indica dados de teste", "DEV · dados de teste" in pg.inner_text("#sync"), True)
    check("app funciona (selo Beta com a versão)", pg.get_attribute(".side .beta", "aria-label"), f"Beta v{versao} · ver novidades")
    check("janela conectada ao hot reload", (ping() or {}).get("clientes"), 1)
    # persistência dos dados de teste
    pg.evaluate("localStorage.setItem('stokbrik_v1',JSON.stringify({p:{t1:{id:'t1',nome:'Produto DEV',valor:10,data:'2026-11-28',cat:'Móveis',desp:[]}},m:{},cfg:{loja:'Teste DEV'}}))")
    pg.reload(); pg.wait_for_timeout(500)
    check("dados de teste persistem após recarregar", "Produto DEV" in pg.inner_text("#view"), True)
    # hot reload: alterar um arquivo observado recarrega a página e mantém a aba
    pg.evaluate("window.__marca=1")
    alvo = RAIZ / "index.html"; st = alvo.stat()
    os.utime(alvo, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    try:
        pg.wait_for_function("window.__marca===undefined", timeout=6000); recarregou = True
    except Exception:
        recarregou = False
    os.utime(alvo, ns=(st.st_atime_ns, st.st_mtime_ns))
    check("hot reload: alteração no index.html recarrega a janela", recarregou, True)
    pg.wait_for_timeout(400)
    check("hot reload mantém a aba aberta (#estoque)", (pg.evaluate("location.hash"), "Produto DEV" in pg.inner_text("#view")), ("#estoque", True))
    r = json.load(urllib.request.urlopen(BASE + "/__dev/reload", timeout=2))
    try:
        pg.evaluate("window.__marca2=1"); pg.wait_for_function("window.__marca2===undefined", timeout=4000); forc = True
    except Exception:
        forc = False
    check("reload pedido pelo dev.ps1 chega à janela", forc, True)
    b.close()
# encerramento: sem janela conectada, o servidor sai sozinho
t0 = time.time()
try: srv.wait(timeout=15); saiu = True
except subprocess.TimeoutExpired: saiu = False; srv.kill()
check("servidor encerra sozinho quando a janela fecha", (saiu, ping()), (True, None))
print(f"(encerrou em {time.time()-t0:.1f} s)")
print("\nFALHAS:", errors or "nenhuma")
raise SystemExit(1 if errors else 0)
