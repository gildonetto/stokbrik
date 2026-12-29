# Gera as versões da logo para o tema escuro a partir das originais, sem alterar formas nem proporções.
# Regra por pixel (o canal alfa é mantido exatamente, então bordas suaves e transparência continuam iguais):
#   preto/grafite do texto  -> branco-gelo  #F3F5F7
#   vermelho/bordô do "B"   -> vermelho claro #E35B72 (legível sobre o fundo escuro #191C22/#1E2228)
#   transparente            -> transparente (sem retângulo de fundo)
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\gerar-logo-escuro.ps1
param([string]$Raiz = (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)))
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$GELO = [System.Drawing.Color]::FromArgb(0xF3, 0xF5, 0xF7)
$VERM = [System.Drawing.Color]::FromArgb(0xE3, 0x5B, 0x72)
foreach ($par in @(@('logo.png', 'logo-escuro.png'), @('sbk.png', 'sbk-escuro.png'))) {
  $orig = Join-Path $Raiz $par[0]; $dest = Join-Path $Raiz $par[1]
  $src = [System.Drawing.Bitmap]::FromFile($orig)
  $out = New-Object System.Drawing.Bitmap($src.Width, $src.Height, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
  $n = @{ gelo = 0; vermelho = 0; transparente = 0 }
  for ($y = 0; $y -lt $src.Height; $y++) { for ($x = 0; $x -lt $src.Width; $x++) {
    $c = $src.GetPixel($x, $y)
    if ($c.A -eq 0) { $out.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(0, 0, 0, 0)); $n.transparente++; continue }
    $sat = [Math]::Max($c.R, [Math]::Max($c.G, $c.B)) - [Math]::Min($c.R, [Math]::Min($c.G, $c.B))
    if ($sat -gt 40 -and $c.R -gt $c.G) { $out.SetPixel($x, $y, [System.Drawing.Color]::FromArgb($c.A, $VERM)); $n.vermelho++ }
    else { $out.SetPixel($x, $y, [System.Drawing.Color]::FromArgb($c.A, $GELO)); $n.gelo++ }
  }}
  $out.Save($dest, [System.Drawing.Imaging.ImageFormat]::Png)
  "{0} -> {1}: {2}x{3}, gelo {4}, vermelho {5}, transparente {6}" -f $par[0], $par[1], $src.Width, $src.Height, $n.gelo, $n.vermelho, $n.transparente
  $src.Dispose(); $out.Dispose()
}
