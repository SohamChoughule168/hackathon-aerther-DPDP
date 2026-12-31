#requires -Version 5.1
<#
.SYNOPSIS
    Launches OpenCode for the Aether'27 Citizen-First DPDP Consent Manager project.

.DESCRIPTION
    This project-local launcher starts OpenCode from the project directory with only
    the required experimental features enabled for that process. It preserves existing
    unrelated OPENCODE_FLAGS and does NOT modify persistent user or system environment
    variables, global OpenCode configuration, or global agents/skills.

    Experimental features enabled for this process only:
      - full_codemode
      - codemode_agents

    NOT enabled (not mandatory for this workspace):
      - codemode_repl

.NOTES
    - Do not use OPENCODE_FLAGS=all blindly.
    - This script does not reinstall or update OpenCode globally.
    - This script does not modify global configuration.
    - All installations are project-local.

.PARAMETER OpenCodeFlags
    Additional OPENCODE_FLAGS to append (optional). Existing OPENCODE_FLAGS are preserved.

.EXAMPLE
    .\Start-OpenCode-Aether.ps1

.EXAMPLE
    .\Start-OpenCode-Aether.ps1 -OpenCodeFlags "some-flag"
#>
[CmdletBinding()]
param(
    [string]$OpenCodeFlags
)

# Determine the script's directory (project root)
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
Push-Location -Path $scriptDir

try {
    # Build OPENCODE_FLAGS for this process only (not persistent)
    $flags = New-Object System.Collections.Generic.List[string]

    # Preserve existing unrelated OPENCODE_FLAGS if present
    if ($env:OPENCODE_FLAGS) {
        $flags.Add($env:OPENCODE_FLAGS)
    }

    # Enable only the required experimental features for this process
    $flags.Add("full_codemode")
    $flags.Add("codemode_agents")

    # Join flags into a single space-separated string
    $newFlags = $flags -join " "

    # Set for this process only (Scope = Process), does not persist
    $env:OPENCODE_FLAGS = $newFlags

    Write-Host "==============================================" -ForegroundColor Cyan
    Write-Host "  AETHER '27 — OpenCode Workspace Launcher" -ForegroundColor Cyan
    Write-Host "==============================================" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "Project directory: $scriptDir" -ForegroundColor Yellow
    Write-Host "OpenCode version:  v2.5.1 (existing global installation)" -ForegroundColor Yellow
    Write-Host "Experimental flags: full_codemode, codemode_agents" -ForegroundColor Yellow
    Write-Host "codemode_repl:     NOT enabled (not mandatory)" -ForegroundColor Yellow
    Write-Host "Scope:             Process-only (no persistent changes)" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Starting OpenCode..." -ForegroundColor Green
    Write-Host ""

    # Start OpenCode from the project directory
    opencode
}
finally {
    Pop-Location
}
