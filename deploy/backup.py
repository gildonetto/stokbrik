#!/usr/bin/env python3
"""Cópia consistente do banco para fora do volume (roda dentro do contêiner, todo dia). Mantém 30.
  python deploy/backup.py                    cria /saida/stokbrik-AAAAMMDD-HHMMSS.db e confere
                                             (v2.50.4, modo contas: uma cópia por conta em /saida/contas/<id>/ e a de contas.db)
  python deploy/backup.py --conferir ARQ     testa a restauração: o app abre a cópia numa pasta temporária"""
import argparse, datetime, pathlib, shutil, sqlite3, sys, tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

def conferir(arquivo):
    import servidor
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copyfile(arquivo, pathlib.Path(tmp) / "stokbrik.db")
        banco = servidor.Banco(tmp)
        assert banco.c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "cópia corrompida"
        cont, n = banco.contagem(), len(banco.estado()["docs"])
        banco.c.close()
    return cont, n

def copiar(origem, saida, manter=30, prefixo="stokbrik", checar=conferir):
    saida = pathlib.Path(saida); saida.mkdir(parents=True, exist_ok=True)
    nome = saida / f"{prefixo}-{datetime.datetime.now():%Y%m%d-%H%M%S}.db"
    with tempfile.TemporaryDirectory() as tmp:
        pronto = pathlib.Path(tmp) / "copia.db"
        a, b = sqlite3.connect(str(origem), timeout=30), sqlite3.connect(str(pronto))
        a.backup(b); b.execute("PRAGMA journal_mode=DELETE"); a.close(); b.close()
        shutil.copyfile(pronto, nome.with_suffix(".tmp"))
    nome.with_suffix(".tmp").replace(nome)
    cont, n = checar(nome)
    for velho in sorted(saida.glob(f"{prefixo}-*.db"))[:-manter]: velho.unlink()
    return nome, cont, n

def conferir_registro(arquivo):  # contas.db: integridade e número de contas
    c = sqlite3.connect(str(arquivo))
    try:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "cópia corrompida"
        return {"contas": c.execute("SELECT count(*) FROM contas").fetchone()[0]}, 0
    finally: c.close()

def copiar_contas(dados, saida, manter=30):
    """Modo contas: cada conta tem o próprio banco em DADOS/contas/<id>/ — todos entram na cópia diária, mais o registro de contas."""
    dados, saida = pathlib.Path(dados), pathlib.Path(saida); feitos = []
    feitos.append(copiar(dados / "contas.db", saida / "contas", manter, "contas", conferir_registro))
    for pasta in sorted((dados / "contas").iterdir()) if (dados / "contas").is_dir() else []:
        if (pasta / "stokbrik.db").is_file(): feitos.append(copiar(pasta / "stokbrik.db", saida / "contas" / pasta.name, manter))
    return feitos

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--origem", default="/dados/stokbrik.db"); a.add_argument("--saida", default="/saida"); a.add_argument("--conferir")
    o = a.parse_args(); dados = pathlib.Path(o.origem).parent
    if not o.conferir and (dados / "contas.db").is_file():
        for nome, cont, n in copiar_contas(dados, o.saida): print(f"backup OK: {nome.parent.name}/{nome.name} · {n} registros {cont}")
    elif o.conferir: cont, n = conferir(o.conferir); print(f"restauração OK: {n} registros {cont}")
    else: nome, cont, n = copiar(o.origem, o.saida); print(f"backup OK: {nome.name} · {n} registros {cont}")
