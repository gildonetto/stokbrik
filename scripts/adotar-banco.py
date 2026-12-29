#!/usr/bin/env python3
"""StokBriK — adotar o banco único atual como a conta do DONO (v2.50.4). Uso do dono, uma vez, ao ligar o modo --contas.

  python scripts/adotar-banco.py --dados PASTA --email dono@exemplo.com [--nome "Nome"] [--simular]

Antes: PASTA/stokbrik.db é o banco único (modo antigo). Depois: PASTA/contas/<id>/stokbrik.db é uma CÓPIA conferida dele, ligada à
conta do e-mail informado (sem senha: o dono cria a senha pelo link). O banco original NÃO é alterado nem apagado: fica onde
está como a cópia de segurança da migração. Rode com o app parado (a cópia usa a API de backup do SQLite e é consistente mesmo assim).
Se a conta já tiver registros, não faz nada (use outro e-mail ou apague a pasta da conta conscientemente)."""
import argparse, pathlib, shutil, sqlite3, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "deploy"))
from contas import Contas, normalizar_email  # noqa: E402
from servidor import Banco  # noqa: E402
from migrar import conteudo, contar  # noqa: E402

def adotar(pasta, email, nome=None, simular=False, log=print):
    pasta = pathlib.Path(pasta); orig = pasta / "stokbrik.db"
    assert normalizar_email(email), "e-mail inválido"
    assert orig.is_file(), f"não há banco único em {orig}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for n in ("stokbrik.db", "stokbrik.db-wal", "stokbrik.db-shm"):  # o WAL tem parte dos dados: copia junto
            if (pasta / n).exists(): shutil.copyfile(pasta / n, tmp / n)
        novo = tmp / "novo.db"
        a, b = sqlite3.connect(str(tmp / "stokbrik.db")), sqlite3.connect(str(novo))
        a.backup(b); a.close(); b.close()
        esperado = conteudo(novo); vivos, apagados = contar(esperado)
        assert esperado["docs"], "o banco original não tem registros: nada a adotar"
        log(f"original: {vivos} · excluídos preservados: {apagados}")
        if simular: log("simulação: nada foi criado."); return None, vivos, apagados
        ct = Contas(pasta, "https://app.invalido", log=lambda t: None, Banco=Banco)
        ja = ct.por_email(email)
        if ja:
            alvo_existente = pasta / "contas" / ja["id"] / "stokbrik.db"
            if alvo_existente.exists() and conteudo(alvo_existente)["docs"]:
                sys.exit(f"a conta {ja['email']} já tem dados próprios; nada foi alterado")
        conta, link = ct.criar(email, nome, "adocao", enviar=False)
        destino = pasta / "contas" / conta["id"]; destino.mkdir(parents=True, exist_ok=True); alvo = destino / "stokbrik.db"
        for n in ("stokbrik.db", "stokbrik.db-wal", "stokbrik.db-shm"): (destino / n).unlink(missing_ok=True)
        shutil.copyfile(novo, alvo)
    obtido = conteudo(alvo)
    diferentes = [t for t in obtido if obtido[t] != esperado[t]]
    assert not diferentes, f"conferência falhou nas tabelas {diferentes}"
    ct._hist(conta["id"], "banco_adotado", f"{vivos} / excluidos {apagados}")
    return (conta, link), vivos, apagados

def main():
    a = argparse.ArgumentParser(description="Adota o banco único como a conta do dono")
    a.add_argument("--dados", required=True); a.add_argument("--email", required=True); a.add_argument("--nome"); a.add_argument("--simular", action="store_true")
    o = a.parse_args()
    r, vivos, apagados = adotar(o.dados, o.email, o.nome, o.simular)
    if r:
        conta, link = r
        print(f"Adoção OK (cópia idêntica, conferida tabela a tabela): conta {conta['email']} · {vivos} · excluídos preservados: {apagados}")
        print(f"Banco original mantido em {o.dados}/stokbrik.db (não foi alterado).")
        print(f"Link para criar a senha: {link}" if link else "A conta já tem senha: use contas-admin.py link para redefinir.")

if __name__ == "__main__": main()
