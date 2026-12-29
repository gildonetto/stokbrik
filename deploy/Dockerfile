# StokBriK num contêiner. Só biblioteca padrão do Python; imagem presa pelo digest (python:3.12-slim).
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY index.html manifest.webmanifest sw.js logo.png sbk.png logo-escuro.png sbk-escuro.png icon.png ./
COPY icons ./icons
COPY scripts/servidor.py scripts/qr.py scripts/contas.py scripts/contas-admin.py scripts/adotar-banco.py ./scripts/
COPY deploy/backup.py deploy/migrar.py ./deploy/
RUN mkdir /dados && chown 10001:10001 /dados
USER 10001:10001
CMD ["sh", "-c", "exec python scripts/servidor.py --host 0.0.0.0 --porta 5200 --dados /dados --publico \"$SBK_PUBLICO\" --aud \"$SBK_AUD\" --contas"]
