# Cria (ou atualiza) o atalho "StokBriK — DEV" na área de trabalho, com o ícone oficial do app.
# O atalho chama scripts\dev.ps1 deste repositório; continua válido após atualizações do código.
$repo = Split-Path -Parent $PSScriptRoot
$desk = [Environment]::GetFolderPath('Desktop')
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path $desk 'StokBriK — DEV.lnk'))
$lnk.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$lnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$repo\scripts\dev.ps1`""
$lnk.WorkingDirectory = $repo
$lnk.IconLocation = (Join-Path $repo 'windows\icon.ico') + ',0'
$lnk.Description = 'StokBriK em modo de desenvolvimento (hot reload, dados de teste)'
$lnk.WindowStyle = 7
$lnk.Save()
Write-Host "Atalho criado: $(Join-Path $desk 'StokBriK — DEV.lnk')"
