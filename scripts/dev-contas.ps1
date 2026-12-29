# StokBriK — DEV do modo CONTAS (v2.49): servidor com login próprio em http://127.0.0.1:5300, dados de teste em
# %LOCALAPPDATA%\StokBriK-DEV\contas (nunca a produção). E-mails não saem do computador: ficam em emails.jsonl nessa pasta.
# Na primeira vez cria a conta de teste "teste@exemplo.com" e abre o link para criar a senha.
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\dev-contas.ps1 [-Parar] [-Email outro@exemplo.com]
param([switch]$Parar, [string]$Email = 'teste@exemplo.com', [int]$Porta = 5300)
$ErrorActionPreference = 'Stop'
$repo  = Split-Path -Parent $PSScriptRoot
$dados = Join-Path $env:LOCALAPPDATA 'StokBriK-DEV\contas'
$base  = "http://127.0.0.1:$Porta"
New-Item -ItemType Directory -Force $dados | Out-Null
$pidArq = Join-Path $dados 'servidor.pid'

function Rodando { try { (Invoke-WebRequest "$base/api/ping" -Headers @{ 'X-StokBriK' = '1' } -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false } }

if ($Parar) {
  if (Test-Path $pidArq) { $id = [int](Get-Content $pidArq); Stop-Process -Id $id -ErrorAction SilentlyContinue; Remove-Item $pidArq -ErrorAction SilentlyContinue; Write-Host "Servidor de contas (DEV) parado." }
  else { Write-Host "Nada para parar." }
  exit 0
}

if (-not (Rodando)) {
  $py = (& python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))" 2>$null)
  if (-not $py -or -not (Test-Path $py)) { $py = (& python -c "import sys;print(sys.executable)" 2>$null) }
  Start-Process -FilePath $py -ArgumentList @("`"$repo\scripts\servidor.py`"", '--contas', '--host', '127.0.0.1', '--porta', $Porta, '--dados', "`"$dados`"") -WorkingDirectory $repo -WindowStyle Hidden | Out-Null
  for ($i = 0; $i -lt 30 -and -not (Rodando); $i++) { Start-Sleep -Milliseconds 300 }
  if (-not (Rodando)) { Write-Host "O servidor não respondeu. Veja $dados\servidor.log"; exit 1 }
}
Write-Host "Servidor de contas (DEV): $base   ·   dados de teste: $dados"

# conta de teste: se ainda não tem senha, gera um link novo e abre
$lista = & python "$repo\scripts\contas-admin.py" --dados $dados --base $base listar
$url = "$base/"
if (-not ($lista -match [regex]::Escape($Email))) {
  $saida = & python "$repo\scripts\contas-admin.py" --dados $dados --base $base criar $Email --sem-email
} elseif ($lista -match ([regex]::Escape($Email) + '\s+\S+\s+senha:(?!sim)')) {
  $saida = & python "$repo\scripts\contas-admin.py" --dados $dados --base $base link $Email --sem-email
}
if ($saida) { $m = [regex]::Match(($saida -join "`n"), 'http\S+/criar-senha#\S+'); if ($m.Success) { $url = $m.Value; Write-Host "Link para criar a senha de $Email aberto no navegador." } }
# e-mails do DEV (esqueci a senha, boas-vindas): não saem do PC; mostra o link do mais recente
$emails = Join-Path $dados 'emails.jsonl'
if (Test-Path $emails) {
  $ult = Get-Content $emails -Encoding UTF8 | Select-Object -Last 1 | ConvertFrom-Json
  $lk = [regex]::Match($ult.texto, 'http\S+/criar-senha#\S+')
  Write-Host "Último e-mail (DEV, não enviado): para $($ult.para) em $($ult.quando)"
  if ($lk.Success) { Write-Host "  link: $($lk.Value)" }
  Write-Host "Todos os e-mails do DEV: $emails"
}

$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
$perfil = Join-Path $env:LOCALAPPDATA 'StokBriK-DEV\edge-contas'
if ($edge) { Start-Process -FilePath $edge -ArgumentList @("--app=$url", "--user-data-dir=`"$perfil`"", '--no-first-run', '--no-default-browser-check', '--window-size=1280,820') | Out-Null }
else { Start-Process $url }
