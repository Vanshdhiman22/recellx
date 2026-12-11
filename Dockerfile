FROM node:24-bookworm-slim AS studio
WORKDIR /src/studio
COPY studio/package*.json ./
RUN npm ci
COPY studio/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build && npm run build:showroom
FROM python:3.13-slim-bookworm
COPY --from=studio /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements-production.txt
COPY . .
COPY --from=studio /src/studio/out studio/out
COPY --from=studio /src/studio/showroom-dist studio/showroom-dist
COPY --from=studio /src/studio/node_modules studio/node_modules
COPY --from=studio /usr/local/lib/node_modules/npm /opt/npm
RUN node /opt/npm/bin/npm-cli.js ci --prefix push-adapter && useradd --system --create-home aperture && chown -R aperture:aperture /app
USER aperture
EXPOSE 8764
CMD ["python","server.py"]

