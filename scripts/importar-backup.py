#!/usr/bin/env python3
"""Importa um backup do StokBriK (arquivo .json exportado pelo app em "Backup dos dados") para o BANCO CENTRAL.
Seguro por padrão:
  * recusa se o banco já tiver dados, a menos que se passe --substituir;
  * faz backup do .db antes (pasta backups\\), importa tudo numa única transação e troca a 'instancia' do banco;
  * confere, relendo o banco, a contagem por coleção e o hash do conteúdo contra o arquivo — código de saída 1 se diferir.
Se o servidor estiver rodando, usa a rota /api/restaurar dele (mesma operação atômica, e avisa os aparelhos abertos);
senão abre o banco diretamente. O arquivo de origem nunca é alterado.
Uso: python scripts/importar-backup.py BACKUP.json [--substituir] [--dados PASTA] [--porta 5200]"""
import argparse, json, os, pathlib, sys, urllib.error, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from servidor import Banco  # noqa: E402

def api(porta, rota, corpo=None):
    h = {"X-StokBriK": "1", "Host": f"127.0.0.1:{porta}"}
    dados = None
    if corpo is not None: dados = json.dumps(corpo).encode(); h["Content-Type"] = "application/json"
    r = urllib.request.Request(f"http://127.0.0.1:{porta}{rota}", data=dados, headers=h, method="POST" if dados else "GET")
    try:
        with urllib.request.urlopen(r, timeout=120) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

def main():
    a = argparse.ArgumentParser(); a.add_argument("arquivo"); a.add_argument("--substituir", action="store_true")
    a.add_argument("--dados", default=os.path.join(os.environ.get("LOCALAPPDATA", str(pathlib.Path.home())), "StokBriK", "servidor"))
    a.add_argument("--porta", type=int, default=5200); o = a.parse_args()
    j = json.loads(pathlib.Path(o.arquivo).read_text(encoding="utf-8"))
    docs = Banco.docs_do_backup(j); cont, h = Banco.resumo(docs)
    print(f"Arquivo: {o.arquivo}\n  registros: {len(docs)}  por coleção: {cont}\n  hash: {h}")
    try: st, ping = api(o.porta, "/api/ping")
    except (urllib.error.URLError, OSError): st, ping = 0, {}
    if st == 200 and ping.get("app") == "StokBriK-Servidor":
        _, info = api(o.porta, "/api/info")
        if info.get("contagem") and not o.substituir: print(f"RECUSADO: o banco já tem dados {info['contagem']}. Use --substituir (um backup do banco é feito antes)."); sys.exit(2)
        st, r = api(o.porta, "/api/restaurar", j); via = "servidor em execução"
    else:
        b = Banco(o.dados)
        if b.contagem() and not o.substituir: print(f"RECUSADO: o banco já tem dados {b.contagem()}. Use --substituir (um backup do banco é feito antes)."); sys.exit(2)
        r = b.restaurar(docs, "importar-backup.py", "importar"); st = 200; via = f"banco {b.arquivo}"
    ok = st == 200 and r.get("ok") and r.get("contagem") == cont and r.get("hash") == h
    print(f"Importado via {via}\n  conferência relendo o banco: {r.get('contagem')}  hash {r.get('hash')}\n  backup anterior do banco: {r.get('backup')}")
    print("RESULTADO: OK — todos os registros conferem." if ok else "RESULTADO: DIFERENÇA — confira o arquivo e o backup acima."); sys.exit(0 if ok else 1)

if __name__ == "__main__": main()
