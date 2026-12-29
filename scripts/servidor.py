#!/usr/bin/env python3
"""StokBriK — SERVIDOR CENTRAL (v2.27). Um único banco (SQLite) no computador, usado pelo Windows e pelo iPhone.

* Só biblioteca padrão do Python. Porta 5200. Aceita apenas loopback, redes privadas (RFC 1918) e 100.64.0.0/10 (Tailscale, futuro).
* Banco: %LOCALAPPDATA%\\StokBriK\\servidor\\stokbrik.db (WAL). O celular nunca acessa o arquivo: tudo passa pela API.
* Documentos no mesmo formato da sincronização do app: id 'k_id' (ou 'cfg_main'), corpo {k, v}.
  Cada gravação tem um 'op' único (repetir não duplica), uma 'base' (rev conhecida; diferente da atual = conflito 409)
  e gera um 'seq' global crescente. Exclusão é lógica (apagado=1). 'instancia' muda quando o banco é substituído.
* Segurança: Host e Origin conferidos (contra CSRF e DNS rebinding), cabeçalho X-StokBriK obrigatório na API,
  token (Bearer) para aparelhos que não são o próprio computador, PIN de pareamento de 6 dígitos válido por 10 minutos
  só quando aberto no computador, limite de tentativas, tokens guardados apenas como hash e revogáveis.
* Avisos de mudança por SSE (/api/eventos) com sinal de vida a cada 15 s.
* Backup do .db ao iniciar, a cada 24 h e antes de restaurar/importar (mantém os 20 últimos).
Uso: python scripts/servidor.py [--porta 5200] [--dados PASTA] [--sem-confiar-loopback]"""
import argparse, base64, datetime, hashlib, hmac, http.server, ipaddress, json, os, pathlib, re, secrets, socket, sqlite3, sys, threading, time, uuid
from urllib.parse import urlsplit

RAIZ = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import qr  # noqa: E402
try:
    from contas import Contas  # noqa: E402  (v2.49: contas com login próprio)
except ImportError:
    Contas = None

COLS = ["p", "m", "c", "b", "md", "an", "tp"]
ESTATICOS = {"/": "index.html", "/index.html": "index.html", "/manifest.webmanifest": "manifest.webmanifest",
             "/logo.png": "logo.png", "/sbk.png": "sbk.png", "/logo-escuro.png": "logo-escuro.png", "/sbk-escuro.png": "sbk-escuro.png", "/icon.png": "icon.png", "/sw.js": "sw.js"}
TIPOS = {".html": "text/html; charset=utf-8", ".png": "image/png", ".ico": "image/x-icon", ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json", ".js": "text/javascript; charset=utf-8"}
REDES = [ipaddress.ip_network(r) for r in ("127.0.0.0/8", "::1/128", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "fe80::/10")]
PIN_VALIDADE = 600          # 10 minutos
FALHAS_IP, FALHAS_GLOBAL, JANELA_FALHAS = 5, 20, 600
BACKUPS_MANTER = 20

def agora(): return datetime.datetime.now().isoformat(timespec="seconds")
def versao_app():
    try: return re.search(r"const VERSAO='([^']+)'", (RAIZ / "index.html").read_text(encoding="utf-8")).group(1)
    except Exception: return "?"
def acesso_valido(jwt, aud):
    """Segundo alarme do modo público: exige o token do Cloudflare Access desta aplicação, dentro da validade.
    A ASSINATURA é conferida pelo cloudflared ("Protect with Access" na rota); aqui só se lê o conteúdo."""
    try:
        meio = (jwt or "").split(".")
        if len(meio) != 3: return False
        d = json.loads(base64.urlsafe_b64decode(meio[1] + "=" * (-len(meio[1]) % 4)))
        auds = d.get("aud"); auds = auds if isinstance(auds, list) else [auds]
        return aud in auds and float(d.get("exp", 0)) > time.time() - 60
    except (ValueError, TypeError, AttributeError): return False
def versao_casco():
    """Muda sempre que o app muda: é o que faz o service worker instalado se atualizar sozinho."""
    h = hashlib.sha256()
    for n in ("index.html", "sw.js", "manifest.webmanifest"):
        try: h.update((RAIZ / n).read_bytes())
        except OSError: pass
    return f"{versao_app()}-{h.hexdigest()[:10]}"
def ips_locais():
    ips = set()
    try:
        for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET): ips.add(i[4][0])
    except OSError: pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("192.0.2.1", 9)); ips.add(s.getsockname()[0]); s.close()
    except OSError: pass
    ips |= set(tailscale()["ips"])
    # Tailscale primeiro: o endereço 100.x funciona em casa e fora (dados móveis); o da rede local só no Wi-Fi de casa
    return sorted((ip for ip in ips if not ip.startswith(("127.", "169.254.")) and ip_permitido(ip)), key=lambda ip: (not ip.startswith("100."), ip))
_TS = {"t": 0, "ips": [], "nomes": []}
def tailscale():
    """IPs (100.x) e nomes MagicDNS deste PC no Tailscale, se ele estiver instalado e conectado (cache de 60 s).
    Permitem abrir o StokBriK pelo iPhone fora de casa (dados móveis) sem abrir portas no roteador."""
    if time.time() - _TS["t"] < 60: return _TS
    _TS["t"] = time.time(); _TS["ips"], _TS["nomes"] = [], []
    exe = next((p for p in (os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe"), "tailscale") if p == "tailscale" or os.path.exists(p)), None)
    try:
        import subprocess
        r = subprocess.run([exe, "status", "--json"], capture_output=True, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        j = json.loads(r.stdout or b"{}"); eu = j.get("Self") or {}
        if j.get("BackendState") == "Running" and eu.get("Online", True):
            _TS["ips"] = [ip for ip in eu.get("TailscaleIPs") or [] if ":" not in ip]
            dns = (eu.get("DNSName") or "").rstrip(".").lower()
            if dns: _TS["nomes"] = [dns, dns.split(".")[0]]
    except Exception: pass
    return _TS

def ip_permitido(ip):
    try: a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError: return False
    if getattr(a, "ipv4_mapped", None): a = a.ipv4_mapped
    return any(a in r for r in REDES)
def eh_loopback(ip):
    try: a = ipaddress.ip_address(ip.split("%")[0]); a = getattr(a, "ipv4_mapped", None) or a; return a.is_loopback
    except ValueError: return False

class Banco:
    def __init__(self, pasta):
        self.pasta = pathlib.Path(pasta); self.pasta.mkdir(parents=True, exist_ok=True); (self.pasta / "backups").mkdir(exist_ok=True)
        self.arquivo = self.pasta / "stokbrik.db"; self.lock = threading.RLock(); self.mudou = threading.Condition()
        self.c = sqlite3.connect(str(self.arquivo), check_same_thread=False, isolation_level=None, timeout=10)
        for pr in ("PRAGMA journal_mode=WAL", "PRAGMA synchronous=FULL", "PRAGMA busy_timeout=10000"): self.c.execute(pr)
        self.c.executescript("""
          CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY, k TEXT NOT NULL, v TEXT NOT NULL, rev INTEGER NOT NULL, seq INTEGER NOT NULL,
                                          apagado INTEGER NOT NULL DEFAULT 0, atualizado TEXT NOT NULL, por TEXT);
          CREATE INDEX IF NOT EXISTS docs_seq ON docs(seq);
          CREATE TABLE IF NOT EXISTS meta(chave TEXT PRIMARY KEY, valor TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS ops(op TEXT PRIMARY KEY, resultado TEXT NOT NULL, quando REAL NOT NULL);
          CREATE TABLE IF NOT EXISTS dispositivos(hash TEXT PRIMARY KEY, nome TEXT, criado TEXT, ultimo TEXT, ip TEXT);""")
        with self.lock:
            if self.meta("instancia") is None: self.set_meta("instancia", uuid.uuid4().hex)
            if self.meta("seq") is None: self.set_meta("seq", "0")
            self.c.execute("DELETE FROM ops WHERE quando < ?", (time.time() - 30 * 86400,))
    def meta(self, k):  # a conexão é única: todo acesso passa pela trava (threads do SSE leem enquanto outra grava)
        with self.lock:
            r = self.c.execute("SELECT valor FROM meta WHERE chave=?", (k,)).fetchone(); return r[0] if r else None
    def set_meta(self, k, v):
        with self.lock: self.c.execute("INSERT INTO meta(chave,valor) VALUES(?,?) ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor", (k, str(v)))
    def avisar(self, extra=None):
        with self.mudou: self.ultimo_aviso = extra; self.mudou.notify_all()
    def estado(self):
        with self.lock:
            linhas = self.c.execute("SELECT id,k,v,rev FROM docs WHERE apagado=0 ORDER BY id").fetchall()
            return {"instancia": self.meta("instancia"), "seq": int(self.meta("seq")), "docs": [{"id": i, "k": k, "v": json.loads(v), "rev": r} for i, k, v, r in linhas]}
    def contagem(self):
        with self.lock:
            return dict(self.c.execute("SELECT k,count(*) FROM docs WHERE apagado=0 GROUP BY k").fetchall())
    @staticmethod
    def valida(id_, body):
        if not isinstance(id_, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{1,120}", id_): return "id inválido"
        if body is None: return None
        if not isinstance(body, dict) or not isinstance(body.get("k"), str) or not isinstance(body.get("v"), dict): return "corpo inválido"
        k = body["k"]
        if k == "cfg": return None if id_ == "cfg_main" else "id de configuração inválido"
        if k not in COLS: return "coleção desconhecida"
        if id_ != f"{k}_{body['v'].get('id')}": return "id não corresponde ao registro"
        return None
    def gravar(self, op, id_, body, base, por):
        """Idempotente por 'op'. base = rev que o aparelho conhecia (0 = não existia). Regras:
           set em doc inexistente/apagado: aceita com base 0 (ou a rev do apagado); set em doc vivo: base tem que ser a rev atual;
           delete em doc inexistente/apagado: sucesso sem mudança; delete em doc vivo: base tem que ser a rev atual."""
        if not isinstance(op, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{6,64}", op): return 400, {"erro": "op inválido"}
        e = self.valida(id_, body)
        if e: return 400, {"erro": e}
        try: base = int(base or 0)
        except (TypeError, ValueError): return 400, {"erro": "base inválida"}
        with self.lock:
            self.c.execute("BEGIN IMMEDIATE")
            try:
                r = self.c.execute("SELECT resultado FROM ops WHERE op=?", (op,)).fetchone()
                if r: self.c.execute("COMMIT"); return 200, {**json.loads(r[0]), "repetido": True}
                cur = self.c.execute("SELECT k,v,rev,apagado FROM docs WHERE id=?", (id_,)).fetchone()
                vivo = bool(cur and not cur[3]); rev_atual = cur[2] if cur else 0
                seq = int(self.meta("seq")); mudou = False
                if body is None:
                    if not vivo: res = {"ok": True, "rev": rev_atual, "seq": seq, "semMudanca": True}
                    elif base != rev_atual: res = {"ok": False, "conflito": True, "atual": {"id": id_, "k": cur[0], "v": json.loads(cur[1]), "rev": rev_atual}}
                    else:
                        seq += 1; self.c.execute("UPDATE docs SET apagado=1, rev=?, seq=?, atualizado=?, por=? WHERE id=?", (rev_atual + 1, seq, agora(), por, id_))
                        res = {"ok": True, "rev": rev_atual + 1, "seq": seq}; mudou = True
                else:
                    if vivo and base != rev_atual:
                        res = {"ok": False, "conflito": True, "atual": {"id": id_, "k": cur[0], "v": json.loads(cur[1]), "rev": rev_atual}}
                    elif not vivo and base not in (0, rev_atual):
                        res = {"ok": False, "conflito": True, "atual": None}
                    else:
                        seq += 1; nova = rev_atual + 1
                        self.c.execute("""INSERT INTO docs(id,k,v,rev,seq,apagado,atualizado,por) VALUES(?,?,?,?,?,0,?,?)
                                          ON CONFLICT(id) DO UPDATE SET k=excluded.k, v=excluded.v, rev=excluded.rev, seq=excluded.seq, apagado=0, atualizado=excluded.atualizado, por=excluded.por""",
                                       (id_, body["k"], json.dumps(body["v"], ensure_ascii=False), nova, seq, agora(), por))
                        res = {"ok": True, "rev": nova, "seq": seq}; mudou = True
                if mudou: self.set_meta("seq", seq)
                self.c.execute("INSERT INTO ops(op,resultado,quando) VALUES(?,?,?)", (op, json.dumps(res), time.time()))
                self.c.execute("COMMIT")
            except Exception:
                self.c.execute("ROLLBACK"); raise
        if mudou: self.avisar({"seq": res["seq"]})
        return (200 if res.get("ok") else 409), res
    @staticmethod
    def docs_do_backup(j):
        """Converte um backup do app ({p:{..}, m:{..}, ..., cfg}) em documentos — o mesmo mapeamento do pushAll() do app."""
        if not isinstance(j, dict) or not isinstance(j.get("p"), dict): raise ValueError("arquivo de backup inválido (sem produtos)")
        docs = []
        for k in COLS:
            col = j.get(k) or {}
            if not isinstance(col, dict): raise ValueError(f"coleção '{k}' inválida")
            for i, v in col.items():
                if not isinstance(v, dict) or str(v.get("id")) != str(i): raise ValueError(f"registro inválido em '{k}': {i}")
                docs.append((f"{k}_{i}", k, v))
        cfg = j.get("cfg")
        if isinstance(cfg, dict): cfg = {kk: vv for kk, vv in cfg.items() if kk != "meta"}; docs.append(("cfg_main", "cfg", cfg))
        return docs
    @staticmethod
    def resumo(docs):
        """Contagem por coleção e hash do conteúdo (ordem estável) — para conferir importações."""
        cont, h = {}, hashlib.sha256()
        for id_, k, v in sorted(docs, key=lambda d: d[0]):
            cont[k] = cont.get(k, 0) + 1; h.update(id_.encode()); h.update(json.dumps(v, sort_keys=True, ensure_ascii=False).encode())
        return cont, h.hexdigest()
    def restaurar(self, docs, por, rotulo="restaurar"):
        """Substitui TODO o conteúdo de forma atômica (backup antes), troca a 'instancia' e avisa os aparelhos para recarregar."""
        arq = self.backup(rotulo)
        with self.lock:
            self.c.execute("BEGIN IMMEDIATE")
            try:
                seq = int(self.meta("seq")) + 1
                self.c.execute("DELETE FROM docs"); self.c.execute("DELETE FROM ops")
                for id_, k, v in docs:
                    self.c.execute("INSERT INTO docs(id,k,v,rev,seq,apagado,atualizado,por) VALUES(?,?,?,?,?,0,?,?)", (id_, k, json.dumps(v, ensure_ascii=False), 1, seq, agora(), por))
                self.set_meta("seq", seq); self.set_meta("instancia", uuid.uuid4().hex)
                self.c.execute("COMMIT")
            except Exception:
                self.c.execute("ROLLBACK"); raise
        relido = [(d["id"], d["k"], d["v"]) for d in self.estado()["docs"]]
        esperado, obtido = self.resumo(docs), self.resumo(relido)
        self.avisar({"seq": seq, "recarregar": True})
        return {"ok": esperado == obtido, "contagem": obtido[0], "hash": obtido[1], "backup": str(arq), "instancia": self.meta("instancia")}
    def backup(self, rotulo="auto"):
        pasta = self.pasta / "backups"; nome = pasta / f"stokbrik-{datetime.datetime.now():%Y%m%d-%H%M%S}-{rotulo}.db"
        with self.lock:
            dst = sqlite3.connect(str(nome)); self.c.backup(dst); dst.close()
        antigos = sorted(pasta.glob("stokbrik-*.db"), key=lambda p: p.stat().st_mtime)
        for p in antigos[:-BACKUPS_MANTER]:
            try: p.unlink()
            except OSError: pass
        return nome
    # aparelhos
    def parear(self, nome, ip):
        token = secrets.token_urlsafe(32); h = hashlib.sha256(token.encode()).hexdigest()
        with self.lock: self.c.execute("INSERT INTO dispositivos(hash,nome,criado,ultimo,ip) VALUES(?,?,?,?,?)", (h, (nome or "Aparelho")[:40], agora(), agora(), ip))
        return token
    def autorizado(self, token, ip):
        if not token: return False
        h = hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            r = self.c.execute("SELECT hash FROM dispositivos WHERE hash=?", (h,)).fetchone()
            if r: self.c.execute("UPDATE dispositivos SET ultimo=?, ip=? WHERE hash=?", (agora(), ip, h))
        return bool(r)
    def dispositivos(self):
        with self.lock: return [{"id": h[:12], "nome": n, "criado": c, "ultimo": u, "ip": ip} for h, n, c, u, ip in self.c.execute("SELECT hash,nome,criado,ultimo,ip FROM dispositivos ORDER BY criado")]
    def revogar(self, id_curto):
        with self.lock: return self.c.execute("DELETE FROM dispositivos WHERE substr(hash,1,12)=?", (id_curto,)).rowcount

class Pareamento:
    def __init__(self): self.pin, self.expira, self.falhas, self.global_ = None, 0, {}, []; self.lock = threading.Lock()
    def abrir(self):
        with self.lock: self.pin = f"{secrets.randbelow(10**6):06d}"; self.expira = time.time() + PIN_VALIDADE; self.global_ = []; return self.pin, self.expira
    def fechar(self):
        with self.lock: self.pin, self.expira = None, 0
    def conferir(self, pin, ip):
        with self.lock:
            t = time.time(); self.falhas[ip] = [x for x in self.falhas.get(ip, []) if t - x < JANELA_FALHAS]; self.global_ = [x for x in self.global_ if t - x < JANELA_FALHAS]
            if len(self.falhas[ip]) >= FALHAS_IP or len(self.global_) >= FALHAS_GLOBAL: return "bloqueado"
            if not self.pin or t > self.expira: return "fechado"
            if isinstance(pin, str) and hmac.compare_digest(pin.strip(), self.pin): self.pin, self.expira = None, 0; return "ok"  # PIN de uso único
            self.falhas[ip].append(t); self.global_.append(t); return "errado"

class Servidor(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"): self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

def criar(porta, pasta, confiar_loopback=True, host="0.0.0.0", remoto_ua=None, publico=None, aud=None, contas=False, correio=None):
    """publico: endereço https do app hospedado atrás do Cloudflare Access (aud = identificador da aplicação). Nesse
    modo o túnel é a única porta de entrada: só o Host público é aceito, todo pedido precisa do token do Access, todo pedido que passa pelas barreiras conta como
    autenticado (sem PIN) e nada é tratado como "o computador" (pareamento, aparelhos, info e parar ficam fechados).
    contas (v2.49): várias pessoas, cada uma com e-mail, senha e banco próprios. O login do app substitui o Cloudflare Access
    (aud não é exigido) e nada é tratado como "o computador". Sem publico, roda em http://127.0.0.1 (DEV e testes)."""
    pub = urlsplit(publico).netloc.lower() if publico else None
    if publico and (urlsplit(publico).scheme != "https" or not pub): raise ValueError("--publico deve ser um endereço https://")
    if contas and not Contas: raise RuntimeError("módulo de contas ausente (scripts/contas.py)")
    if pub and not aud and not contas: raise ValueError("--publico exige --aud (identificador da aplicação no Cloudflare Access)")
    if pub or contas: confiar_loopback = False
    par = Pareamento(); log_arq = pathlib.Path(pasta) / "servidor.log"; versao = versao_app()
    lan = [] if pub else ips_locais(); parar = threading.Event(); casco = versao_casco()
    def log(t):
        try:
            with open(log_arq, "a", encoding="utf-8") as f: f.write(f"{agora()} {t}\n")
        except OSError: pass
    ct = Contas(pasta, publico or f"http://127.0.0.1:{porta}", correio=correio, log=log, Banco=Banco) if contas else None
    banco = None if ct else Banco(pasta)
    COOKIE = "__Host-sbk" if pub else "sbk_sessao"
    cache = {"t": 0, "h": set()}
    def hosts_ok():  # IPs da máquina mudam pouco: recalcula no máximo a cada 30 s
        if pub: return {pub}
        if time.time() - cache["t"] > 30:
            cache["h"] = {f"127.0.0.1:{porta}", f"localhost:{porta}", f"[::1]:{porta}"} | {f"{ip}:{porta}" for ip in ips_locais()} | {f"{n}:{porta}" for n in tailscale()["nomes"]}; cache["t"] = time.time()
        return cache["h"]

    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "StokBriK"; sys_version = ""
        def log_message(self, fmt, *a): log(f"{self.client_address[0]} {fmt % a}")  # sob pythonw não há stderr
        def ip(self): return self.client_address[0]
        def ipc(self):
            """v2.49.1: IP do VISITANTE, só para limites de tentativa e registro. Pelo túnel todo pedido chega do mesmo
            endereço (o cloudflared); o Cloudflare manda o do visitante em CF-Connecting-IP. Só no modo público: na rede
            local qualquer um poderia inventar o cabeçalho para escapar dos limites. As barreiras usam sempre self.ip()."""
            if pub:
                v = (self.headers.get("CF-Connecting-IP") or "").strip()
                try: return str(ipaddress.ip_address(v))
                except ValueError: pass
            return self.ip()
        def local(self):  # remoto_ua (só testes) apenas REDUZ a confiança: trata um navegador local como outro aparelho
            return confiar_loopback and eh_loopback(self.ip()) and not (remoto_ua and remoto_ua in (self.headers.get("User-Agent") or ""))
        def enviar(self, cod, corpo, tipo="application/json; charset=utf-8", extra=None):
            dados = corpo if isinstance(corpo, bytes) else (json.dumps(corpo, ensure_ascii=False).encode() if not isinstance(corpo, str) else corpo.encode())
            self.send_response(cod); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(dados)))
            self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer")
            if pub: self.send_header("X-Frame-Options", "DENY"); self.send_header("Strict-Transport-Security", "max-age=31536000")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD": self.wfile.write(dados)
        def barreiras(self, api):
            """IP da rede local, Host conhecido (contra DNS rebinding), Origin igual ao Host (contra CSRF)."""
            if not ip_permitido(self.ip()): self.enviar(403, {"erro": "fora da rede local"}); log(f"recusado ip {self.ip()}"); return False
            hst = (self.headers.get("Host") or "").lower()
            if hst.startswith("localhost:"):
                self.enviar(301, b"", "text/plain", {"Location": f"http://127.0.0.1:{porta}{self.path}"}); return False  # uma origem só (um localStorage só)
            if hst not in hosts_ok(): self.enviar(421, {"erro": "host não reconhecido"}); log(f"recusado host {hst!r} de {self.ip()}"); return False
            org = self.headers.get("Origin")
            if org and urlsplit(org).netloc.lower() != hst: self.enviar(403, {"erro": "origem recusada"}); log(f"recusada origem {org!r}"); return False
            if pub and (urlsplit(org).scheme != "https" if org else False): self.enviar(403, {"erro": "origem recusada"}); return False
            if pub and not ct and not acesso_valido(self.headers.get("Cf-Access-Jwt-Assertion"), aud):
                self.close_connection = True; self.enviar(403, {"erro": "acesso não autorizado"}); log(f"recusado sem Access: {self.command} {urlsplit(self.path).path}"); return False
            if api and self.headers.get("X-StokBriK") != "1": self.enviar(403, {"erro": "cabeçalho ausente"}); return False
            return True
        def token(self):
            a = self.headers.get("Authorization") or ""
            return a[7:].strip() if a.startswith("Bearer ") else ""
        def autenticado(self):
            if ct: return self.conta() is not None
            return self.local() or bool(pub) or banco.autorizado(self.token(), self.ip())
        # ---- v2.49: contas ----
        def sessao_cookie(self):
            for parte in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = parte.strip().partition("=")
                if k == COOKIE: return v
            return ""
        def parse_request(self):  # a conexão é reaproveitada (HTTP/1.1 e o túnel): a conta vale só para UM pedido
            self.__dict__.pop("_conta", None)
            return super().parse_request()
        def conta(self):
            if "_conta" not in self.__dict__: self._conta = ct.sessao(self.sessao_cookie()) if ct else None
            return self._conta
        def bd(self): return ct.banco(self.conta()["id"]) if ct else banco
        def cookie(self, token):
            if token is None: return {"Set-Cookie": f"{COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" + ("; Secure" if pub else "")}
            return {"Set-Cookie": f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={30 * 86400}" + ("; Secure" if pub else "")}
        def conta_confere(self):
            """O app manda o id da conta que carregou. Outra conta entrou neste navegador (outra aba) = recarregar, nunca gravar no lugar errado."""
            if not ct: return True
            if self.headers.get("X-StokBriK-Conta") != self.conta()["id"]:
                self.enviar(409, {"ok": False, "contaMudou": True, "erro": "Você entrou com outra conta neste navegador. Recarregue a página."}); return False
            return True
        def rotas_conta(self, p, j):
            ua = self.headers.get("User-Agent") or ""
            if p == "/api/conta/entrar":
                cod, r, tok = ct.entrar(j.get("email"), j.get("senha"), self.ipc(), ua)
                log(f"entrar {self.ipc()}: {cod}"); return self.enviar(cod, r, extra=self.cookie(tok) if tok else None)
            if p == "/api/conta/sair": ct.sair(self.sessao_cookie()); return self.enviar(200, {"ok": True}, extra=self.cookie(None))
            if p == "/api/conta/esqueci": cod, r = ct.esqueci(j.get("email"), self.ipc()); return self.enviar(cod, r)
            if p == "/api/conta/link": cod, r = ct.ver_link(j.get("t"), self.ipc()); return self.enviar(cod, r)
            if p == "/api/conta/senha":
                cod, r, tok = ct.definir_senha(j.get("t"), j.get("senha"), self.ipc(), ua)
                log(f"definir senha {self.ipc()}: {cod}"); return self.enviar(cod, r, extra=self.cookie(tok) if tok else None)
            return self.enviar(404, {"erro": "rota desconhecida"})
        def corpo(self, limite=50 * 1024 * 1024):
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json": raise ValueError("Content-Type deve ser application/json")
            n = int(self.headers.get("Content-Length") or 0)
            if n > limite: raise ValueError("corpo grande demais")
            return json.loads(self.rfile.read(n) or b"null")
        def do_HEAD(self): self.do_GET()
        def do_GET(self):
            p = urlsplit(self.path).path
            if not p.startswith("/api/"):
                if not self.barreiras(False): return
                return self.estatico(p)
            if not self.barreiras(True): return
            if p == "/api/ping":
                if ct: return self.enviar(200, {"app": "StokBriK-Servidor", "versao": versao, "contas": True, "autenticado": self.autenticado()})
                return self.enviar(200, {"app": "StokBriK-Servidor", "versao": versao, "instancia": banco.meta("instancia"), "local": self.local(), "autenticado": self.autenticado()})
            if not self.autenticado(): return self.enviar(401, {"erro": "entre com seu e-mail e senha" if ct else "aparelho não pareado", "login": bool(ct)})
            if p == "/api/conta/eu":
                if not ct: return self.enviar(404, {"erro": "rota desconhecida"})
                c = self.conta(); return self.enviar(200, {"id": c["id"], "email": c["email"], "nome": c["nome"], "status": c["status"], "criado": c["criado"], "aparelhos": ct.aparelhos(c["id"])})
            if not self.conta_confere(): return
            if p == "/api/estado": return self.enviar(200, self.bd().estado())
            if p == "/api/eventos": return self.eventos()
            if p == "/api/dispositivos" and self.local(): return self.enviar(200, {"dispositivos": banco.dispositivos()})
            if p == "/api/info" and self.local(): return self.enviar(200, {"urls": [f"http://{ip}:{porta}/" for ip in ips_locais()], "contagem": banco.contagem(), "banco": str(banco.arquivo), "instancia": banco.meta("instancia")})
            return self.enviar(404, {"erro": "rota desconhecida"})
        def do_POST(self):
            p = urlsplit(self.path).path
            if not self.barreiras(True): return
            try: j = self.corpo(16 * 1024 if p.startswith("/api/conta/") else 50 * 1024 * 1024)
            except (ValueError, json.JSONDecodeError) as e: return self.enviar(400, {"erro": str(e)})
            if ct and p in ("/api/conta/trocar-senha", "/api/conta/sair-outros"):  # v2.49.2: só com sessão, de dentro do app
                if not self.autenticado(): return self.enviar(401, {"erro": "entre com seu e-mail e senha", "login": True})
                if not self.conta_confere(): return
                j = j if isinstance(j, dict) else {}
                if p == "/api/conta/sair-outros": return self.enviar(200, {"ok": True, "encerradas": ct.sair_outros(self.conta()["id"], self.sessao_cookie())})
                cod, r = ct.trocar_senha(self.conta()["id"], j.get("atual"), j.get("nova"), self.sessao_cookie(), self.ipc()); log(f"trocar senha {self.ipc()}: {cod}")
                return self.enviar(cod, r)
            if ct and p.startswith("/api/conta/"): return self.rotas_conta(p, j if isinstance(j, dict) else {})
            if ct and p == "/api/parear": return self.enviar(404, {"erro": "rota desconhecida"})
            if p == "/api/parear":
                r = par.conferir((j or {}).get("pin"), self.ip()); log(f"parear {self.ip()}: {r}")
                if r == "ok": return self.enviar(200, {"token": banco.parear((j or {}).get("nome"), self.ip())})
                return self.enviar(429 if r == "bloqueado" else 403, {"erro": {"bloqueado": "Muitas tentativas. Aguarde 10 minutos.", "fechado": "Abra “Conectar celular” no computador para gerar um PIN.", "errado": "PIN incorreto."}[r]})
            if not self.autenticado(): return self.enviar(401, {"erro": "entre com seu e-mail e senha" if ct else "aparelho não pareado", "login": bool(ct)})
            if ct:
                if not self.conta_confere(): return
                if p in ("/api/gravar", "/api/restaurar") and self.conta()["status"] != "ativa":
                    return self.enviar(402, {"ok": False, "suspensa": True, "erro": "Sua conta está pausada. Os dados continuam aqui, só para consulta."})
            bd = self.bd()
            if p == "/api/gravar":
                j = j or {}
                if j.get("instancia") and j["instancia"] != bd.meta("instancia"): return self.enviar(409, {"ok": False, "instanciaMudou": True, "instancia": bd.meta("instancia")})
                try: cod, r = bd.gravar(j.get("op"), j.get("id"), j.get("body"), j.get("base"), self.ip())
                except sqlite3.Error as e: log(f"erro sqlite: {e}"); return self.enviar(503, {"erro": "banco ocupado, tente de novo"})
                return self.enviar(cod, r)
            if p == "/api/restaurar":
                try: docs = Banco.docs_do_backup(j)
                except ValueError as e: return self.enviar(400, {"erro": str(e)})
                r = bd.restaurar(docs, self.ip()); log(f"restaurar por {self.ip()}: {r['contagem']} ok={r['ok']}")
                return self.enviar(200 if r["ok"] else 500, r)
            if self.local():
                if p == "/api/parear/abrir":
                    pin, exp = par.abrir(); urls = [f"http://{ip}:{porta}/" for ip in ips_locais()]
                    return self.enviar(200, {"pin": pin, "expira": exp, "validade": PIN_VALIDADE, "urls": urls, "qr": qr.svg(qr.gerar(urls[0])) if urls else ""})
                if p == "/api/parear/fechar": par.fechar(); return self.enviar(200, {"ok": True})
                if p == "/api/dispositivos/revogar": return self.enviar(200, {"removidos": bd.revogar(str((j or {}).get("id", "")))})
                if p == "/api/parar": self.enviar(200, {"ok": True}); parar.set(); threading.Thread(target=srv.shutdown, daemon=True).start(); return
            return self.enviar(404, {"erro": "rota desconhecida"})
        def estatico(self, p):
            if p.startswith("/icons/") and re.fullmatch(r"/icons/[a-z0-9\-]+\.(png|ico|svg)", p): arq = RAIZ / p.lstrip("/")
            elif p in ESTATICOS: arq = RAIZ / ESTATICOS[p]
            elif ct and p in ("/entrar", "/criar-senha"): arq = RAIZ / "index.html"  # v2.49: telas de login e de criar senha (o próprio app)
            else: return self.enviar(404, b"nao encontrado", "text/plain")
            if not arq.is_file(): return self.enviar(404, b"nao encontrado", "text/plain")
            dados = arq.read_bytes()
            if arq.name == "index.html":  # o app sabe, já na carga, que está no servidor central (antes de qualquer gravação)
                cfg = {"porta": porta, "local": self.local(), "versaoServidor": versao, "publico": bool(pub)}
                if ct:
                    c = self.conta(); cfg["contas"] = True
                    if c: cfg["conta"], cfg["email"], cfg["status"], cfg["desde"] = c["id"], c["email"], c["status"], c["criado"][:10]
                cfg = json.dumps(cfg, ensure_ascii=False).replace("<", "\\u003c")
                dados = dados.replace(b"<head>", f"<head>\n<script>window.STOKBRIK_SERVIDOR={cfg};</script>".encode(), 1)
            if arq.name == "index.html" and pub:  # o iOS baixa o ícone da Tela de Início sem o cookie do Access: ele vai na própria página
                png = base64.b64encode((RAIZ / "icons" / "apple-touch-icon.png").read_bytes())
                dados = re.sub(rb'(rel="apple-touch-icon" href=")[^"]*', lambda m: m.group(1) + b"data:image/png;base64," + png, dados, count=1)
            if arq.name == "sw.js": dados = dados.replace(b"__CASCO__", casco.encode())
            self.enviar(200, dados, TIPOS.get(arq.suffix, "application/octet-stream"))
        def eventos(self):
            self.send_response(200); self.send_header("Content-Type", "text/event-stream; charset=utf-8"); self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close"); self.send_header("X-Accel-Buffering", "no"); self.end_headers(); self.close_connection = True
            banco = self.bd()
            visto = {"seq": int(banco.meta("seq")), "instancia": banco.meta("instancia")}
            try:
                self.wfile.write(f"event: seq\ndata: {json.dumps(visto)}\n\n".encode()); self.wfile.flush()
                while not parar.is_set():
                    with banco.mudou:
                        banco.mudou.wait(15)
                        av = getattr(banco, "ultimo_aviso", None)
                    msg = {"seq": int(banco.meta("seq")), "instancia": banco.meta("instancia")}
                    if av and av.get("recarregar"): msg["recarregar"] = True
                    if msg != visto: self.wfile.write(f"event: seq\ndata: {json.dumps(msg)}\n\n".encode()); visto = msg
                    else: self.wfile.write(b": ok\n\n")  # sinal de vida (detecta conexão caída; iOS fecha conexões ociosas)
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError): pass

    srv = Servidor((host, porta), H)
    def backups_diarios():
        while not parar.wait(24 * 3600):
            for b in ([ct.banco(i) for i in ct.ids_com_dados()] if ct else [banco]):
                try: b.backup("diario")
                except Exception as e: log(f"backup diário falhou ({b.pasta}): {e}")
    if banco: banco.backup("inicio")
    threading.Thread(target=backups_diarios, daemon=True).start()
    def acordar_sse():  # na parada, libera as conexões SSE presas
        parar.wait()
        for b in (ct.bancos_abertos() if ct else [banco]): b.avisar()
    threading.Thread(target=acordar_sse, daemon=True).start()
    log(f"servidor iniciado porta {porta} pasta {pasta} versão {versao} urls {lan}")
    srv.contas = ct
    return srv, (ct or banco), parar

def main():
    a = argparse.ArgumentParser(); a.add_argument("--porta", type=int, default=5200)
    a.add_argument("--dados", default=os.path.join(os.environ.get("LOCALAPPDATA", str(pathlib.Path.home())), "StokBriK", "servidor"))
    a.add_argument("--host", default="0.0.0.0"); a.add_argument("--sem-confiar-loopback", action="store_true")
    a.add_argument("--tratar-como-remoto", default=None, help="(testes) User-Agent contendo este texto é tratado como outro aparelho")
    a.add_argument("--publico", default=None, help="https://endereço do app hospedado atrás do Cloudflare Access")
    a.add_argument("--aud", default=None, help="Application Audience (AUD) da aplicação no Cloudflare Access")
    a.add_argument("--contas", action="store_true", help="v2.49: várias contas com e-mail e senha (substitui o Cloudflare Access)")
    o = a.parse_args()
    pathlib.Path(o.dados).mkdir(parents=True, exist_ok=True)
    try: srv, banco, parar = criar(o.porta, o.dados, not o.sem_confiar_loopback, o.host, o.tratar_como_remoto, o.publico, o.aud, o.contas)
    except OSError as e:
        with open(pathlib.Path(o.dados) / "servidor.log", "a", encoding="utf-8") as f: f.write(f"{agora()} porta {o.porta} ocupada: {e}\n")
        sys.exit(3)
    (pathlib.Path(o.dados) / "servidor.pid").write_text(str(os.getpid()))
    try: srv.serve_forever()
    finally: parar.set(); srv.server_close()

if __name__ == "__main__": main()
