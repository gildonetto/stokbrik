# StokBriK — modo DEV (comando padrão). Uso: scripts\dev.ps1  |  dev.cmd  |  atalho "StokBriK — DEV" na área de trabalho
#   -Reiniciar   reinicia o servidor DEV (ex.: depois de mudar o próprio dev_server.py)
#   -SemJanela   só garante o servidor rodando (útil em testes)
# O que faz: sobe o servidor DEV (scripts\dev_server.py) se ele não estiver rodando; se a janela DEV já estiver
# aberta, manda recarregar e traz para frente (sem abrir outra); senão abre o app numa janela própria do Edge,
# com perfil separado (dados de teste independentes da produção).
param([switch]$Reiniciar, [switch]$SemJanela)
$ErrorActionPreference = 'Stop'
$repo  = Split-Path -Parent $PSScriptRoot
$porta = 5199
$base  = "http://127.0.0.1:$porta"
$est   = Join-Path $env:LOCALAPPDATA 'StokBriK-DEV'
$perfil = Join-Path $est 'edge-perfil'
New-Item -ItemType Directory -Force $est | Out-Null
$logPs = Join-Path $est 'dev.log'
function Log($m) { Add-Content -Path $logPs -Value ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss ') + $m) -Encoding UTF8 }
function Ping { try { Invoke-RestMethod "$base/__dev/ping" -TimeoutSec 2 } catch { $null } }
function Aviso($titulo, $texto) {
  Log "ERRO: $texto"
  try { Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show($texto, $titulo, 'OK', 'Error') | Out-Null } catch { Write-Host $texto }
}

$p = Ping
if ($p -and $p.app -ne 'StokBriK-DEV') { Aviso 'StokBriK — DEV' "A porta $porta está em uso por outro programa. Feche-o e tente de novo."; exit 2 }
if (-not $p -and (Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue)) { Aviso 'StokBriK — DEV' "A porta $porta está em uso por outro programa. Feche-o e tente de novo."; exit 2 }
if ($p -and $p.raiz -ne $repo) { Log "servidor DEV de outra pasta ($($p.raiz)); reiniciando"; $Reiniciar = $true }

if ($Reiniciar -and $p) {
  try { Invoke-RestMethod "$base/__dev/parar" -TimeoutSec 2 | Out-Null } catch {}
  for ($i = 0; $i -lt 30 -and (Ping); $i++) { Start-Sleep -Milliseconds 200 }
  $p = $null
}

if (-not $p) {
  $py = (& python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))" 2>$null)
  if (-not $py -or -not (Test-Path $py)) { $py = (& python -c "import sys;print(sys.executable)" 2>$null) }
  if (-not $py) { Aviso 'StokBriK — DEV' 'Python não encontrado. Instale o Python 3 para usar o modo DEV.'; exit 1 }
  Start-Process -FilePath $py -ArgumentList @("`"$repo\scripts\dev_server.py`"", '--porta', $porta) -WorkingDirectory $repo -WindowStyle Hidden | Out-Null
  for ($i = 0; $i -lt 50 -and -not ($p = Ping); $i++) { Start-Sleep -Milliseconds 200 }
  if (-not $p) { Aviso 'StokBriK — DEV' "O servidor DEV não iniciou. Veja $est\dev-server.log"; exit 1 }
  Log "servidor iniciado (pid $($p.pid), v$($p.versao))"
}
if ($SemJanela) { Write-Host "Servidor DEV em $base (v$($p.versao))"; exit 0 }

if ($p.clientes -gt 0) {
  Invoke-RestMethod "$base/__dev/reload" -TimeoutSec 2 | Out-Null
  $ws = New-Object -ComObject WScript.Shell
  $ok = $ws.AppActivate('StokBriK — DEV')
  Log "janela já aberta: recarregada$(if($ok){' e trazida para frente'})"
  exit 0
}

$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { Start-Process "$base/"; Log 'Edge não encontrado: aberto no navegador padrão'; exit 0 }
Start-Process -FilePath $edge -ArgumentList @("--app=$base/", "--user-data-dir=`"$perfil`"", '--no-first-run', '--no-default-browser-check', '--window-size=1280,820') | Out-Null
Log "janela DEV aberta (v$($p.versao))"
