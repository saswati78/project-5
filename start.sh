#!/bin/sh
# Starts the Node.js hint service in the background, then the .NET API in the foreground.
# The API listens on 0.0.0.0:$PORT (Render sets PORT; 10000 when it is not set).
set -eu

export HINT_PORT=5056
export HINT_MODE=success
export HINT_URL=http://127.0.0.1:5056
export STORE="${STORE:-sqlite}"
export GAME_DB="${GAME_DB:-/data/game.db}"

# The SQLite folder must exist before the API opens the file.
mkdir -p "$(dirname "$GAME_DB")"

# Apply the schema migration before serving (idempotent; on a new database it creates the Sessions table).
# Render has no init container, so the migration runs here. The API exits non-zero if it cannot migrate.
dotnet /app/Api.dll --migrate

node /app/hint/server.mjs &

exec dotnet /app/Api.dll --urls "http://0.0.0.0:${PORT:-10000}"
