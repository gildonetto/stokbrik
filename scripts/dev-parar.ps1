# Encerra o ambiente DEV do StokBriK: fecha a janela DEV (perfil separado) e o servidor.
# Normalmente não é preciso: ao fechar a janela, o servidor se encerra sozinho em ~20 s.
$base = 'http://127.0.0.1:5199'
$perfil = Join-Path $env:LOCALAPPDATA 'StokBriK-DEV\edge-perfil'
Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -like "*$perfil*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
try { Invoke-RestMethod "$base/__dev/parar" -TimeoutSec 2 | Out-Null } catch {}
Write-Host 'Ambiente DEV encerrado.'
