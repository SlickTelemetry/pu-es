#!/usr/bin/env bash
set -euo pipefail

# Resolve paths relative to this script (works no matter where you run it from)
# SCRIPT_DIR is the utils directory; DOCKER_DIR is the parent docker directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

VM="root@91.98.22.194"
DEST="/root/pues"
SSH_OPTS="-i ~/.ssh/hetzner -o StrictHostKeyChecking=accept-new"
RSYNC_SSH="ssh $SSH_OPTS"

# Sanity checks
[[ -f "$DOCKER_DIR/compose.prod.yaml" ]] || { echo "docker/compose.prod.yaml file not found"; exit 1; }
[[ -f "$DOCKER_DIR/.env.docker.prod" ]] || { echo "docker/.env.docker.prod file not found"; exit 1; }
[[ -d "$DOCKER_DIR/volumes" ]] || { echo "docker/volumes/ directory not found"; exit 1; }
[[ -f "$SCRIPT_DIR/reset.sh" ]] || { echo "docker/utils/reset.sh file not found"; exit 1; }

# Ensure remote dirs
ssh $SSH_OPTS "$VM" "mkdir -p '$DEST/docker/volumes' '$DEST/docker/utils'" || { echo "Failed to create remote directory"; exit 1; }

# Sync ONLY prod compose, prod env, and volumes/, excluding local data dirs
rsync -avz -e "$RSYNC_SSH" "$DOCKER_DIR/compose.prod.yaml" "$VM:$DEST/docker/compose.prod.yaml"
rsync -avz --delete \
  --exclude 'db/data/' \
  --exclude 'analytics-db/data/' \
  -e "$RSYNC_SSH" "$DOCKER_DIR/volumes/" "$VM:$DEST/docker/volumes/"
rsync -avz -e "$RSYNC_SSH" "$DOCKER_DIR/.env.docker.prod" "$VM:$DEST/docker/.env.docker.prod"
rsync -avz -e "$RSYNC_SSH" "$SCRIPT_DIR/reset.sh" "$VM:$DEST/docker/utils/reset.sh"

# Make reset.sh executable on the server
ssh $SSH_OPTS "$VM" "chmod +x '$DEST/docker/utils/reset.sh'" || { echo "Failed to make reset.sh executable"; exit 1; }

# Pull and start stack
ssh $SSH_OPTS "$VM" "
  cd '$DEST' &&
  docker compose -f docker/compose.prod.yaml --env-file docker/.env.docker.prod pull &&
  docker compose -f docker/compose.prod.yaml --env-file docker/.env.docker.prod up --detach &&
  docker compose -f docker/compose.prod.yaml --env-file docker/.env.docker.prod rm -f &&
  docker image prune -a -f
"
