# Cria (ou atualiza) o atalho "StokBriK — Banco Central" na área de trabalho: a mesma versão usada no iPhone.
# O atalho chama scripts\mobile.ps1 deste repositório (sobe o servidor central na porta 5200, se ainda não estiver rodando,
# e abre a janela do Windows ligada ao banco único). Não mexe no DEV nem na produção.
$repo = Split-Path -Parent $PSScriptRoot
$desk = [Environment]::GetFolderPath('Desktop')
$caminho = Join-Path $desk 'StokBriK — Banco Central.lnk'
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($caminho)
$lnk.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$lnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$repo\scripts\mobile.ps1`""
$lnk.WorkingDirectory = $repo
$lnk.IconLocation = (Join-Path $repo 'icons\favicon.ico') + ',0'
$lnk.Description = 'StokBriK no banco central (o mesmo do iPhone): inicia o servidor e abre a janela do Windows'
$lnk.WindowStyle = 7
$lnk.Save()
Write-Host "Atalho criado: $caminho"
