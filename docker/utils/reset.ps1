#!/usr/bin/env pwsh

# Get the directory where this script is located (the utils directory)
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
# The docker directory is the parent of the utils directory
$dockerDir = Split-Path -Parent $scriptDir

Write-Host "WARNING: This will remove all supabase and analytics-db data. This action cannot be undone!"
$reply = Read-Host "Are you sure you want to proceed? (y/N)"
if ($reply -notmatch '^[Yy]$') {
    Write-Host "Operation cancelled."
    exit 1
}

Write-Host "Cleaning up data directories..."

# Detect if we're in prod or dev environment
# Check if compose.dev.yaml exists in the docker directory (only present in dev, not deployed to prod)
if (Test-Path (Join-Path $dockerDir "compose.dev.yaml")) {
    # Development: use local bind mount paths
    $dbDataDir = Join-Path $dockerDir "volumes/db/data"
    $analyticsDbDataDir = Join-Path $dockerDir "volumes/analytics-db/data"
    $storageDataDir = Join-Path $dockerDir "volumes/storage"
    Write-Host "Detected development environment"
} else {
    # Production: use VM mount paths
    $dbDataDir = "/mnt/db-data/db"
    $analyticsDbDataDir = "/mnt/db-data/analytics-db"
    $storageDataDir = "/mnt/db-data/storage"
    Write-Host "Detected production environment"
}

$bindMounts = @(
    $dbDataDir
    $analyticsDbDataDir
    $storageDataDir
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

