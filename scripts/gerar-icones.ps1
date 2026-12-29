# Gera icon.png (256 px) e windows\icon.ico (16, 32, 48, 256 px) a partir de uma imagem quadrada.
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\gerar-icones.ps1 -Origem "C:\caminho\logo.png"
param([Parameter(Mandatory)][string]$Origem)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$raiz = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$src = [Drawing.Image]::FromFile($Origem)
function Get-Png([int]$n) {
  $bmp = New-Object Drawing.Bitmap $n, $n
  $g = [Drawing.Graphics]::FromImage($bmp)
  $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::HighQuality
  $g.PixelOffsetMode = [Drawing.Drawing2D.PixelOffsetMode]::HighQuality
  $g.DrawImage($src, 0, 0, $n, $n); $g.Dispose()
  $ms = New-Object IO.MemoryStream; $bmp.Save($ms, [Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
  return ,$ms.ToArray()
}
# icon.png 256 px
[IO.File]::WriteAllBytes((Join-Path $raiz 'icon.png'), (Get-Png 256))
# icon.ico com PNGs embutidos
$tam = 16, 32, 48, 256; $imgs = $tam | ForEach-Object { ,(Get-Png $_) }
$ms = New-Object IO.MemoryStream; $w = New-Object IO.BinaryWriter $ms
$w.Write([UInt16]0); $w.Write([UInt16]1); $w.Write([UInt16]$tam.Count)
$off = 6 + 16 * $tam.Count
for ($i = 0; $i -lt $tam.Count; $i++) {
  $n = $tam[$i]; $b = if ($n -ge 256) { 0 } else { $n }
  $w.Write([byte]$b); $w.Write([byte]$b); $w.Write([byte]0); $w.Write([byte]0)
  $w.Write([UInt16]1); $w.Write([UInt16]32); $w.Write([UInt32]$imgs[$i].Length); $w.Write([UInt32]$off)
  $off += $imgs[$i].Length
}
foreach ($d in $imgs) { $w.Write([byte[]]$d) }
$w.Flush(); [IO.File]::WriteAllBytes((Join-Path $raiz 'windows\icon.ico'), $ms.ToArray())
$src.Dispose()
Write-Host "icon.png e windows\icon.ico gerados a partir de $Origem"
