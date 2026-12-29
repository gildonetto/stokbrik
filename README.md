<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="art/hero-en-dark.svg">
  <img src="art/hero-en-light.svg" width="100%" alt="Animated banner. In the name StokBriK, the letter B is a price tag. Its string drops and becomes a line that follows the cash of one lamp: down R$ 240 when bought and R$ 35 for shipping, flat when sold in 3 installments, and up R$ 140 with each payment. On the second one, the lamp has paid for itself. A tag beside it shows the profit growing to R$ 145.">
</picture>
</p>

# StokBriK

A lamp cost R$&nbsp;240 plus R$&nbsp;35 in shipping and sold for R$&nbsp;420 in three installments. That's R$&nbsp;145 of profit, but it arrives a bit at a time, with the payments. StokBriK does that math for every item in a shop.

It handles stock, sales, customers and cash, on a computer and on a phone. Two of us built it without a framework: the whole interface is one HTML file, and the server uses only what ships with Python.

[Leia em português](README.pt-BR.md) | [My portfolio](https://gildo.duochunk.com.br/en/)

> [!NOTE]
> The shop in the images is invented, names and amounts included. You can [open the same shop](#run-it-on-your-computer) in your browser. The app and the comments in the code are in Portuguese.

<table>
  <tr><td><b>Status</b></td><td>In use, beta 2.50</td></tr>
  <tr><td><b>My part</b></td><td>The look on the computer, the overview, the product catalog, the accounts with login and the extension</td></tr>
  <tr><td><b>Built with</b></td><td>Plain HTML, CSS and JavaScript, Python and SQLite</td></tr>
  <tr><td><b>Tested with</b></td><td>Playwright</td></tr>
</table>

## One sale, three payments

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="art/synced-still.webp">
  <img src="art/synced.webp" width="100%" alt="Recording of the same shop on a computer and on a phone. On the phone, the last payment for the lamp, R$ 140, is marked as received. On the computer, with nobody touching it, the amount received this month goes from R$ 1,123.00 to R$ 1,263.00 and the profit from R$ 476.00 to R$ 524.34.">
</picture>
</p>

Only the last payment for the lamp was missing. When it's marked as received on the phone, the computer updates by itself: R$&nbsp;140 comes in for the month and the profit goes up by R$&nbsp;48.34.

Many small shops in Brazil sell *fiado*, which is store credit: the customer takes the item home and pays over the next months. Each payment goes into the cash balance on the day it's made and brings its share of the profit, in proportion to the amount. The last one settles the cents: 48.33 + 48.33 + 48.34 = 145.00.

```js
  const quit=v.parc.every(x=>x.pago);let acc=0;
  return ev.map((e,k)=>{let l=P?r2(r.lucro*e.receb/P):0;if(quit&&k===ev.length-1)l=r2(r.lucro-acc);acc=r2(acc+l);return{p,...e,lucro:l}})}
```

That's the end of the [`realiz`](index.html#L1249) function: `ev` holds the payments, `P` is the price and `acc` is the profit already counted.

## Contents

1. [Run it on your computer](#run-it-on-your-computer)
2. [What's in it](#whats-in-it)
3. [On the phone](#on-the-phone)
4. [Money rules](#money-rules)
5. [How it's built](#how-its-built)
6. [When two devices change the same thing](#when-two-devices-change-the-same-thing)
7. [One account per shop](#one-account-per-shop)
8. [The extension](#the-extension)
9. [How I test it](#how-i-test-it)
10. [Who did what](#who-did-what)
11. [Limits](#limits)
12. [Contact](#contact)

## Run it on your computer

To take a look, download the project and open `index.html` in your browser, with nothing to install. The shop starts empty. To see the one in the images, click "Restaurar backup" (restore a backup) in the left menu and pick [`exemplo/loja-modelo.json`](exemplo/loja-modelo.json). Its data ends on December 15, 2026, so choose "Dezembro de 2026" at the top of the overview.

To use a computer and a phone together, all you need is [Python](https://www.python.org) 3:

```bash
git clone https://github.com/gildonetto/stokbrik.git
cd stokbrik
python scripts/servidor.py
```

The terminal stays silent while the server runs. Open <http://127.0.0.1:5200>, click "Conectar celular" (connect a phone), point the phone's camera at the QR code and type the PIN. Both have to be on the same network. The database lives outside this folder, in `%LOCALAPPDATA%\StokBriK\servidor` on Windows and in `~/StokBriK/servidor` elsewhere.

If the phone can't find the computer, it may be the Windows firewall. [`liberar-rede-local.ps1`](scripts/liberar-rede-local.ps1) marks the current network as private and opens port 5200 only to the devices on it. Running it again with `-Remover` deletes the rule.

Windows also gets two shortcuts. `mobile.cmd` starts the server and opens the app in its own window. `dev.cmd` opens the app apart from your data and reloads it whenever the code changes.

## What's in it

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="screens/overview.webp" alt="Overview screen on a computer"><br>
      <b>Overview.</b> The profit that already came in this month, where the money is and what needs attention, like a payment coming due or an item with no price. <a href="index.html#L1589">V.geral</a>
    </td>
    <td width="50%" valign="top">
      <img src="screens/stock.webp" alt="Stock screen on a computer"><br>
      <b>Stock.</b> What each item cost, with shipping and other expenses, and what it could bring in. After 30 days without selling, it gets a warning. <a href="index.html#L1671">V.estoque</a>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <img src="screens/sales.webp" alt="Sales screen on a computer"><br>
      <b>Sales.</b> What came in, what it cost and what was left. The ranking shows the best sellers and how many days, on average, each one takes to sell. <a href="index.html#L1738">V.vendas</a>
    </td>
    <td valign="top">
      <img src="screens/customers.webp" alt="Customers screen on a computer"><br>
      <b>Customers.</b> Who still owes, how much and until when, with a forecast of what comes in each month. <a href="index.html#L1762">V.clientes</a>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <img src="screens/cash.webp" alt="Cash screen on a computer"><br>
      <b>Cash.</b> Purchases, expenses, sales and installments are entered automatically. The only things typed in by hand are the ones that belong to no product, like packaging. <a href="index.html#L1939">V.caixa</a>
    </td>
    <td valign="top">
      <img src="screens/login.webp" alt="Sign-in screen, with e-mail and password"><br>
      <b>Sign-in.</b> Only in the mode with accounts, for <a href="#one-account-per-shop">hosting more than one shop</a>. <a href="index.html#L1411">telaConta</a>
    </td>
  </tr>
</table>

## On the phone

<img src="art/phones.webp" width="100%" alt="Four phone screens in the dark theme. The home screen, with the cash balance and what is pending. The stock, with the cost and the price of each item. A sale on store credit, with a down payment and three installments. And the conflicts screen, with a change that hasn't been applied yet.">

It's the same file, with a different menu and home screen. You can add StokBriK to the phone's home screen and record a sale on store credit, down payment and installments included, in a few taps. The [eye at the top](index.html#L1104) blurs the amounts, for when someone is standing next to you.

## Money rules

| Case                                 | What the app does                                                      | Code                                |
| ------------------------------------ | ---------------------------------------------------------------------- | ----------------------------------- |
| Sale on store credit                 | Only what was paid goes into the cash balance, on the day it was paid  | [`movs`](index.html#L1211)          |
| Profit from store credit             | Comes in with each payment, and the last one settles the cents         | [`realiz`](index.html#L1249)        |
| R$ 100.00 in 3 installments          | 33.33 + 33.33 + 33.34                                                  | [`gerarParcelas`](index.html#L1232) |
| Installments due on the 31st         | February 28, then back to the 31st in March                            | [`addMes`](index.html#L1231)        |
| Installment paid off schedule        | The remaining ones become due 1, 2, 3 months after that payment        | [`cron`](index.html#L1238)          |
| Item sold on store credit            | Leaves the stock on the day of the sale, even if it isn't paid yet     | [`estoqueAte`](index.html#L1190)    |
| Shipping and other expenses          | Add to the item's cost and lower its profit                            | [`custo`](index.html#L1162)         |
| "Todo o período" (all time)          | Cash is today's balance. The balances of each month aren't added up    | [`painelTodo`](index.html#L1196)    |
| Comparing with a month at zero       | Shows the difference in reais and no percentage                        | [`evol`](index.html#L1208)          |

No total is ever stored. Cash, profit and stock on any day are worked out again from the purchases, sales and payments. That's why undoing a payment, or correcting its date, fixes everything at once.

## How it's built

```mermaid
flowchart TB
    subgraph devices["On the computer and on the phone"]
        direction LR
        app["index.html<br/>screens and money rules"]
        queue["Queue of changes<br/>kept on the device"]
        app --> queue
    end
    subgraph server["On the shop's computer or on a host"]
        direction TB
        api["servidor.py<br/>Python standard library only"]
        db[("SQLite")]
        copies["The last 20 backups"]
        api --> db
        api -.-> copies
    end
    devices <-->|"one change at a time<br/>and a notice when something changed"| server
```

The whole app is in [`index.html`](index.html): the styles, the screens, the rules and even the font, which is [Barlow](https://github.com/jpt/barlow). Opened on its own, it keeps the data in the browser. Opened through the server, it uses the database on the computer, the same one the phone uses.

| Folder               | What it has                                                                                         |
| -------------------- | --------------------------------------------------------------------------------------------------- |
| [`scripts`](scripts) | The server, the accounts, the [QR code generator](scripts/qr.py) and the Windows commands           |
| [`tests`](tests)     | The 23 test scripts                                                                                 |
| [`deploy`](deploy)   | The Dockerfile, the backup script and the one that moves the database to a host                     |
| [`windows`](windows) | The shortcut and icon for the `.zip` package that [a script](scripts/empacotar-windows.ps1) puts together |
| [`exemplo`](exemplo) | The invented shop from the images                                                                   |

## When two devices change the same thing

Every change first goes into [a queue](index.html#L1314) kept on the device and only then to the server. If the connection drops, the queue waits.

Each change carries a unique code and the version of the record that device knew about. If the reply gets lost on the way, the device sends the change again, and the server can tell by the code that it was already saved. If another device touched the same record first, the version doesn't match and the server refuses:

```python
if vivo and base != rev_atual:
    res = {"ok": False, "conflito": True, "atual": {"id": id_, "k": cur[0], "v": json.loads(cur[1]), "rev": rev_atual}}
```

This happens in [`gravar`](scripts/servidor.py#L135), inside a SQLite transaction. The refused change isn't lost: it goes to the [Conflicts](index.html#L1490) screen, where it can be applied on top of the other one.

## One account per shop

The server also has a mode for hosting several shops. Each account gets [its own database file](scripts/contas.py#L266), so no query has to filter by shop.

There is no open sign-up. Whoever runs the server creates the account, and the person gets a link that works once to choose their own password. Passwords go through [scrypt with a random salt](scripts/contas.py#L31). For links and sessions, the server keeps only the hash. Changing the password signs out the other devices. And trying an e-mail that doesn't exist gets [the same answer](scripts/contas.py#L189) as a wrong password, after the same wait.

On Windows, this command starts the mode with accounts at <http://127.0.0.1:5300> and opens the screen to create a password for a test account. E-mails go to a file instead of being sent.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\dev-contas.ps1
```

## The extension

StokBriK talks to a browser extension that I also made. It sends information straight to the system, so I don't have to type everything again.

Its code is private.

## How I test it

There are 23 Python scripts with more than 2,500 checks, always on invented data. Nineteen of them open the app in a browser with Playwright and do what a person would do on a computer and on a phone: sell on store credit, receive an installment, undo it. The browser simulates the phone. [One script](tests/banco.py) cuts its connection, edits the same record on both devices and checks that nothing was lost or saved twice. [Another](tests/qr_leitura.py) reads the QR code back, with a reader written just for that.

```bash
pip install playwright
python -m playwright install chromium
python tests/fluxo.py
```

Each script runs on its own. `dev_ambiente.py` and part of `tema.py` need Windows.

I program with the help of AI and check the result with automated tests.

## Who did what

The other half of the pair started the project and built the base: stock, installments, cash, the SQLite server, the dark theme and the phone version.

I joined later and did the look on the computer, the overview, the product catalog with the best-seller ranking, the accounts with login and the extension.

## Limits

- Without the server, the data stays in a single browser, and clearing the browser's data erases everything. The backup button is in the menu.
- An installment can only be received in full.
- Away from the shop's network, the phone needs [Tailscale](https://tailscale.com) or a hosted server.
- It doesn't issue invoices.
- Almost all of the app is in one 2,400-line file. It's easy to open and to copy, but finding things in it takes work.

## Contact

I'm Gildo Neto, a Computer Science student in Brazil, looking for a software development internship. You can reach me on [LinkedIn](https://www.linkedin.com/in/gildo-neto-7b9674351).

I also built a stock and sales system for a fitness-wear shop: [blackcherry](https://github.com/gildonetto/blackcherry).
