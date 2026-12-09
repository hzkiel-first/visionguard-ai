<#
.SYNOPSIS
    Network & Multi-Device Diagnostics for AI_Human_Recognition_System
.DESCRIPTION
    Displays active IPv4 network interfaces, tests Waitress TCP port 5000 binding,
    inspects Windows Firewall inbound rules (with optional -FixFirewall elevation),
    and verifies local + LAN HTTP health responses.
.EXAMPLE
    .\network_diagnostics.ps1
    .\network_diagnostics.ps1 -FixFirewall
#>
param(
    [int]$Port = 5000,
    [switch]$FixFirewall
)

$ErrorActionPreference = "Continue"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$RuleName = "AI Human Recognition System (TCP $Port)"

Write-Host "======================================================================"
Write-Host "AI HUMAN RECOGNITION SYSTEM - NETWORK DIAGNOSTICS"
Write-Host "======================================================================"

# 1. Local IPv4 Interfaces
Write-Host "`n[1] Active IPv4 Network Interfaces:"
$Ifaces = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object { $_.IPAddress -ne "127.0.0.1" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object InterfaceAlias, IPAddress, PrefixLength, AddressState

if ($Ifaces) {
    $Ifaces | Format-Table -AutoSize
} else {
    Write-Warning "No active non-loopback IPv4 interface found."
}

$PreferredIf = $Ifaces | Where-Object { $_.AddressState -eq "Preferred" }
$PrimaryIp = ($PreferredIf | Where-Object { $_.InterfaceAlias -like "*Wi-Fi*" } | Select-Object -First 1).IPAddress
if (-not $PrimaryIp) {
    $PrimaryIp = ($PreferredIf | Select-Object -First 1).IPAddress
}
if ($PrimaryIp) {
    Write-Host "Primary Local IPv4 Address : $PrimaryIp"
    Write-Host "Recommended PC / Phone URL : http://${PrimaryIp}:${Port}"
}

# 2. Windows Firewall Rule Check / Creation
Write-Host "`n[2] Windows Firewall Inbound Rule (TCP $Port):"
$FwRule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
if (-not $FwRule) {
    # Also check any generic rule allowing TCP port 5000
    $PortFilterMatches = Get-NetFirewallPortFilter -Protocol TCP -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalPort -eq "$Port" }
    if ($PortFilterMatches) {
        Write-Host "[OK] Found existing TCP $Port port filter rule."
    } else {
        Write-Warning "No Windows Firewall inbound rule found for TCP port $Port."
        if ($FixFirewall) {
            $IsAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
                [Security.Principal.WindowsBuiltInRole]::Administrator
            )
            if ($IsAdmin) {
                New-NetFirewallRule -DisplayName $RuleName -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Port -Profile Any | Out-Null
                Write-Host "[FIXED] Created Windows Firewall inbound rule '$RuleName'."
            } else {
                Write-Host "[ELEVATE] Launching elevated PowerShell to add firewall rule..."
                $Cmd = "New-NetFirewallRule -DisplayName '$RuleName' -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Port -Profile Any"
                Start-Process powershell -Verb RunAs -Wait -ArgumentList "-NoProfile -Command `"$Cmd`""
                $FwRule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
                if ($FwRule) {
                    Write-Host "[FIXED] Firewall rule added successfully."
                } else {
                    Write-Warning "Firewall rule was not added (UAC may have been canceled)."
                }
            }
        } else {
            Write-Host "Run '.\network_diagnostics.ps1 -FixFirewall' (or run as Administrator) to create it automatically."
        }
    }
} else {
    $FwRule | Select-Object DisplayName, Enabled, Direction, Action, Profile | Format-Table -AutoSize
}

# 3. Waitress / TCP Port 5000 Listener Verification
Write-Host "`n[3] Waitress TCP Listener on Port ${Port}:"
$Listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($Listeners) {
    $Listeners | Select-Object LocalAddress, LocalPort, State, OwningProcess | Format-Table -AutoSize
    $BoundAll = $Listeners | Where-Object { $_.LocalAddress -eq "0.0.0.0" -or $_.LocalAddress -eq "::" }
    if ($BoundAll) {
        Write-Host "[OK] Server is bound to all interfaces (0.0.0.0:$Port) for LAN access."
    } else {
        Write-Warning "Server is only bound to loopback ($($Listeners.LocalAddress -join ', ')). Restart with .\run_web.ps1 -BindHost 0.0.0.0 -Port $Port"
    }
} else {
    Write-Warning "Nothing is currently listening on TCP port $Port. Start server with .\run_web.ps1"
}

# 4. Port & HTTP /health Connectivity Tests
Write-Host "`n[4] HTTP Connectivity Verification:"
foreach ($TargetHost in @("127.0.0.1", $PrimaryIp) | Where-Object { $_ }) {
    $TcpOk = (Test-NetConnection -ComputerName $TargetHost -Port $Port -WarningAction SilentlyContinue).TcpTestSucceeded
    Write-Host ("  TCP {0}:{1} -> {2}" -f $TargetHost, $Port, $(if ($TcpOk) { "OPEN" } else { "CLOSED" }))
    if ($TcpOk) {
        try {
            $Resp = Invoke-WebRequest -Uri "http://${TargetHost}:${Port}/health" -UseBasicParsing -TimeoutSec 5
            Write-Host ("  HTTP http://{0}:{1}/health -> {2} {3}" -f $TargetHost, $Port, $Resp.StatusCode, $Resp.Content.Trim())
        } catch {
            Write-Warning "  HTTP probe failed for ${TargetHost}:${Port}: $_"
        }
    }
}

Write-Host "`nDiagnostics complete."
