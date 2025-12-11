#!/usr/bin/env pwsh

# Get the directory where this script is located
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition

Write-Host "WARNING: This will remove all supabase and analytics-db data. This action cannot be undone!"
$reply = Read-Host "Are you sure you want to proceed? (y/N)"
if ($reply -notmatch '^[Yy]$') {
    Write-Host "Operation cancelled."
    exit 1
}

Write-Host "Cleaning up data directories..."

# Detect if we're in prod or dev environment
# Check if compose.dev.yaml exists (only present in dev, not deployed to prod)
if (Test-Path (Join-Path $scriptDir "compose.dev.yaml")) {
    # Development: use local bind mount paths
    $dbDataDir = Join-Path $scriptDir "volumes/db/data"
    $analyticsDbDataDir = Join-Path $scriptDir "volumes/analytics-db/data"
    Write-Host "Detected development environment"
} else {
    # Production: use VM mount paths
    $dbDataDir = "/mnt/db-data/db"
    $analyticsDbDataDir = "/mnt/db-data/analytics-db"
    Write-Host "Detected production environment"
}

$bindMounts = @(
    $dbDataDir
    $analyticsDbDataDir
)

foreach ($dir in $bindMounts) {
    if (Test-Path $dir) {
        Write-Host "Deleting $dir..."
        Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction SilentlyContinue
    } else {
        Write-Host "Directory $dir does not exist. Skipping deletion step..."
    }
}

Write-Host "Cleanup complete!"

