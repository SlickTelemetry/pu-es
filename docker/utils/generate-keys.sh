#!/bin/sh
#
# Generate secrets and legacy symmetric JWT API keys for self-hosted Supabase.
#
# Generates: JWT_SECRET, ANON_KEY, SERVICE_ROLE_KEY, and other secrets
# needed for a fresh installation.
#
# Usage:
#   sh generate-keys.sh              # Interactive: prints keys, prompts to update .env
#   sh generate-keys.sh --update-env # Prints keys and writes them to .env
#   sh generate-keys.sh | tee keys   # Non-interactive: prints keys only
#
# Portions of this code are derived from Inder Singh's setup.sh shell script.
# Copyright 2025 Inder Singh. Licensed under Apache License 2.0.
# Original source: https://github.com/singh-inder/supabase-automated-self-host/blob/main/setup.sh
#

set -e

# Detect docker directory relative to this script so it works from any CWD
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DOCKER_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Detect if we're in dev (compose.dev.yaml present) or prod
if [ -f "$DOCKER_DIR/compose.dev.yaml" ]; then
    ENV_FILE="$DOCKER_DIR/.env.docker"
    echo "Detected development environment"
else
    ENV_FILE="$DOCKER_DIR/.env.docker.prod"
    echo "Detected production environment"
fi

gen_hex() {
    openssl rand -hex "$1"
}

gen_base64() {
    openssl rand -base64 "$1"
}

base64_url_encode() {
    openssl enc -base64 -A | tr '+/' '-_' | tr -d '='
}

gen_token() {
    payload=$1
    payload_base64=$(printf %s "$payload" | base64_url_encode)
    header_base64=$(printf %s "$header" | base64_url_encode)
    signed_content="${header_base64}.${payload_base64}"
    signature=$(printf %s "$signed_content" | openssl dgst -binary -sha256 -hmac "$jwt_secret" | base64_url_encode)
    printf '%s' "${signed_content}.${signature}"
}

if ! command -v openssl >/dev/null 2>&1; then
    echo "Error: openssl is required but not found."
    exit 1
fi

jwt_secret="$(gen_base64 30)"

# Used in gen_token()
header='{"alg":"HS256","typ":"JWT"}'
iat=$(date +%s)
exp=$((iat + 5 * 3600 * 24 * 365)) # 5 years

# Normalizes JSON formatting so that the token matches https://www.jwt.io/ results
anon_payload="{\"role\":\"anon\",\"iss\":\"supabase\",\"iat\":$iat,\"exp\":$exp}"
service_role_payload="{\"role\":\"service_role\",\"iss\":\"supabase\",\"iat\":$iat,\"exp\":$exp}"

#echo "anon_payload=$anon_payload"
#echo "service_role_payload=$service_role_payload"

anon_key=$(gen_token "$anon_payload")
service_role_key=$(gen_token "$service_role_payload")

secret_key_base=$(gen_base64 48)
vault_enc_key=$(gen_hex 16)
pg_meta_crypto_key=$(gen_base64 24)
traefik_password=$(gen_hex 16)

# https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/basicauth/
if command -v htpasswd >/dev/null 2>&1; then
    traefik_basic_auth=$(htpasswd -nbB admin "$traefik_password" | sed -e 's/\$/\$\$/g')
else
    traefik_basic_auth=""
    echo "Warning: htpasswd not found; skipping TRAEFIK_BASIC_AUTH generation." >&2
fi


logflare_public_access_token=$(gen_base64 24)
logflare_private_access_token=$(gen_base64 24)

s3_protocol_access_key_id=$(gen_hex 16)
s3_protocol_access_key_secret=$(gen_hex 32)

echo ""
echo "JWT_SECRET=${jwt_secret}"
echo ""
#echo "Issued at: $iat"
#echo "Expire: $exp"
echo "ANON_KEY=${anon_key}"
echo "SERVICE_ROLE_KEY=${service_role_key}"
echo ""
echo "SECRET_KEY_BASE=${secret_key_base}"
echo "VAULT_ENC_KEY=${vault_enc_key}"
echo "PG_META_CRYPTO_KEY=${pg_meta_crypto_key}"
echo "TRAEFIK_PASSWORD=${traefik_password}"
echo "TRAEFIK_BASIC_AUTH=${traefik_basic_auth}"

echo "LOGFLARE_PUBLIC_ACCESS_TOKEN=${logflare_public_access_token}"
echo "LOGFLARE_PRIVATE_ACCESS_TOKEN=${logflare_private_access_token}"

echo "S3_PROTOCOL_ACCESS_KEY_ID=${s3_protocol_access_key_id}"
echo "S3_PROTOCOL_ACCESS_KEY_SECRET=${s3_protocol_access_key_secret}"
echo ""

postgres_password=$(gen_hex 16)
supabase_dashboard_password=$(gen_hex 16)
analytics_db_password=$(gen_hex 16)
hasura_graphql_admin_secret=$(gen_hex 16)

echo "POSTGRES_PASSWORD=${postgres_password}"
echo "SUPABASE_DASHBOARD_PASSWORD=${supabase_dashboard_password}"
echo "ANALYTICS_DB_PASSWORD=${analytics_db_password}"
echo "HASURA_GRAPHQL_ADMIN_SECRET=${hasura_graphql_admin_secret}"
echo ""

if [ "$1" = "--update-env" ]; then
    update_env=true
elif test -t 0; then
    printf "Update $ENV_FILE file? (y/N) "
    read -r REPLY
    case "$REPLY" in
        [Yy]) update_env=true ;;
        *) update_env=false ;;
    esac
else
    echo "Running non-interactively. Pass --update-env to write to $ENV_FILE."
    update_env=false
fi

if [ "$update_env" != "true" ]; then
    exit 0
fi

if [ ! -f "$ENV_FILE" ]; then
    echo "Error: env file not found at $ENV_FILE."
    exit 1
fi

echo "Updating $ENV_FILE..."

sed \
    -i.old \
    -e "s|^JWT_SECRET=.*$|JWT_SECRET=${jwt_secret}|" \
    -e "s|^ANON_KEY=.*$|ANON_KEY=${anon_key}|" \
    -e "s|^SERVICE_ROLE_KEY=.*$|SERVICE_ROLE_KEY=${service_role_key}|" \
    -e "s|^SECRET_KEY_BASE=.*$|SECRET_KEY_BASE=${secret_key_base}|" \
    -e "s|^VAULT_ENC_KEY=.*$|VAULT_ENC_KEY=${vault_enc_key}|" \
    -e "s|^PG_META_CRYPTO_KEY=.*$|PG_META_CRYPTO_KEY=${pg_meta_crypto_key}|" \
    -e "s|^TRAEFIK_PASSWORD=.*$|TRAEFIK_PASSWORD=${traefik_password}|" \
    -e "s|^TRAEFIK_BASIC_AUTH=.*$|TRAEFIK_BASIC_AUTH=${traefik_basic_auth}|" \
    -e "s|^LOGFLARE_PUBLIC_ACCESS_TOKEN=.*$|LOGFLARE_PUBLIC_ACCESS_TOKEN=${logflare_public_access_token}|" \
    -e "s|^LOGFLARE_PRIVATE_ACCESS_TOKEN=.*$|LOGFLARE_PRIVATE_ACCESS_TOKEN=${logflare_private_access_token}|" \
    -e "s|^S3_PROTOCOL_ACCESS_KEY_ID=.*$|S3_PROTOCOL_ACCESS_KEY_ID=${s3_protocol_access_key_id}|" \
    -e "s|^S3_PROTOCOL_ACCESS_KEY_SECRET=.*$|S3_PROTOCOL_ACCESS_KEY_SECRET=${s3_protocol_access_key_secret}|" \
    -e "s|^POSTGRES_PASSWORD=.*$|POSTGRES_PASSWORD=${postgres_password}|" \
    -e "s|^SUPABASE_DASHBOARD_PASSWORD=.*$|SUPABASE_DASHBOARD_PASSWORD=${supabase_dashboard_password}|" \
    -e "s|^ANALYTICS_DB_PASSWORD=.*$|ANALYTICS_DB_PASSWORD=${analytics_db_password}|" \
    -e "s|^HASURA_GRAPHQL_ADMIN_SECRET=.*$|HASURA_GRAPHQL_ADMIN_SECRET=${hasura_graphql_admin_secret}|" \
    "$ENV_FILE"