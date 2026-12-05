#!/bin/sh
# Aggiorna noteboard sulla Pi: scarica da GitHub e ricostruisce i container.
set -e
cd "$(dirname "$0")/.."
git pull --ff-only
docker compose up -d --build
docker compose ps
