#!/usr/bin/env python3
"""Leva o banco do servidor antigo para a produção preservando TUDO (registros, excluídos, revisões e histórico).
  python deploy/migrar.py --origem PASTA --destino /dados [--substituir]
PASTA tem uma CÓPIA de stokbrik.db, -wal e -shm, feita com o servidor antigo parado. A origem não é alterada.
Rode com o app de produção parado. Se o destino já tiver registros, só continua com --substituir (guarda antes)."""
import argparse, collections, datetime, pathlib, shutil, sqlite3, sys, tempfile

TABELAS = ("docs", "meta", "ops", "dispositivos")

def conteudo(arquivo):
    c = sqlite3.connect(str(arquivo))
    try:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", f"banco corrompido: {arquivo}"
        return {t: sorted(c.execute(f"SELECT * FROM {t}").fetchall(), key=repr) for t in TABELAS}
    finally: c.close()

def contar(dados):
    vivos = collections.Counter(d[1] for d in dados["docs"] if not d[5])
    return dict(sorted(vivos.items())), sum(1 for d in dados["docs"] if d[5])

def migrar(origem, destino, substituir=False):
    origem, destino = pathlib.Path(origem), pathlib.Path(destino); alvo = destino / "stokbrik.db"
    assert (origem / "stokbrik.db").is_file(), "origem sem stokbrik.db"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for n in ("stokbrik.db", "stokbrik.db-wal", "stokbrik.db-shm"):  # o WAL tem a maior parte dos dados
            if (origem / n).exists(): shutil.copyfile(origem / n, tmp / n)
        novo = tmp / "novo.db"
        a, b = sqlite3.connect(str(tmp / "stokbrik.db")), sqlite3.connect(str(novo))
        a.backup(b); a.close(); b.close()
        esperado = conteudo(novo)
        assert esperado["docs"], "origem sem registros: nada foi alterado"
        if alvo.exists():
            atual = conteudo(alvo)
            if atual["docs"]:
                if not substituir: sys.exit("destino já tem registros; use --substituir se tiver certeza")
                (destino / "backups").mkdir(exist_ok=True)
                x, y = sqlite3.connect(str(alvo)), sqlite3.connect(str(destino / "backups" / f"antes-da-migracao-{datetime.datetime.now():%Y%m%d-%H%M%S}.db"))
                x.backup(y); x.close(); y.close()
        for n in ("stokbrik.db", "stokbrik.db-wal", "stokbrik.db-shm"): (destino / n).unlink(missing_ok=True)
        shutil.copyfile(novo, alvo)
    obtido = conteudo(alvo)
    diferentes = [t for t in TABELAS if obtido[t] != esperado[t]]
    assert not diferentes, f"conferência falhou nas tabelas {diferentes}"
    return contar(obtido)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--origem", required=True); a.add_argument("--destino", default="/dados"); a.add_argument("--substituir", action="store_true")
    o = a.parse_args()
    vivos, apagados = migrar(o.origem, o.destino, o.substituir)
    print(f"migração OK (idêntica à origem): {vivos} · excluídos preservados: {apagados}")
