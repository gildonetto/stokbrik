"""StokBriK — CONTAS (v2.49). Só biblioteca padrão do Python.

* Não existe cadastro aberto: uma conta nasce por um convite do dono (scripts/contas-admin.py).
  Ela nasce "pendente", sem senha, e recebe por e-mail um link de uso único para a pessoa CRIAR a própria senha.
  Nunca se manda senha por e-mail.
* Registro em contas.db (pasta do servidor). Cada conta tem o PRÓPRIO banco: contas/<id>/stokbrik.db (a mesma classe
  Banco do servidor, sem coluna de conta nas consultas: não há como uma consulta esquecida misturar contas).
* Senha: scrypt (n=2^14, r=8, p=1) com sal aleatório; só o resultado fica guardado. Sessão: código aleatório num cookie
  HttpOnly; o servidor guarda só o hash. Links de senha: hash, uso único, prazo. Trocar a senha encerra todas as sessões.
* Respostas que não revelam se um e-mail existe ("e-mail ou senha incorretos", "se existir, enviamos").
* Limite de tentativas na memória do servidor, por e-mail e por IP."""
import base64, datetime, hashlib, hmac, json, pathlib, re, secrets, sqlite3, threading, time

SESSAO_DIAS = 30
LINK_CRIAR_H, LINK_REDEFINIR_H = 72, 2
SENHA_MIN, SENHA_MAX = 8, 200
STATUS = ("pendente", "ativa", "suspensa", "cancelada")
EMAIL_RE = re.compile(r"[^@\s]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}")
# janelas de limite: (máximo, segundos)
LIM_ENTRAR_EMAIL, LIM_ENTRAR_IP = (8, 900), (30, 900)
LIM_ESQUECI_EMAIL, LIM_ESQUECI_IP = (3, 3600), (10, 3600)
LIM_LINK_IP = (20, 900)
ERRO_ENTRAR = "E-mail ou senha incorretos. Se é seu primeiro acesso, crie sua senha pelo link do e-mail ou use “Esqueci minha senha”."

def agora(): return datetime.datetime.now().isoformat(timespec="seconds")
def _h(t): return hashlib.sha256(t.encode()).hexdigest()
def normalizar_email(e):
    e = (e or "").strip().lower() if isinstance(e, str) else ""
    return e if EMAIL_RE.fullmatch(e) else None

def hash_senha(senha, sal=None):
    sal = sal or secrets.token_bytes(16)
    d = hashlib.scrypt(senha.encode(), salt=sal, n=2 ** 14, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
    return "scrypt$14$8$1$" + base64.b64encode(sal).decode() + "$" + base64.b64encode(d).decode()
def confere_senha(senha, guardado):
    try:
        _, n, r, p, sal, d = guardado.split("$")
        obtido = hashlib.scrypt(senha.encode(), salt=base64.b64decode(sal), n=2 ** int(n), r=int(r), p=int(p), dklen=32, maxmem=64 * 1024 * 1024)
        return hmac.compare_digest(obtido, base64.b64decode(d))
    except (ValueError, AttributeError, TypeError): return False
_FALSO = None
def _gasta_tempo(senha):  # e-mail inexistente leva o mesmo tempo que senha errada
    global _FALSO
    _FALSO = _FALSO or hash_senha("x" * 12)
    confere_senha(senha, _FALSO)
def senha_problema(senha):
    if not isinstance(senha, str) or len(senha) < SENHA_MIN: return f"A senha precisa ter pelo menos {SENHA_MIN} caracteres."
    if len(senha) > SENHA_MAX: return "Senha longa demais."
    if not senha.strip(): return "A senha não pode ser só espaços."
    return None

class Limites:
    def __init__(self): self.t, self.lock = {}, threading.Lock()
    def cheio(self, chave, lim):
        with self.lock:
            agora_ = time.time(); v = [x for x in self.t.get(chave, []) if agora_ - x < lim[1]]; self.t[chave] = v
            return len(v) >= lim[0]
    def conta(self, chave):
        with self.lock: self.t.setdefault(chave, []).append(time.time())
    def limpa(self, chave):
        with self.lock: self.t.pop(chave, None)

class CorreioDev:
    """DEV e testes: nada sai do computador. Cada e-mail vai para emails.jsonl na pasta e para a lista em memória."""
    def __init__(self, pasta, log=print): self.arq, self.log, self.enviados = pathlib.Path(pasta) / "emails.jsonl", log, []
    def enviar(self, para, assunto, texto):
        m = {"quando": agora(), "para": para, "assunto": assunto, "texto": texto}; self.enviados.append(m)
        with open(self.arq, "a", encoding="utf-8") as f: f.write(json.dumps(m, ensure_ascii=False) + "\n")
        self.log(f"e-mail (DEV, não enviado) para {para}: {assunto}"); return True

class Contas:
    def __init__(self, pasta, base_url, correio=None, log=print, Banco=None):
        self.pasta = pathlib.Path(pasta); self.pasta.mkdir(parents=True, exist_ok=True); (self.pasta / "contas").mkdir(exist_ok=True)
        self.base_url, self.log, self.Banco = base_url.rstrip("/"), log, Banco
        self.correio = correio or CorreioDev(self.pasta, log)
        self.lock = threading.RLock(); self.lim = Limites(); self.bancos = {}
        self.c = sqlite3.connect(str(self.pasta / "contas.db"), check_same_thread=False, isolation_level=None, timeout=10)
        for pr in ("PRAGMA journal_mode=WAL", "PRAGMA synchronous=FULL", "PRAGMA busy_timeout=10000"): self.c.execute(pr)
        self.c.executescript("""
          CREATE TABLE IF NOT EXISTS contas(id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, nome TEXT, senha TEXT, status TEXT NOT NULL,
                                            origem TEXT, ref TEXT, criado TEXT NOT NULL, atualizado TEXT NOT NULL, ultimo_acesso TEXT);
          CREATE TABLE IF NOT EXISTS sessoes(hash TEXT PRIMARY KEY, conta TEXT NOT NULL, criado TEXT NOT NULL, expira REAL NOT NULL,
                                             tocado REAL NOT NULL, ip TEXT, ua TEXT);
          CREATE INDEX IF NOT EXISTS sessoes_conta ON sessoes(conta);
          CREATE TABLE IF NOT EXISTS links(hash TEXT PRIMARY KEY, conta TEXT NOT NULL, tipo TEXT NOT NULL, expira REAL NOT NULL, usado TEXT);
          CREATE TABLE IF NOT EXISTS historico(quando TEXT NOT NULL, conta TEXT, evento TEXT NOT NULL, detalhe TEXT);""")
        with self.lock: self.c.execute("DELETE FROM sessoes WHERE expira < ?", (time.time(),)); self.c.execute("DELETE FROM links WHERE expira < ?", (time.time() - 30 * 86400,))

    # ---------- registro ----------
    def _hist(self, conta, evento, detalhe=""):
        self.c.execute("INSERT INTO historico(quando,conta,evento,detalhe) VALUES(?,?,?,?)", (agora(), conta, evento, detalhe))
    def _linha(self, r):
        return None if not r else {"id": r[0], "email": r[1], "nome": r[2], "temSenha": bool(r[3]), "status": r[4], "origem": r[5], "ref": r[6], "criado": r[7], "ultimoAcesso": r[8]}
    _COLS = "id,email,nome,senha,status,origem,ref,criado,ultimo_acesso"
    def por_email(self, email):
        e = normalizar_email(email)
        if not e: return None
        with self.lock: return self._linha(self.c.execute(f"SELECT {self._COLS} FROM contas WHERE email=?", (e,)).fetchone())
    def por_id(self, cid):
        with self.lock: return self._linha(self.c.execute(f"SELECT {self._COLS} FROM contas WHERE id=?", (cid,)).fetchone())
    def listar(self):
        with self.lock: return [self._linha(r) for r in self.c.execute(f"SELECT {self._COLS} FROM contas ORDER BY criado")]

    def criar(self, email, nome=None, origem="manual", ref=None, enviar=True):
        """Cria a conta (ou devolve a existente com o mesmo e-mail) e, se ainda não tem senha, manda o link para criar.
        Devolve (conta, link ou None). Idempotente: o mesmo pedido repetido não cria duas contas."""
        e = normalizar_email(email)
        if not e: raise ValueError("e-mail inválido")
        with self.lock:
            c = self.por_email(e)
            if not c:
                cid = secrets.token_hex(8)
                self.c.execute("INSERT INTO contas(id,email,nome,senha,status,origem,ref,criado,atualizado) VALUES(?,?,?,NULL,'pendente',?,?,?,?)",
                               (cid, e, (nome or "").strip()[:80] or None, origem, ref, agora(), agora()))
                self._hist(cid, "criada", origem); c = self.por_id(cid)
            elif c["status"] in ("suspensa", "cancelada") and origem != "manual":
                self.status(c["id"], "ativa" if c["temSenha"] else "pendente", origem); c = self.por_id(c["id"])
        link = None
        if not c["temSenha"]:
            link = self.link(c["id"], "criar")
            if enviar: self._email_link(c, link, "criar")
        return c, link

    def status(self, cid, novo, motivo=""):
        if novo not in STATUS: raise ValueError("status inválido")
        with self.lock:
            n = self.c.execute("UPDATE contas SET status=?, atualizado=? WHERE id=?", (novo, agora(), cid)).rowcount
            if n:
                self._hist(cid, "status:" + novo, motivo)
                if novo in ("suspensa", "cancelada"): pass  # sessões continuam: a pessoa entra e vê o aviso (sem gravar)
        return bool(n)

    # ---------- links de senha ----------
    def link(self, cid, tipo):
        t = secrets.token_urlsafe(32); horas = LINK_CRIAR_H if tipo == "criar" else LINK_REDEFINIR_H
        with self.lock:
            self.c.execute("UPDATE links SET usado=? WHERE conta=? AND usado IS NULL", ("substituido", cid))  # só o link mais novo vale
            self.c.execute("INSERT INTO links(hash,conta,tipo,expira,usado) VALUES(?,?,?,?,NULL)", (_h(t), cid, tipo, time.time() + horas * 3600))
        return f"{self.base_url}/criar-senha#{t}"
    def _email_link(self, c, link, tipo):
        if tipo == "criar":
            assunto = "Seu acesso ao StokBriK: crie sua senha"
            texto = (f"Olá{(' ' + c['nome']) if c.get('nome') else ''}!\n\nSeu acesso ao StokBriK está pronto. Para entrar, crie sua senha neste link "
                     f"(vale por {LINK_CRIAR_H} horas e funciona uma vez):\n\n{link}\n\nDepois é só entrar com este e-mail ({c['email']}) e a senha que você criou.\n\n"
                     "Se você não esperava este convite, ignore esta mensagem.")
        else:
            assunto = "StokBriK: redefinir sua senha"
            texto = (f"Recebemos um pedido para redefinir a senha do StokBriK de {c['email']}.\n\nCrie uma senha nova neste link "
                     f"(vale por {LINK_REDEFINIR_H} horas e funciona uma vez):\n\n{link}\n\nSe não foi você, ignore: sua senha atual continua valendo.")
        try: return self.correio.enviar(c["email"], assunto, texto)
        except Exception as ex: self.log(f"falha ao enviar e-mail para conta {c['id']}: {ex}"); return False

    def ver_link(self, token, ip):
        """Para a tela de criar senha: diz se o link vale e para qual e-mail (só depois de conferir o código)."""
        if self.lim.cheio("link:" + ip, LIM_LINK_IP): return 429, {"erro": "Muitas tentativas. Aguarde alguns minutos."}
        r = self._link_valido(token)
        if not r: self.lim.conta("link:" + ip); return 410, {"erro": "Este link não vale mais. Peça um novo em “Esqueci minha senha”."}
        c = self.por_id(r[0]); return 200, {"email": c["email"], "tipo": r[1]}
    def _link_valido(self, token):
        if not isinstance(token, str) or not 20 <= len(token) <= 100: return None
        with self.lock:
            return self.c.execute("SELECT conta,tipo FROM links WHERE hash=? AND usado IS NULL AND expira>?", (_h(token), time.time())).fetchone()
    def definir_senha(self, token, senha, ip, ua=""):
        """Usa o link (uma vez), grava a senha, encerra as sessões antigas e já abre uma nova. Devolve (código, resposta, token de sessão)."""
        if self.lim.cheio("link:" + ip, LIM_LINK_IP): return 429, {"erro": "Muitas tentativas. Aguarde alguns minutos."}, None
        p = senha_problema(senha)
        if p: return 400, {"erro": p}, None
        if not self._link_valido(token): self.lim.conta("link:" + ip); return 410, {"erro": "Este link não vale mais. Peça um novo em “Esqueci minha senha”."}, None
        novo_hash = hash_senha(senha)  # demorado de propósito: fora da trava, para não segurar os outros pedidos
        with self.lock:
            r = self._link_valido(token)
            if not r: self.lim.conta("link:" + ip); return 410, {"erro": "Este link não vale mais. Peça um novo em “Esqueci minha senha”."}, None
            cid, tipo = r; c = self.por_id(cid)
            if c["status"] == "cancelada": return 403, {"erro": "Esta conta foi encerrada."}, None
            self.c.execute("BEGIN IMMEDIATE")
            try:
                self.c.execute("UPDATE links SET usado=? WHERE hash=?", (agora(), _h(token)))
                novo = "ativa" if c["status"] == "pendente" else c["status"]
                self.c.execute("UPDATE contas SET senha=?, status=?, atualizado=? WHERE id=?", (novo_hash, novo, agora(), cid))
                self.c.execute("DELETE FROM sessoes WHERE conta=?", (cid,))
                self._hist(cid, "senha:" + tipo, ip); self.c.execute("COMMIT")
            except Exception:
                self.c.execute("ROLLBACK"); raise
        self.lim.limpa("entrar:" + c["email"])
        tok = self._abrir_sessao(cid, ip, ua)
        return 200, {"ok": True, "email": c["email"]}, tok

    # ---------- entrar / sair / esqueci ----------
    def entrar(self, email, senha, ip, ua=""):
        e = normalizar_email(email) or ""
        if self.lim.cheio("entrar:" + e, LIM_ENTRAR_EMAIL) or self.lim.cheio("entrarip:" + ip, LIM_ENTRAR_IP):
            return 429, {"erro": "Muitas tentativas. Aguarde 15 minutos ou use “Esqueci minha senha”."}, None
        c = self.por_email(e) if e else None
        ok = False
        if c and c["temSenha"] and isinstance(senha, str) and len(senha) <= SENHA_MAX:
            with self.lock: guardado = self.c.execute("SELECT senha FROM contas WHERE id=?", (c["id"],)).fetchone()[0]
            ok = confere_senha(senha, guardado)
        elif isinstance(senha, str) and len(senha) <= SENHA_MAX: _gasta_tempo(senha)
        if not ok:
            self.lim.conta("entrar:" + e); self.lim.conta("entrarip:" + ip)
            return 401, {"erro": ERRO_ENTRAR}, None  # a mesma para e-mail inexistente, sem senha ou senha errada
        if c["status"] == "cancelada": return 403, {"erro": "Esta conta foi encerrada. Fale com o suporte."}, None
        self.lim.limpa("entrar:" + e)
        with self.lock: self._hist(c["id"], "entrou", ip)
        return 200, {"ok": True}, self._abrir_sessao(c["id"], ip, ua)
    def _abrir_sessao(self, cid, ip, ua):
        t = secrets.token_urlsafe(32)
        with self.lock:
            self.c.execute("INSERT INTO sessoes(hash,conta,criado,expira,tocado,ip,ua) VALUES(?,?,?,?,?,?,?)",
                           (_h(t), cid, agora(), time.time() + SESSAO_DIAS * 86400, time.time(), ip, (ua or "")[:200]))
            self.c.execute("UPDATE contas SET ultimo_acesso=? WHERE id=?", (agora(), cid))
        return t
    def sessao(self, token):
        """Conta dona do cookie, ou None. Renova o prazo (no máximo uma vez por hora)."""
        if not token or len(token) > 100: return None
        h = _h(token); t = time.time()
        with self.lock:
            r = self.c.execute("SELECT conta,tocado FROM sessoes WHERE hash=? AND expira>?", (h, t)).fetchone()
            if not r: return None
            if t - r[1] > 3600:
                self.c.execute("UPDATE sessoes SET tocado=?, expira=? WHERE hash=?", (t, t + SESSAO_DIAS * 86400, h))
                self.c.execute("UPDATE contas SET ultimo_acesso=? WHERE id=?", (agora(), r[0]))
            c = self.por_id(r[0])
        return c if c and c["status"] != "cancelada" else None
    def trocar_senha(self, cid, atual, nova, token_atual, ip):
        """Dentro do app: confere a senha atual, grava a nova e encerra as OUTRAS sessões (este aparelho continua)."""
        chave = "trocar:" + cid
        if self.lim.cheio(chave, LIM_ENTRAR_EMAIL): return 429, {"erro": "Muitas tentativas. Aguarde 15 minutos."}
        p = senha_problema(nova)
        if p: return 400, {"erro": p}
        with self.lock: guardado = (self.c.execute("SELECT senha FROM contas WHERE id=?", (cid,)).fetchone() or [None])[0]
        if not guardado or not isinstance(atual, str) or len(atual) > SENHA_MAX or not confere_senha(atual, guardado):
            self.lim.conta(chave); return 403, {"erro": "A senha atual não confere."}
        if atual == nova: return 400, {"erro": "A senha nova precisa ser diferente da atual."}
        novo_hash = hash_senha(nova)
        with self.lock:
            self.c.execute("UPDATE contas SET senha=?, atualizado=? WHERE id=?", (novo_hash, agora(), cid))
            n = self.c.execute("DELETE FROM sessoes WHERE conta=? AND hash<>?", (cid, _h(token_atual or ""))).rowcount
            self._hist(cid, "senha:trocada", ip)
        self.lim.limpa(chave); return 200, {"ok": True, "outrasEncerradas": n}
    def sair_outros(self, cid, token_atual):
        with self.lock:
            n = self.c.execute("DELETE FROM sessoes WHERE conta=? AND hash<>?", (cid, _h(token_atual or ""))).rowcount
            self._hist(cid, "sair:outros", str(n))
        return n
    def aparelhos(self, cid):
        with self.lock: return self.c.execute("SELECT count(*) FROM sessoes WHERE conta=? AND expira>?", (cid, time.time())).fetchone()[0]
    def sair(self, token):
        if token:
            with self.lock: self.c.execute("DELETE FROM sessoes WHERE hash=?", (_h(token),))
    def esqueci(self, email, ip):
        """Sempre a mesma resposta. Manda o link só se a conta existe e não está encerrada."""
        resp = {"ok": True, "msg": "Se este e-mail tiver acesso ao StokBriK, enviamos um link para criar uma senha nova. Confira também o spam."}
        e = normalizar_email(email)
        if not e: return 400, {"erro": "Digite um e-mail válido."}
        if self.lim.cheio("esqueci:" + e, LIM_ESQUECI_EMAIL) or self.lim.cheio("esqueciip:" + ip, LIM_ESQUECI_IP): return 200, resp
        self.lim.conta("esqueci:" + e); self.lim.conta("esqueciip:" + ip)
        c = self.por_email(e)
        if c and c["status"] != "cancelada":
            tipo = "redefinir" if c["temSenha"] else "criar"
            self._email_link(c, self.link(c["id"], tipo), tipo)
            with self.lock: self._hist(c["id"], "esqueci", ip)
        return 200, resp

    # ---------- dados de cada conta ----------
    def banco(self, cid):
        if not re.fullmatch(r"[0-9a-f]{16}", cid or ""): raise ValueError("conta inválida")
        with self.lock:
            b = self.bancos.get(cid)
            if not b: b = self.bancos[cid] = self.Banco(self.pasta / "contas" / cid)
            return b
    def bancos_abertos(self):
        with self.lock: return list(self.bancos.values())
    def ids_com_dados(self):
        return [p.name for p in (self.pasta / "contas").iterdir() if p.is_dir() and re.fullmatch(r"[0-9a-f]{16}", p.name) and (p / "stokbrik.db").exists()]
