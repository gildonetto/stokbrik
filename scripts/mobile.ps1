# Inicia o SERVIDOR CENTRAL do StokBriK (banco único para Windows e iPhone) e abre a janela do Windows ligada a ele.
#   - Servidor: scripts\servidor.py na porta 5200 (sem janela de console), banco em %LOCALAPPDATA%\StokBriK\servidor\stokbrik.db
#   - Janela do Windows: Edge --app em http://127.0.0.1:5200/ com perfil próprio (não mistura com o DEV nem com a produção)
#   - Mostra o endereço para o Safari do iPhone e o QR Code; o PIN aparece no app em "Conectar celular".
# Não altera o DEV (5199) nem a produção (file://). Parar: scripts\mobile-parar.ps1
# Uso: mobile.cmd   ou   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\mobile.ps1 [-SemJanela]
param([int]$Porta = 5200, [switch]$SemJanela)
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
$dados = Join-Path $env:LOCALAPPDATA 'StokBriK\servidor'; New-Item -ItemType Directory -Force $dados | Out-Null
$h = @{ 'X-StokBriK' = '1' }
function Ping { try { Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/api/ping" -Headers $h -TimeoutSec 2 } catch { $null } }
$p = Ping
if (-not $p) {
  $py = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source; if (-not $py) { $py = (Get-Command python.exe).Source }
  Start-Process -FilePath $py -ArgumentList @("`"$raiz\scripts\servidor.py`"", '--porta', $Porta) -WorkingDirectory $raiz -WindowStyle Hidden
  for ($i = 0; $i -lt 50 -and -not $p; $i++) { Start-Sleep -Milliseconds 200; $p = Ping }
  if (-not $p) { Write-Host "O servidor não iniciou. Veja $dados\servidor.log" -ForegroundColor Red; exit 1 }
} elseif ($p.app -ne 'StokBriK-Servidor') { Write-Host "A porta $Porta está ocupada por outro programa." -ForegroundColor Red; exit 2 }
$info = Invoke-RestMethod -Uri "http://127.0.0.1:$Porta/api/info" -Headers $h -TimeoutSec 3
$url = @($info.urls)[0]
Write-Host ""; Write-Host "StokBriK — servidor central v$($p.versao) ativo (banco: $($info.banco))" -ForegroundColor Green
if ($url) {
  Write-Host "No iPhone (mesmo Wi-Fi), abra no Safari:  $url" -ForegroundColor Cyan
  Write-Host "Depois, no computador, clique em 'Conectar celular' e digite no iPhone o PIN mostrado."
  & (Get-Command python.exe).Source -X utf8 (Join-Path $raiz 'scripts\qr.py') $url
} else { Write-Host "Nenhum endereço de rede local encontrado (computador fora da rede?)." -ForegroundColor Yellow }
if (-not $SemJanela) {
  $edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
  $perfil = Join-Path $dados 'edge-perfil'
  if ($edge) { Start-Process $edge -ArgumentList @("--app=http://127.0.0.1:$Porta/", "--user-data-dir=`"$perfil`"", '--no-first-run', '--no-default-browser-check', '--window-size=1280,820') }
  else { Start-Process "http://127.0.0.1:$Porta/" }
}
