$dir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$app  = Join-Path $dir 'index.html'
$url  = 'file:///' + ($app -replace '\\','/')
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { Write-Host 'Microsoft Edge nao encontrado. Abra o arquivo index.html no navegador.'; pause; exit 1 }
$ws = New-Object -ComObject WScript.Shell
$places = @([Environment]::GetFolderPath('Desktop'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'))
foreach ($place in $places) {
  $lnk = $ws.CreateShortcut((Join-Path $place 'StokBriK.lnk'))
  $lnk.TargetPath       = $edge
  $lnk.Arguments        = "--app=`"$url`" --window-size=1280,820"
  $lnk.IconLocation     = (Join-Path $dir 'icon.ico')
  $lnk.WorkingDirectory = $dir
  $lnk.Description      = 'StokBriK'
  $lnk.Save()
}
Write-Host 'Pronto! Atalho StokBriK criado na Area de Trabalho e no Menu Iniciar.'
Start-Sleep -Seconds 3
