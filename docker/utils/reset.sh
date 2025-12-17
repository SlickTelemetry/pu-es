#!/bin/bash

# Get the directory where this script is located (the utils directory)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# The docker directory is the parent of the utils directory
DOCKER_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "WARNING: This will remove all supabase and analytics-db data. This action cannot be undone!"
read -p "Are you sure you want to proceed? (y/N) " -n 1 -r
echo    # Move to a new line
if [[ ! $REPLY =~ ^[Yy]$ ]]
then
    echo "Operation cancelled."
    exit 1
fi

echo "Cleaning up data directories..."

# Detect if we're in prod or dev environment
# Check if compose.dev.yaml exists in the docker directory (only present in dev, not deployed to prod)
if [[ -f "$DOCKER_DIR/compose.dev.yaml" ]]; then
    # Development: use local bind mount paths
    DB_DATA_DIR="$DOCKER_DIR/volumes/db/data"
    ANALYTICS_DB_DATA_DIR="$DOCKER_DIR/volumes/analytics-db/data"
    STORAGE_DATA_DIR="$DOCKER_DIR/volumes/storage"
    echo "Detected development environment"
else
    # Production: use VM mount paths
    DB_DATA_DIR="/mnt/db-data/db"
    ANALYTICS_DB_DATA_DIR="/mnt/db-data/analytics-db"
    STORAGE_DATA_DIR="/mnt/db-data/storage"
    echo "Detected production environment"
fi

BIND_MOUNTS=(
  "$DB_DATA_DIR"
  "$ANALYTICS_DB_DATA_DIR"
  "$STORAGE_DATA_DIR"
)

for DIR in "${BIND_MOUNTS[@]}"; do
  if [ -d "$DIR" ]; then
    echo "Deleting $DIR..."
    rm -rf "$DIR"
  else
    echo "Directory $DIR does not exist. Skipping deletion step..."
  fi
done

echo "Cleanup complete!"