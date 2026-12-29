"""Leitor de verificação para scripts/qr.py (ida e volta): lê o formato (BCH) nas duas cópias, desfaz a máscara, percorre o
zigue-zague, desfaz a intercalação, confere a síndrome Reed-Solomon (= 0) e decodifica o modo byte. Novo por tests/banco.py."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import qr

def _bch(d):
    r = d
    for _ in range(10): r = (r << 1) ^ ((r >> 9) * 0x537)
    return (d << 10 | r) ^ 0x5412

def ler(m):
    n = len(m); v = (n - 17) // 4; assert n == v * 4 + 17 and 1 <= v <= 6, "tamanho inválido"
    # padrões de localização nos três cantos
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
        for dy in range(-3, 4):
            for dx in range(-3, 4): assert m[cy + dy][cx + dx] == (max(abs(dx), abs(dy)) != 2), "padrão de localização"
    for i in range(8, n - 8): assert m[6][i] == (i % 2 == 0) and m[i][6] == (i % 2 == 0), "padrão de sincronismo"
    b1 = 0
    for i in range(6): b1 |= m[i][8] << i
    b1 |= m[7][8] << 6 | m[8][8] << 7 | m[8][7] << 8
    for i in range(9, 15): b1 |= m[8][14 - i] << i
    b2 = 0
    for i in range(8): b2 |= m[8][n - 1 - i] << i
    for i in range(8, 15): b2 |= m[n - 15 + i][8] << i
    assert b1 == b2, "as duas cópias do formato diferem"
    fmt = next(d for d in range(32) if _bch(d) == b1); nivel, masc = fmt >> 3, fmt & 7
    assert nivel == 0, "nível de correção não é M"
    assert m[n - 8][8], "módulo escuro"
    # quais módulos são de função (mesma regra do gerador)
    f = [[False] * n for _ in range(n)]
    for i in range(n): f[6][i] = f[i][6] = True
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < n and 0 <= y < n: f[y][x] = True
    al = qr._ALINH[v]
    for i, a in enumerate(al):
        for j, b in enumerate(al):
            if (i == 0 and j == 0) or (i == 0 and j == len(al) - 1) or (i == len(al) - 1 and j == 0): continue
            for dy in range(-2, 3):
                for dx in range(-2, 3): f[b + dy][a + dx] = True
    for i in range(9): f[8][i] = f[i][8] = True
    for i in range(8): f[8][n - 1 - i] = f[n - 1 - i][8] = True
    MASC = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
            lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
            lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0]
    bits = []; d = n - 1
    while d >= 1:
        if d == 6: d = 5
        for vert in range(n):
            for j in range(2):
                x = d - j; y = n - 1 - vert if ((d + 1) & 2) == 0 else vert
                if not f[y][x]: bits.append(int(m[y][x] ^ MASC[masc](x, y)))
        d -= 2
    total = qr._modulos_dados(v) // 8
    cw = [int("".join(map(str, bits[i * 8:i * 8 + 8])), 2) for i in range(total)]
    ecc, nb = qr._ECC_M[v]; curtos = nb - total % nb; tam = total // nb
    blocos = [[] for _ in range(nb)]; k = 0
    for i in range(tam + 1):
        for j in range(nb):
            if i == tam - ecc and j < curtos: continue  # posição vazia dos blocos curtos
            if k < len(cw): blocos[j].append(cw[k]); k += 1
    dados = []
    for bl in blocos:
        # síndrome: avaliar o polinômio recebido nas raízes alfa^0..alfa^(ecc-1) deve dar zero
        a = 1
        for _ in range(ecc):
            s = 0
            for c in bl: s = qr._mul(s, a) ^ c
            assert s == 0, "síndrome Reed-Solomon diferente de zero"
            a = qr._mul(a, 2)
        dados += bl[:len(bl) - ecc]
    bs = "".join(f"{c:08b}" for c in dados)
    assert bs[:4] == "0100", "modo não é byte"
    ln = int(bs[4:12], 2)
    return bytes(int(bs[12 + 8 * i:20 + 8 * i], 2) for i in range(ln)).decode("utf-8"), v, masc

if __name__ == "__main__":
    for t in ["http://192.168.0.14:5200/", "http://127.0.0.1:5200/#parear", "A", "x" * 80, "http://100.101.102.103:5200/?a=1&b=2"]:
        txt, v, mk = ler(qr.gerar(t)); print("OK" if txt == t else "FAIL", v, mk, t[:40])
