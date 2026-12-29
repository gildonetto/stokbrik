#!/usr/bin/env python3
"""StokBriK — administrar contas (v2.49). Uso do DONO; não há tela pública de cadastro.

  python scripts/contas-admin.py --dados PASTA listar
  python scripts/contas-admin.py --dados PASTA criar pessoa@exemplo.com [--nome "Fulano"] [--sem-email]
  python scripts/contas-admin.py --dados PASTA link pessoa@exemplo.com        (novo link para criar/redefinir a senha)
  python scripts/contas-admin.py --dados PASTA suspender|reativar|cancelar pessoa@exemplo.com

--base: endereço do app usado nos links (padrão: $SBK_PUBLICO ou http://127.0.0.1:5300).
No contêiner: docker exec -it CONTEINER python scripts/contas-admin.py --dados /dados ...
O link aparece aqui também, para o dono mandar por outro meio se o e-mail não chegar."""
import argparse, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from contas import Contas, normalizar_email  # noqa: E402
from servidor import Banco  # noqa: E402

def main():
    a = argparse.ArgumentParser(description="Contas do StokBriK")
    a.add_argument("--dados", required=True); a.add_argument("--base", default=os.environ.get("SBK_PUBLICO") or "http://127.0.0.1:5300")
    a.add_argument("acao", choices=["listar", "criar", "link", "suspender", "reativar", "cancelar"])
    a.add_argument("email", nargs="?"); a.add_argument("--nome"); a.add_argument("--sem-email", action="store_true")
    o = a.parse_args()
    ct = Contas(o.dados, o.base, log=lambda t: print("  ·", t), Banco=Banco)
    if o.acao == "listar":
        cs = ct.listar()
        if not cs: print("Nenhuma conta."); return
        for c in cs: print(f"{c['email']:<40} {c['status']:<10} senha:{'sim' if c['temSenha'] else 'não'}  criada {c['criado'][:10]}  último acesso {(c['ultimoAcesso'] or '—')[:16]}")
        return
    if not normalizar_email(o.email): sys.exit("Informe um e-mail válido.")
    if o.acao == "criar":
        c, link = ct.criar(o.email, o.nome, "manual", enviar=not o.sem_email)
        print(f"Conta {c['email']} ({c['status']}).")
        print(f"Link para criar a senha: {link}" if link else "Ela já tem senha: use 'link' para mandar um link de redefinição.")
        return
    c = ct.por_email(o.email)
    if not c: sys.exit("Conta não encontrada.")
    if o.acao == "link":
        tipo = "redefinir" if c["temSenha"] else "criar"; link = ct.link(c["id"], tipo)
        if not o.sem_email: ct._email_link(c, link, tipo)
        print(f"Link ({tipo}): {link}"); return
    novo = {"suspender": "suspensa", "reativar": "ativa" if c["temSenha"] else "pendente", "cancelar": "cancelada"}[o.acao]
    ct.status(c["id"], novo, "manual"); print(f"{c['email']}: {c['status']} → {novo}")

if __name__ == "__main__": main()
