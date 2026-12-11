<#
.SYNOPSIS
    Data-preserving Upgrade and Tag Rollback Script (Section 14 R15)
#>
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("Upgrade", "Rollback")]
    [string]$Action,

    [Parameter()]
    [string]$TargetTag = "v1.0.0-slice7a",

    [Parameter()]
    [string]$DataDir = ".\server_data",

    [Parameter()]
    [string]$BackupSnapshot = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot

if ($Action -eq "Upgrade") {
    $ts = Get-Date -Format "yyyyMMdd_HHmmss"
    $preUpgradeDir = Join-Path $DataDir "backups\pre_upgrade_$ts"
    New-Item -ItemType Directory -Force -Path $preUpgradeDir | Out-Null
    foreach ($db in @("hms_pharmacy.db", "audit.db")) {
        $src = Join-Path $DataDir "live_db\$db"
        if (Test-Path $src) {
            Copy-Item $src (Join-Path $preUpgradeDir $db) -Force
            Write-Host "[OK] Preserved $db to $preUpgradeDir"
        }
    }
    git -C $RepoRoot checkout $TargetTag
    Write-Host "[OK] Upgraded source to tag $TargetTag. Database preserved."
}
elseif ($Action -eq "Rollback") {
    if ($BackupSnapshot -and (Test-Path $BackupSnapshot)) {
        foreach ($db in @("hms_pharmacy.db", "audit.db")) {
            $bak = Join-Path $BackupSnapshot $db
            $dst = Join-Path $DataDir "live_db\$db"
            if (Test-Path $bak) {
                Copy-Item $bak $dst -Force
                Write-Host "[OK] Restored $db from $BackupSnapshot"
            }
        }
    }
    git -C $RepoRoot checkout $TargetTag
    Write-Host "[OK] Rolled back repository to tag $TargetTag."
}
