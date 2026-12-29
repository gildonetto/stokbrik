<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/hero-pt-dark.svg">
  <img src="art/hero-pt-light.svg" width="100%" alt="Banner animado. No nome StokBriK, a letra B é uma etiqueta de preço. O barbante dela desce e vira uma linha que mostra o caixa de uma luminária: cai R$ 240 na compra e R$ 35 no frete, fica parada na venda em 3 vezes e sobe R$ 140 a cada parcela. Na segunda, ela se paga. Uma etiqueta ao lado mostra o lucro crescendo até R$ 145.">
</picture>
</p>

# StokBriK

Uma luminária custou R$&nbsp;240, mais R$&nbsp;35 de frete, e foi vendida por R$&nbsp;420 em três vezes. O lucro é de R$&nbsp;145, mas ele chega aos poucos, junto com as parcelas. O StokBriK faz essa conta para cada peça da loja.

É um sistema de estoque, vendas, clientes e caixa que roda no computador e no celular. Fizemos em dupla e sem framework: a tela inteira é um arquivo HTML, e o servidor usa só o que já vem com o Python.

[Read in English](README.md) | [Meu portfólio](https://gildo.duochunk.com.br/)

> [!NOTE]
> A loja das imagens é inventada, com nomes e valores de exemplo. Você pode [abrir a mesma loja](#rode-no-seu-computador) no seu navegador.

<table>
  <tr><td><b>Situação</b></td><td>Em uso, beta 2.50</td></tr>
  <tr><td><b>Minha parte</b></td><td>O visual no computador, a visão geral, o catálogo de produtos, as contas com login e a extensão</td></tr>
  <tr><td><b>Feito com</b></td><td>HTML, CSS e JavaScript puros, Python e SQLite</td></tr>
  <tr><td><b>Testado com</b></td><td>Playwright</td></tr>
</table>

## Uma venda em três vezes

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="art/synced-still.webp">
  <img src="art/synced.webp" width="100%" alt="Gravação da mesma loja no computador e no celular. No celular, a última parcela da luminária, de R$ 140, é marcada como recebida. No computador, sem ninguém tocar nele, o valor recebido no mês passa de R$ 1.123,00 para R$ 1.263,00 e o lucro, de R$ 476,00 para R$ 524,34.">
</picture>
</p>

Faltava só a última parcela da luminária. Quando ela é marcada como recebida no celular, o computador muda sozinho: entram R$&nbsp;140 no mês e o lucro sobe R$&nbsp;48,34.

No fiado, cada pagamento entra no caixa no dia em que a pessoa paga e traz a sua parte do lucro, na proporção do que entrou. O último fecha os centavos: 48,33 + 48,33 + 48,34 = 145,00.

```js
  const quit=v.parc.every(x=>x.pago);let acc=0;
  return ev.map((e,k)=>{let l=P?r2(r.lucro*e.receb/P):0;if(quit&&k===ev.length-1)l=r2(r.lucro-acc);acc=r2(acc+l);return{p,...e,lucro:l}})}
```

É o fim da função [`realiz`](index.html#L1249): `ev` são os pagamentos, `P` é o preço e `acc` é o lucro que já foi contado.

## Conteúdo

1. [Rode no seu computador](#rode-no-seu-computador)
2. [O que tem nele](#o-que-tem-nele)
3. [No celular](#no-celular)
4. [Regras de dinheiro](#regras-de-dinheiro)
5. [Como é feito](#como-é-feito)
6. [Quando dois aparelhos mudam a mesma coisa](#quando-dois-aparelhos-mudam-a-mesma-coisa)
7. [Uma conta para cada loja](#uma-conta-para-cada-loja)
8. [A extensão](#a-extensão)
9. [Como eu testo](#como-eu-testo)
10. [Quem fez o quê](#quem-fez-o-quê)
11. [Limites](#limites)
12. [Contato](#contato)

## Rode no seu computador

Para dar uma olhada, baixe o projeto e abra o `index.html` no navegador, sem instalar nada. A loja começa vazia. Para ver a das imagens, clique em "Restaurar backup", no menu da esquerda, e escolha [`exemplo/loja-modelo.json`](exemplo/loja-modelo.json). Os dados dela vão até 15 de dezembro de 2026, então escolha esse mês no alto da visão geral.

Para usar o computador e o celular juntos, você só precisa do [Python](https://www.python.org) 3:

```bash
git clone https://github.com/gildonetto/stokbrik.git
cd stokbrik
python scripts/servidor.py
```

O terminal não mostra nada enquanto o servidor roda. Abra <http://127.0.0.1:5200>, clique em "Conectar celular", aponte a câmera do celular para o QR Code e digite o PIN. Os dois precisam estar na mesma rede. O banco fica fora desta pasta, em `%LOCALAPPDATA%\StokBriK\servidor` no Windows e em `~/StokBriK/servidor` nos outros sistemas.

Se o celular não achar o computador, pode ser o firewall do Windows. O [`liberar-rede-local.ps1`](scripts/liberar-rede-local.ps1) marca a rede atual como privada e abre a porta 5200 só para os aparelhos dela. Rodar de novo com `-Remover` apaga a regra.

O Windows ainda tem dois atalhos. O `mobile.cmd` liga o servidor e abre o app numa janela própria. O `dev.cmd` abre o app separado dos seus dados e recarrega a tela sempre que o código muda.

## O que tem nele

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="screens/overview.webp" alt="Tela Visão geral no computador"><br>
      <b>Visão geral.</b> O lucro que já entrou no mês, onde está o dinheiro e o que precisa de atenção, como parcela vencendo ou item sem preço. <a href="index.html#L1589">V.geral</a>
    </td>
    <td width="50%" valign="top">
      <img src="screens/stock.webp" alt="Tela Estoque no computador"><br>
      <b>Estoque.</b> Quanto cada peça custou, com frete e outras despesas, e quanto ela pode render. Depois de 30 dias parada, ganha um aviso. <a href="index.html#L1671">V.estoque</a>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <img src="screens/sales.webp" alt="Tela Vendas no computador"><br>
      <b>Vendas.</b> O que entrou, o que custou e quanto sobrou. O ranking mostra os produtos que mais saem e em quantos dias, em média, cada um é vendido. <a href="index.html#L1738">V.vendas</a>
    </td>
    <td valign="top">
      <img src="screens/customers.webp" alt="Tela Clientes no computador"><br>
      <b>Clientes.</b> Quem ainda deve, quanto e até quando, com uma previsão do que entra em cada mês. <a href="index.html#L1762">V.clientes</a>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <img src="screens/cash.webp" alt="Tela Caixa no computador"><br>
      <b>Caixa.</b> Compras, despesas, vendas e parcelas entram sozinhas. À mão, só o que não é de nenhum produto, como as embalagens. <a href="index.html#L1939">V.caixa</a>
    </td>
    <td valign="top">
      <img src="screens/login.webp" alt="Tela de entrada, com e-mail e senha"><br>
      <b>Entrada.</b> Só existe no modo com contas, para <a href="#uma-conta-para-cada-loja">hospedar mais de uma loja</a>. <a href="index.html#L1411">telaConta</a>
    </td>
  </tr>
</table>

## No celular

<img src="art/phones.webp" width="100%" alt="Quatro telas de celular no tema escuro. O início, com o saldo em caixa e as pendências. O estoque, com o custo e o preço de cada peça. Uma venda no fiado, com entrada e três parcelas. E a tela de conflitos, com uma mudança que ainda não foi aplicada.">

É o mesmo arquivo, com outro menu e outra tela inicial. Dá para colocar o StokBriK na tela de início e registrar uma venda no fiado, com entrada e parcelas, em poucos toques. O [olho no alto](index.html#L1104) embaça os valores, para quando tem alguém do lado.

## Regras de dinheiro

| Caso                               | O que o app faz                                                         | Código                              |
| ---------------------------------- | ----------------------------------------------------------------------- | ----------------------------------- |
| Venda no fiado                     | Só entra no caixa o que foi pago, no dia em que foi pago                | [`movs`](index.html#L1211)          |
| Lucro do fiado                     | Vem junto com cada pagamento, e o último fecha os centavos              | [`realiz`](index.html#L1249)        |
| R$ 100,00 em 3 vezes               | 33,33 + 33,33 + 33,34                                                   | [`gerarParcelas`](index.html#L1232) |
| Parcelas no dia 31                 | 28 de fevereiro, e volta para o 31 em março                             | [`addMes`](index.html#L1231)        |
| Parcela paga fora do dia           | As que faltam passam a vencer 1, 2, 3 meses depois desse pagamento      | [`cron`](index.html#L1238)          |
| Peça vendida no fiado              | Sai do estoque no dia da venda, mesmo sem ter sido paga                 | [`estoqueAte`](index.html#L1190)    |
| Frete e outras despesas            | Somam no custo da peça e diminuem o lucro dela                          | [`custo`](index.html#L1162)         |
| "Todo o período"                   | O caixa é o saldo de hoje. Os saldos de cada mês não são somados        | [`painelTodo`](index.html#L1196)    |
| Comparar com um mês zerado         | Mostra a diferença em reais e nenhuma porcentagem                       | [`evol`](index.html#L1208)          |

Nenhum total fica guardado. O caixa, o lucro e o estoque de qualquer dia são calculados de novo a partir das compras, vendas e pagamentos. Por isso, desfazer um recebimento ou corrigir a data dele acerta tudo de uma vez.

## Como é feito

```mermaid
flowchart TB
    subgraph aparelhos["No computador e no celular"]
        direction LR
        app["index.html<br/>telas e regras de dinheiro"]
        fila["Fila de mudanças<br/>guardada no aparelho"]
        app --> fila
    end
    subgraph servidor["No computador da loja ou numa hospedagem"]
        direction TB
        api["servidor.py<br/>só a biblioteca padrão do Python"]
        db[("SQLite")]
        copias["Os 20 últimos backups"]
        api --> db
        api -.-> copias
    end
    aparelhos <-->|"uma mudança por vez<br/>e aviso quando algo mudou"| servidor
```

O app inteiro está no [`index.html`](index.html): o estilo, as telas, as regras e até a fonte, que é a [Barlow](https://github.com/jpt/barlow). Aberto sozinho, ele guarda os dados no navegador. Aberto pelo servidor, ele usa o banco do computador, que é o mesmo do celular.

| Pasta                | O que tem                                                                                  |
| -------------------- | ------------------------------------------------------------------------------------------ |
| [`scripts`](scripts) | O servidor, as contas, o [gerador de QR Code](scripts/qr.py) e os comandos do Windows      |
| [`tests`](tests)     | Os 23 scripts de teste                                                                     |
| [`deploy`](deploy)   | O Dockerfile, o script de backup e o que leva o banco para a hospedagem                    |
| [`windows`](windows) | O atalho e o ícone do pacote que o [script](scripts/empacotar-windows.ps1) monta em `.zip` |
| [`exemplo`](exemplo) | A loja inventada das imagens                                                               |

## Quando dois aparelhos mudam a mesma coisa

Toda mudança entra primeiro [numa fila](index.html#L1314) guardada no aparelho e só depois vai para o servidor. Se a conexão cair, a fila espera.

Junto com cada mudança vão um código único e a versão do registro que aquele aparelho conhecia. Se a resposta se perder no caminho, o aparelho manda de novo, e o servidor vê pelo código que já tinha gravado. Se outro aparelho tiver mexido no mesmo registro antes, a versão não bate e o servidor recusa:

```python
if vivo and base != rev_atual:
    res = {"ok": False, "conflito": True, "atual": {"id": id_, "k": cur[0], "v": json.loads(cur[1]), "rev": rev_atual}}
```

Isso fica em [`gravar`](scripts/servidor.py#L135), dentro de uma transação do SQLite. A mudança recusada não se perde: ela vai para a tela [Conflitos](index.html#L1490), de onde dá para aplicá-la por cima da outra.

## Uma conta para cada loja

O servidor também tem um modo para hospedar várias lojas. Cada conta ganha [o próprio arquivo de banco](scripts/contas.py#L266), então nenhuma consulta precisa filtrar por loja.

Não existe cadastro aberto. Quem cuida do servidor cria a conta, e a pessoa recebe um link que vale uma vez para escolher a própria senha. As senhas passam por [scrypt com sal aleatório](scripts/contas.py#L31). Dos links e das sessões, o servidor só guarda o hash. Trocar a senha desconecta os outros aparelhos. E quem tenta entrar com um e-mail que não existe recebe [a mesma resposta](scripts/contas.py#L189) de quem erra a senha, depois do mesmo tempo de espera.

No Windows, este comando liga o modo com contas em <http://127.0.0.1:5300> e abre a tela para criar a senha de uma conta de teste. Os e-mails vão para um arquivo em vez de serem enviados.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev-contas.ps1
```

## A extensão

O StokBriK conversa com uma extensão de navegador que eu também fiz. Ela envia informações direto para o sistema, e eu não preciso digitar tudo de novo.

O código dela é privado.

## Como eu testo

São 23 scripts em Python com mais de 2.500 conferências, sempre com dados inventados. Dezenove abrem o app num navegador com Playwright e fazem o que uma pessoa faria no computador e no celular: vendem no fiado, recebem uma parcela, desfazem. O celular é simulado pelo navegador. [Um dos scripts](tests/banco.py) corta a conexão dele, edita a mesma ficha nos dois aparelhos e confere que nada se perdeu nem foi gravado duas vezes. [Outro](tests/qr_leitura.py) lê o QR Code de volta, com um leitor escrito só para isso.

```bash
pip install playwright
python -m playwright install chromium
python tests/fluxo.py
```

Cada script roda sozinho. O `dev_ambiente.py` e uma parte do `tema.py` precisam do Windows.

Programo com ajuda de IA e confiro o resultado com testes automáticos.

## Quem fez o quê

A outra pessoa da dupla começou o projeto e fez a base: o estoque, as parcelas, o caixa, o servidor com SQLite, o tema escuro e a versão para celular.

Eu entrei depois e fiz o visual do computador, a visão geral, o catálogo de produtos com o ranking dos mais vendidos, as contas com login e a extensão.

## Limites

- Sem o servidor, os dados ficam num navegador só, e limpar os dados do navegador apaga tudo. O botão de backup está no menu.
- Uma parcela só pode ser recebida inteira.
- Fora da rede da loja, o celular precisa do [Tailscale](https://tailscale.com) ou de uma hospedagem.
- Ele não emite nota fiscal.
- Quase todo o app está num arquivo de 2.400 linhas. É fácil de abrir e de copiar, mas dá trabalho achar as coisas nele.

## Contato

Sou Gildo Neto, estudante de Ciência da Computação, e procuro estágio em desenvolvimento. Fale comigo pelo [LinkedIn](https://www.linkedin.com/in/gildo-neto-7b9674351).

Também fiz um sistema de estoque e vendas para uma loja de moda fitness: [blackcherry](https://github.com/gildonetto/blackcherry).
