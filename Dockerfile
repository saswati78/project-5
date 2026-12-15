# Haunted Mansion Mystery: one Render Web Service = .NET 10 API + Node.js hint service.
# Build context: this folder (projects/p5/source). Render: Root Directory = projects/p5/source, Runtime = Docker.
# Nothing here depends on a pre-existing publish/ folder: dotnet publish runs inside the build stage.

# ---- build stage: restore and publish the API (Api.csproj references Rules.csproj)
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY Api/ Api/
COPY Rules/ Rules/
RUN dotnet publish Api/Api.csproj -c Release -o /out

# ---- runtime stage: ASP.NET Core 10 runtime + Node.js 22 (copied from the official Node image)
FROM mcr.microsoft.com/dotnet/aspnet:10.0.2
COPY --from=node:22.23.2-bookworm-slim /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY --from=build /out/ ./
COPY hint-server/server.mjs ./hint/server.mjs
COPY start.sh ./start.sh

# Persistent storage path. On Render, mount a disk at /data (or set GAME_DB to the disk's mount path).
RUN mkdir -p /data && chown $APP_UID:$APP_UID /data && chmod +x /app/start.sh

ENV STORE=sqlite \
    GAME_DB=/data/game.db \
    HINT_URL=http://127.0.0.1:5056 \
    HINT_MODE=success
EXPOSE 10000
USER $APP_UID
ENTRYPOINT ["/app/start.sh"]
