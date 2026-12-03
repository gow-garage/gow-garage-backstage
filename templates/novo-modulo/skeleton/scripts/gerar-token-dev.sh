#!/usr/bin/env bash
# =============================================================================
# Gera um token JWT de DESENVOLVIMENTO (RS256) assinado com dev-keys/dev-private.pem.
# Só funciona com a API rodando em Development (docker compose / dotnet run).
# NO CLUSTER NÃO VALE — lá o token vem do login do portal.
#
# Uso:  ./scripts/gerar-token-dev.sh [login] [role] [horas]
#       ./scripts/gerar-token-dev.sh                 # login=dev role=grupo 8h
#       TOKEN=$(./scripts/gerar-token-dev.sh)
#       curl -H "Authorization: Bearer $TOKEN" http://localhost:8080/api/exemplo
#
# Também grava frontend/.env.development.local (VITE_TOKEN_DEV) para o
# "npm run dev" já entrar logado. Precisa só de bash + openssl
# (Linux, macOS ou Git Bash no Windows).
# =============================================================================
set -euo pipefail
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CHAVE="$RAIZ/dev-keys/dev-private.pem"

LOGIN="${1:-dev}"
ROLE="${2:-grupo}"
HORAS="${3:-8}"
MODULO_DO_REPO="${{ values.modulo }}"   # substituído pelo gerador

b64url() { openssl base64 -A | tr '+/' '-_' | tr -d '='; }

agora=$(date +%s)
exp=$(( agora + HORAS * 3600 ))
header='{"alg":"RS256","typ":"JWT","kid":"dev"}'
payload=$(printf '{"iss":"gow-garage","aud":"gow-garage-api","sub":"%s","name":"%s (dev)","role":"%s","grupo":"%s","iat":%d,"nbf":%d,"exp":%d}' \
  "$LOGIN" "$LOGIN" "$ROLE" "$MODULO_DO_REPO" "$agora" "$agora" "$exp")

conteudo="$(printf '%s' "$header" | b64url).$(printf '%s' "$payload" | b64url)"
assinatura=$(printf '%s' "$conteudo" | openssl dgst -sha256 -sign "$CHAVE" -binary | b64url)
TOKEN="$conteudo.$assinatura"

if [[ -d "$RAIZ/frontend" ]]; then
  echo "VITE_TOKEN_DEV=$TOKEN" > "$RAIZ/frontend/.env.development.local"
fi
echo "$TOKEN"
