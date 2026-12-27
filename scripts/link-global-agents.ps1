<#
.SYNOPSIS
  Links <repo>\global\AGENTS.md into local AI tool global rule locations on Windows.

.DESCRIPTION
  By default, links only tools whose config directory already exists.
  Creates a timestamped backup (.bak-YYYYMMDD-HHmmss) before replacing any
  existing non-symlink file. If SymbolicLink creation fails due to missing
  privileges, prompts the user to enable Developer Mode / run elevated, or
  fall back to HardLink / Copy.

.PARAMETER All
  Create parent directories as needed and link all known targets.

.PARAMETER Targets
  Explicit list of targets: codex, claude, gemini, antigravity.
#>
[CmdletBinding()]
param(
    [switch]$All,
    [ValidateSet('codex', 'claude', 'gemini', 'antigravity')]
    [string[]]$Targets
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Source = Join-Path $RepoRoot 'global\AGENTS.md'

if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
    Write-Error "Source file not found: $Source"
    exit 1
}

$TargetMap = [ordered]@{
    codex       = Join-Path $HOME '.codex\AGENTS.md'
    claude      = Join-Path $HOME '.claude\CLAUDE.md'
    gemini      = Join-Path $HOME '.gemini\GEMINI.md'
    antigravity = Join-Path $HOME '.gemini\config\AGENTS.md'
}

$Selected = @()
if ($Targets -and $Targets.Count -gt 0) {
    $Selected = $Targets
} elseif ($All) {
    $Selected = @($TargetMap.Keys)
} else {
    foreach ($name in $TargetMap.Keys) {
        $parent = Split-Path -Path $TargetMap[$name] -Parent
        if (Test-Path -LiteralPath $parent -PathType Container) {
            $Selected += $name
        } else {
            Write-Host "[skip]   $name ($parent not found)"
        }
    }
}

if ($Selected.Count -eq 0) {
    Write-Host "No matching targets selected. Re-run with -All or -Targets <list>."
    exit 0
}

$Timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'

foreach ($name in $Selected) {
    $dest = $TargetMap[$name]
    $parent = Split-Path -Path $dest -Parent

    if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
    }

    $existing = Get-Item -LiteralPath $dest -Force -ErrorAction SilentlyContinue
    if ($null -ne $existing) {
        if ($existing.LinkType -eq 'SymbolicLink') {
            $resolvedTarget = $existing.Target
            if ($resolvedTarget -is [array]) { $resolvedTarget = $resolvedTarget[0] }
            if ($resolvedTarget -eq $Source) {
                Write-Host "[ok]     $name: $dest -> $Source (already linked)"
                continue
            }
            Remove-Item -LiteralPath $dest -Force
        } else {
            $backup = "$dest.bak-$Timestamp"
            Move-Item -LiteralPath $dest -Destination $backup
            Write-Host "[backup] $name: $dest -> $backup"
        }
    }

    try {
        New-Item -ItemType SymbolicLink -Path $dest -Target $Source | Out-Null
        Write-Host "[linked] $name: $dest -> $Source"
    } catch {
        Write-Warning "Failed to create SymbolicLink for $name ($dest): $($_.Exception.Message)"
        Write-Host "Tip: Enable Windows Developer Mode (Settings -> System -> For developers) or run PowerShell as Administrator."
        $choice = Read-Host "Fallback for ${name}? [H]ardLink / [C]opy / [S]kip (default: S)"
        switch ($choice.Trim().ToUpperInvariant()) {
            'H' {
                New-Item -ItemType HardLink -Path $dest -Target $Source | Out-Null
                Write-Host "[hardlink] $name: $dest <-> $Source"
            }
            'C' {
                Copy-Item -LiteralPath $Source -Destination $dest -Force
                Write-Host "[copied] $name: $Source -> $dest (note: will not auto-sync on git pull)"
            }
            default {
                Write-Host "[skip]   $name: skipped after symlink failure"
            }
        }
    }
}
