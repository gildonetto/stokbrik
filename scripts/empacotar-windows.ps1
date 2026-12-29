# Gera dist\StokBriK-Windows.zip com o app + arquivos do pacote local.
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\empacotar-windows.ps1
$ErrorActionPreference = 'Stop'
$raiz  = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$dist  = Join-Path $raiz 'dist'
$stage = Join-Path $dist 'StokBriK'
$zip   = Join-Path $dist 'StokBriK-Windows.zip'

if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
if (Test-Path $zip)   { Remove-Item -Force $zip }
New-Item -ItemType Directory -Force $stage | Out-Null

foreach ($f in 'index.html', 'logo.png', 'sbk.png', 'logo-escuro.png', 'sbk-escuro.png', 'icon.png', 'manifest.webmanifest') {
  Copy-Item (Join-Path $raiz $f) $stage
}
Copy-Item (Join-Path $raiz 'icons') (Join-Path $stage 'icons') -Recurse   # v2.27: favicons e ícones do PWA
Copy-Item (Join-Path $raiz 'windows\*') $stage

# .NET direto (Compress-Archive do PowerShell 5.1 grava caminhos com "\")
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::Open($zip, 'Create')
try {
  foreach ($f in Get-ChildItem $stage -File -Recurse) {
    $rel = $f.FullName.Substring($stage.Length).TrimStart('\').Replace('\', '/')
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $f.FullName, 'StokBriK/' + $rel, 'Optimal') | Out-Null
  }
} finally { $z.Dispose() }
Remove-Item -Recurse -Force $stage
Write-Host "Pacote gerado: $zip"
