"""Gerador mínimo de QR Code (modo byte, correção de erro M, versões 1 a 6) — só biblioteca padrão.
Segue a norma ISO/IEC 18004 (mesmo algoritmo de referência usado por geradores conhecidos): códigos Reed-Solomon,
intercalação de blocos, padrões de função, máscara escolhida pela menor penalidade e bits de formato BCH.
Uso: matriz = qr.gerar("http://192.168.0.14:5200/"); svg = qr.svg(matriz)"""

# versão: (total de codewords de correção por bloco, número de blocos) para o nível M; posições dos padrões de alinhamento
_ECC_M = {1: (10, 1), 2: (16, 1), 3: (26, 1), 4: (18, 2), 5: (24, 2), 6: (16, 4)}
_ALINH = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34]}
_FORMATO_M = 0  # bits do nível M no campo de formato

def _mul(x, y):
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z

def _divisor(grau):
    r = [0] * (grau - 1) + [1]; raiz = 1
    for _ in range(grau):
        for j in range(len(r)):
            r[j] = _mul(r[j], raiz)
            if j + 1 < len(r): r[j] ^= r[j + 1]
        raiz = _mul(raiz, 0x02)
    return r

def _resto(dados, div):
    r = [0] * len(div)
    for b in dados:
        f = b ^ r.pop(0); r.append(0)
        for i, c in enumerate(div): r[i] ^= _mul(c, f)
    return r

def _modulos_dados(v):
    r = (16 * v + 128) * v + 64
    if v >= 2:
        n = v // 7 + 2; r -= (25 * n - 10) * n - 55
    return r

def _capacidade(v):  # codewords de dados
    ecc, blocos = _ECC_M[v]
    return _modulos_dados(v) // 8 - ecc * blocos

def gerar(texto):
    dados = texto.encode("utf-8")
    for v in range(1, 7):
        if 4 + 8 + len(dados) * 8 <= _capacidade(v) * 8: break
    else:
        raise ValueError("texto longo demais para QR versão 6-M")
    cap = _capacidade(v); bits = []
    def poe(val, n): bits.extend((val >> i) & 1 for i in range(n - 1, -1, -1))
    poe(0b0100, 4); poe(len(dados), 8)
    for b in dados: poe(b, 8)
    poe(0, min(4, cap * 8 - len(bits)))
    poe(0, (-len(bits)) % 8)
    cw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(cw) < cap: cw.append(pad); pad ^= 0xEC ^ 0x11
    # correção de erro e intercalação
    ecc, nb = _ECC_M[v]; brutos = _modulos_dados(v) // 8; curtos = nb - brutos % nb; tam_curto = brutos // nb
    div = _divisor(ecc); blocos = []; k = 0
    for i in range(nb):
        n = tam_curto - ecc + (0 if i < curtos else 1); d = cw[k:k + n]; k += n
        e = _resto(d, div)
        if i < curtos: d = d + [0]
        blocos.append(d + e)
    final = []
    for i in range(len(blocos[0])):
        for j, bl in enumerate(blocos):
            if i != tam_curto - ecc or j >= curtos: final.append(bl[i])
    # matriz
    n = v * 4 + 17; m = [[False] * n for _ in range(n)]; f = [[False] * n for _ in range(n)]
    def fun(x, y, escuro): m[y][x] = escuro; f[y][x] = True
    for i in range(n): fun(6, i, i % 2 == 0); fun(i, 6, i % 2 == 0)
    for (cx, cy) in ((3, 3), (n - 4, 3), (3, n - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n: fun(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    al = _ALINH[v]
    for i, a in enumerate(al):
        for j, b in enumerate(al):
            if (i == 0 and j == 0) or (i == 0 and j == len(al) - 1) or (i == len(al) - 1 and j == 0): continue
            for dy in range(-2, 3):
                for dx in range(-2, 3): fun(a + dx, b + dy, max(abs(dx), abs(dy)) != 1)
    def formato(mascara):
        d = _FORMATO_M << 3 | mascara; r = d
        for _ in range(10): r = (r << 1) ^ ((r >> 9) * 0x537)
        b = (d << 10 | r) ^ 0x5412; bit = lambda i: (b >> i) & 1 == 1
        for i in range(6): fun(8, i, bit(i))
        fun(8, 7, bit(6)); fun(8, 8, bit(7)); fun(7, 8, bit(8))
        for i in range(9, 15): fun(14 - i, 8, bit(i))
        for i in range(8): fun(n - 1 - i, 8, bit(i))
        for i in range(8, 15): fun(8, n - 15 + i, bit(i))
        fun(8, n - 8, True)
    formato(0)
    i = 0; dir_ = n - 1
    while dir_ >= 1:
        if dir_ == 6: dir_ = 5
        for vert in range(n):
            for j in range(2):
                x = dir_ - j; sobe = ((dir_ + 1) & 2) == 0; y = n - 1 - vert if sobe else vert
                if not f[y][x] and i < len(final) * 8:
                    m[y][x] = (final[i >> 3] >> (7 - (i & 7))) & 1 == 1; i += 1
        dir_ -= 2
    MASC = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
            lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
            lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]
    def aplica(k):
        for y in range(n):
            for x in range(n):
                if not f[y][x] and MASC[k](x, y): m[y][x] = not m[y][x]
    def penal():
        p = 0
        for linhas in (m, [list(c) for c in zip(*m)]):
            for row in linhas:
                run = 1
                for x in range(1, n):
                    if row[x] == row[x - 1]:
                        run += 1
                    else:
                        if run >= 5: p += 3 + run - 5
                        run = 1
                if run >= 5: p += 3 + run - 5
                s = "".join("1" if c else "0" for c in row)
                p += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(n - 1):
            for x in range(n - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]: p += 3
        esc = sum(sum(r) for r in m); k = (abs(esc * 20 - n * n * 10) + n * n - 1) // (n * n) - 1
        return p + max(0, k) * 10
    melhor = None
    for k in range(8):
        aplica(k); formato(k); pk = penal()
        if melhor is None or pk < melhor[0]: melhor = (pk, k)
        aplica(k)  # desfaz (máscara é XOR)
    aplica(melhor[1]); formato(melhor[1])
    return m

def svg(m, modulo=6, borda=4, escuro="#20242B", claro="#FFFFFF"):
    n = len(m); t = (n + 2 * borda) * modulo
    rets = "".join(f'<rect x="{(x + borda) * modulo}" y="{(y + borda) * modulo}" width="{modulo}" height="{modulo}"/>' for y in range(n) for x in range(n) if m[y][x])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {t} {t}" width="{t}" height="{t}" shape-rendering="crispEdges" role="img" aria-label="QR Code"><rect width="{t}" height="{t}" fill="{claro}"/><g fill="{escuro}">{rets}</g></svg>'

def texto(m, borda=2):
    """Para o terminal: dois módulos por caractere (meio bloco), fundo claro."""
    n = len(m); g = lambda x, y: 0 <= x < n and 0 <= y < n and m[y][x]
    linhas = []
    for y in range(-borda, n + borda, 2):
        linhas.append("".join({(0, 0): "█", (1, 0): "▄", (0, 1): "▀", (1, 1): " "}[(int(g(x, y)), int(g(x, y + 1)))] for x in range(-borda, n + borda)))
    return "\n".join(linhas)


if __name__ == "__main__":  # python scripts/qr.py URL  -> QR no terminal
    import sys
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass
    print(texto(gerar(sys.argv[1])))
