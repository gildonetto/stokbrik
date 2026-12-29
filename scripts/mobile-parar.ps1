# Para o servidor central do StokBriK (porta 5200). Os dados ficam salvos no banco; as janelas abertas mostram "Sem conexão".
param([int]$Porta = 5200)
try {
  Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$Porta/api/parar" -Headers @{ 'X-StokBriK' = '1' } -ContentType 'application/json' -Body '{}' -TimeoutSec 3 | Out-Null
  Write-Host 'Servidor do StokBriK parado.'
} catch { Write-Host "Nenhum servidor do StokBriK respondendo na porta $Porta." }
