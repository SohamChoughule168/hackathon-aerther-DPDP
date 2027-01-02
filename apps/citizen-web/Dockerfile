FROM node:22-alpine AS builder
WORKDIR /app
COPY apps/citizen-web/package.json apps/citizen-web/package-lock.json ./apps/citizen-web/
COPY packages/shared-types ./packages/shared-types
WORKDIR /app/apps/citizen-web
RUN npm ci
COPY apps/citizen-web .
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-alpine
WORKDIR /app/apps/citizen-web
COPY --from=builder /app/apps/citizen-web/.next ./.next
COPY --from=builder /app/apps/citizen-web/node_modules ./node_modules
COPY --from=builder /app/apps/citizen-web/package.json ./package.json
COPY --from=builder /app/apps/citizen-web/next.config.ts ./next.config.ts
EXPOSE 3000
CMD ["npm", "run", "start"]
