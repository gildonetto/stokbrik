"""v2.29 — navegação por nome nos testes. No computador usa o menu lateral (#nav); no celular usa a barra de 5 abas
e o menu Mais, como a pessoa faz."""
ABA = {"Início": "inicio", "Estoque": "estoque", "Anúncios": "anuncios", "Produtos": "precos"}
MAIS = {"Visão geral": "Visão geral", "Vendas": "Vendas", "Clientes": "Clientes e fiado", "Caixa": "Caixa", "Pessoal": "Pessoal"}

def ir(pg, mobile, name):
    if not mobile:
        return pg.click("#nav >> text=" + name)
    if name in ABA:
        return pg.click(f"#tabbar button:has-text('{name}')")
    pg.click("#tabbar button:has-text('Mais')")
    pg.click(f".mais button:has-text('{MAIS[name]}')")

def filtro_plat(pg, mobile, valor):
    """Canal de compra do Estoque: no celular o filtro fica no Bottom Sheet 'Filtros'."""
    if not mobile:
        return pg.select_option("[data-c=plat]", valor)
    pg.click("[data-a=filtros]"); pg.select_option("#mo [data-c=plat]", valor); pg.click("#mo [data-a=fechar]")

def an_del(pg, mobile, aid):
    """Excluir anúncio: no celular a ação fica no menu '⋯' do anúncio."""
    if mobile:
        pg.click(f"#anuncios [data-a=anMenu][data-id='{aid}']"); return pg.click(f"#mo [data-a=anDel][data-id='{aid}']")
    return pg.click(f"#anuncios [data-a=anDel][data-id='{aid}']")

def clicar_compra(pg, texto_main=None):
    """Registrar compra: no Estoque do celular é o botão flutuante (#fab); nas outras telas, o do cabeçalho."""
    if pg.is_visible("#fab") and pg.get_attribute("#fab", "data-a") == "compra":
        return pg.click("#fab")
    # Desde a 2.35 o celular não tem botão flutuante: "Nova compra" fica no cabeçalho do Estoque.
    return pg.locator("main button[data-a=compra]:visible").first.click()

def sit(pg, k):
    """Situação do Estoque: tabs 'Em estoque/Indisponíveis/Vendidos' no celular; 'Todos' só existe no Bottom Sheet de filtros (v2.35)."""
    t = pg.locator(f"[data-a=sit][data-k={k}]:visible")
    if t.count():
        return t.first.click()
    pg.click("[data-a=filtros]"); pg.click(f"#mo [data-a=fSit][data-k={k}]"); pg.click("#mo [data-a=fechar]")
