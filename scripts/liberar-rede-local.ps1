# Libera o servidor do StokBriK (porta 5200) SOMENTE para aparelhos da rede local de casa. Não desativa o firewall.
#  1. Marca a rede atual (com gateway/IPv4) como Privada — a rede de casa; redes Públicas continuam bloqueadas.
#  2. Cria (ou atualiza) a regra de entrada "StokBriK — rede local": TCP 5200, só perfil Privado, só a sub-rede local (LocalSubnet).
# Precisa de administrador: pede confirmação do Windows (UAC). Desfazer: scripts\liberar-rede-local.ps1 -Remover
param([int]$Porta = 5200, [switch]$Remover)
$ErrorActionPreference = 'Stop'
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) {
  $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Porta', $Porta); if ($Remover) { $a += '-Remover' }
  $p = Start-Process powershell -Verb RunAs -ArgumentList $a -Wait -PassThru -WindowStyle Hidden
  exit $p.ExitCode
}
$log = Join-Path $env:LOCALAPPDATA 'StokBriK\servidor\rede-local.log'; New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
function Log($t) { "$(Get-Date -Format s) $t" | Add-Content $log -Encoding UTF8; $t }
$nome = 'StokBriK — rede local'
if ($Remover) { Get-NetFirewallRule -DisplayName $nome, 'StokBriK — Tailscale' -ErrorAction SilentlyContinue | Remove-NetFirewallRule; Log 'Regras removidas (o perfil da rede foi mantido).'; exit 0 }
$perfis = Get-NetConnectionProfile | Where-Object { $_.IPv4Connectivity -ne 'Disconnected' }
foreach ($pr in $perfis) {
  if ($pr.NetworkCategory -ne 'Private') { Set-NetConnectionProfile -InterfaceIndex $pr.InterfaceIndex -NetworkCategory Private; Log "Rede '$($pr.Name)' ($($pr.InterfaceAlias)): $($pr.NetworkCategory) -> Private" }
  else { Log "Rede '$($pr.Name)' ($($pr.InterfaceAlias)) já é Private" }
}
Get-NetFirewallRule -DisplayName $nome -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $nome -Description 'Servidor local do StokBriK (scripts\servidor.py) para o iPhone na mesma rede. Somente rede privada e sub-rede local.' `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Porta -Profile Private -RemoteAddress LocalSubnet | Out-Null
Log "Regra '$nome' criada: entrada TCP $Porta, perfil Private, RemoteAddress LocalSubnet. Firewall: $((Get-NetFirewallProfile -Name Private).Enabled)"
# Tailscale (acesso fora de casa, ex.: dados móveis): só pela interface do Tailscale e só a faixa 100.64.0.0/10 (aparelhos da sua conta)
$nomeTs = 'StokBriK — Tailscale'
Get-NetFirewallRule -DisplayName $nomeTs -ErrorAction SilentlyContinue | Remove-NetFirewallRule
$ts = Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.InterfaceDescription -match 'Tailscale' -or $_.Name -match 'Tailscale' } | Select-Object -First 1
if ($ts) {
  New-NetFirewallRule -DisplayName $nomeTs -Description 'Servidor local do StokBriK pelo Tailscale (rede privada criptografada entre os seus aparelhos). Somente a interface do Tailscale e a faixa 100.64.0.0/10.' `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Porta -RemoteAddress 100.64.0.0/10 -InterfaceAlias $ts.Name -Profile Any | Out-Null
  Log "Regra '$nomeTs' criada: entrada TCP $Porta, interface '$($ts.Name)', RemoteAddress 100.64.0.0/10."
} else { Log 'Tailscale não encontrado: regra do Tailscale não criada.' }
exit 0
