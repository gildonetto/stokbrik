# Gera favicons e ícones instaláveis do StokBriK a partir da imagem original do "B" (etiqueta vermelha, fundo transparente).
# Não redesenha a arte: só (1) remove ruído quase invisível afastado da letra, (2) corta rente ao contorno para a letra
# aparecer maior em tamanhos pequenos e (3) redimensiona em alta qualidade.
#   Transparentes: favicon-16.png, favicon-32.png, favicon-48.png, favicon.ico (16/32/48), favicon.svg (contorno gelo só no escuro)
#   Fundo gelo #F3F5F7 (o sistema não aplica fundo próprio): apple-touch-icon.png (180), icon-192.png, icon-512.png
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\gerar-favicons.ps1 [-Origem "C:\...\favicon stokbrik.png"]
param([string]$Origem = (Join-Path $env:USERPROFILE 'Downloads\favicon stokbrik.png'),
      [string]$Destino = (Join-Path (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)) 'icons'))
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Origem)) { throw "Imagem de origem não encontrada: $Origem" }
New-Item -ItemType Directory -Force $Destino | Out-Null
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Drawing.Drawing2D; using System.Drawing.Imaging; using System.IO;
public static class Fav {
  // remove pixels semitransparentes a mais de r px de qualquer pixel sólido (alfa >= 128); bordas suaves ficam intactas
  public static Bitmap Limpar(Bitmap src, int r, out int removidos, out Rectangle caixa) {
    int w = src.Width, h = src.Height; var b = new Bitmap(w, h, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(b)) { g.CompositingMode = CompositingMode.SourceCopy; g.DrawImage(src, 0, 0, w, h); }
    var d = b.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
    var px = new byte[w * h * 4]; System.Runtime.InteropServices.Marshal.Copy(d.Scan0, px, 0, px.Length);
    var solido = new bool[w * h]; int x0 = w, y0 = h, x1 = 0, y1 = 0;
    for (int i = 0; i < w * h; i++) { if (px[i * 4 + 3] >= 128) { solido[i] = true; int x = i % w, y = i / w; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; } }
    var lin = new bool[w * h]; var perto = new bool[w * h];
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { bool v = false; for (int k = -r; k <= r && !v; k++) { int xx = x + k; if (xx >= 0 && xx < w && solido[y * w + xx]) v = true; } lin[y * w + x] = v; }
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { bool v = false; for (int k = -r; k <= r && !v; k++) { int yy = y + k; if (yy >= 0 && yy < h && lin[yy * w + x]) v = true; } perto[y * w + x] = v; }
    removidos = 0; for (int i = 0; i < w * h; i++) if (!perto[i] && px[i * 4 + 3] > 0) { px[i * 4] = px[i * 4 + 1] = px[i * 4 + 2] = px[i * 4 + 3] = 0; removidos++; }
    System.Runtime.InteropServices.Marshal.Copy(px, 0, d.Scan0, px.Length); b.UnlockBits(d);
    caixa = Rectangle.FromLTRB(x0, y0, x1 + 1, y1 + 1); return b;
  }
  // desenha a arte (recorte quadrado centrado na letra) ocupando 'escala' do lado, sobre fundo transparente ou de cor
  public static Bitmap Render(Bitmap arte, Rectangle caixa, int lado, double escala, Color? fundo) {
    var o = new Bitmap(lado, lado, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(o)) {
      g.Clear(fundo ?? Color.Transparent); g.InterpolationMode = InterpolationMode.HighQualityBicubic; g.PixelOffsetMode = PixelOffsetMode.HighQuality;
      g.CompositingQuality = CompositingQuality.HighQuality; g.SmoothingMode = SmoothingMode.HighQuality;
      int m = Math.Max(caixa.Width, caixa.Height); double alvo = lado * escala, k = alvo / m;
      double dw = caixa.Width * k, dh = caixa.Height * k, dx = (lado - dw) / 2.0, dy = (lado - dh) / 2.0;
      using (var at = new ImageAttributes()) { at.SetWrapMode(WrapMode.TileFlipXY);
        g.DrawImage(arte, new Rectangle((int)Math.Round(dx), (int)Math.Round(dy), (int)Math.Round(dw), (int)Math.Round(dh)), caixa.X, caixa.Y, caixa.Width, caixa.Height, GraphicsUnit.Pixel, at); }
    }
    return o;
  }
  public static byte[] Png(Bitmap b) { using (var ms = new MemoryStream()) { b.Save(ms, ImageFormat.Png); return ms.ToArray(); } }
  // .ico com imagens PNG embutidas (formato aceito pelo Windows Vista+ e por todos os navegadores atuais)
  public static void Ico(string caminho, byte[][] pngs, int[] lados) {
    using (var f = new FileStream(caminho, FileMode.Create)) using (var w = new BinaryWriter(f)) {
      w.Write((short)0); w.Write((short)1); w.Write((short)pngs.Length); int off = 6 + 16 * pngs.Length;
      for (int i = 0; i < pngs.Length; i++) { w.Write((byte)(lados[i] >= 256 ? 0 : lados[i])); w.Write((byte)(lados[i] >= 256 ? 0 : lados[i])); w.Write((byte)0); w.Write((byte)0);
        w.Write((short)1); w.Write((short)32); w.Write(pngs[i].Length); w.Write(off); off += pngs[i].Length; }
      foreach (var p in pngs) w.Write(p);
    }
  }
}
'@
$src = [System.Drawing.Bitmap]::FromFile($Origem)
$rem = 0; $caixa = New-Object System.Drawing.Rectangle
$arte = [Fav]::Limpar($src, 4, [ref]$rem, [ref]$caixa); $src.Dispose()
"Origem: $Origem  |  ruído removido: $rem px  |  contorno da letra: $($caixa.Width)x$($caixa.Height) em ($($caixa.X),$($caixa.Y))"
$GELO = [System.Drawing.Color]::FromArgb(255, 0xF3, 0xF5, 0xF7)
# transparentes: quase sem margem (letra maior possível em 16-48 px); ícones com fundo: margem para cantos arredondados do iOS
$saidas = @(
  @{ n = 'favicon-16.png'; l = 16; e = 1.0; f = $null }, @{ n = 'favicon-32.png'; l = 32; e = 0.97; f = $null }, @{ n = 'favicon-48.png'; l = 48; e = 0.94; f = $null },
  @{ n = 'apple-touch-icon.png'; l = 180; e = 0.68; f = $GELO }, @{ n = 'icon-192.png'; l = 192; e = 0.68; f = $GELO }, @{ n = 'icon-512.png'; l = 512; e = 0.68; f = $GELO },
  @{ n = 'favicon-svg-base.png'; l = 256; e = 0.92; f = $null })
$ico = @()
foreach ($s in $saidas) {
  $bm = [Fav]::Render($arte, $caixa, $s.l, $s.e, $s.f); $bytes = [Fav]::Png($bm); $bm.Dispose()
  if ($s.n -ne 'favicon-svg-base.png') { [IO.File]::WriteAllBytes((Join-Path $Destino $s.n), $bytes); "  $($s.n)  $($s.l)x$($s.l)  $($bytes.Length) bytes" }
  if ($s.l -le 48) { $ico += , $bytes }
  if ($s.n -eq 'favicon-svg-base.png') { $b64 = [Convert]::ToBase64String($bytes) }
}
[Fav]::Ico((Join-Path $Destino 'favicon.ico'), [byte[][]]$ico, [int[]](16, 32, 48)); "  favicon.ico  16/32/48"
# SVG: mesma arte; no tema escuro do navegador ganha um contorno gelo fino (sem mudar as cores do B) para destacar na aba escura
$svg = @"
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 256 256">
<style>.c{display:none}@media (prefers-color-scheme:dark){.c{display:inline}}</style>
<defs><filter id="contorno" x="-10%" y="-10%" width="120%" height="120%"><feMorphology in="SourceAlpha" operator="dilate" radius="7"/><feComponentTransfer><feFuncA type="linear" slope="1"/></feComponentTransfer><feFlood flood-color="#F3F5F7"/><feComposite operator="in" in2="SourceGraphic"/></filter>
<filter id="halo" x="-10%" y="-10%" width="120%" height="120%"><feMorphology in="SourceAlpha" operator="dilate" radius="7" result="d"/><feFlood flood-color="#F3F5F7"/><feComposite in2="d" operator="in"/></filter></defs>
<image class="c" filter="url(#halo)" width="256" height="256" xlink:href="data:image/png;base64,$b64"/>
<image width="256" height="256" xlink:href="data:image/png;base64,$b64"/>
</svg>
"@
[IO.File]::WriteAllText((Join-Path $Destino 'favicon.svg'), $svg, (New-Object Text.UTF8Encoding $false)); "  favicon.svg  (contorno gelo só com prefers-color-scheme: dark)"
$arte.Dispose()
