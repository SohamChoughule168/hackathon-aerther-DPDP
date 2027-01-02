FROM node:22-alpine AS builder
WORKDIR /app/apps/admin-web
COPY apps/admin-web/package.json apps/admin-web/package-lock.json ./
RUN npm ci
COPY apps/admin-web .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine
WORKDIR /app/apps/admin-web
COPY --from=builder /app/apps/admin-web/.next ./.next
COPY --from=builder /app/apps/admin-web/node_modules ./node_modules
COPY --from=builder /app/apps/admin-web/package.json ./package.json
COPY --from=builder /app/apps/admin-web/next.config.ts ./next.config.ts
EXPOSE 3001
CMD ["npm", "run", "start"]
