# La misma versión que en .nvmrc
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ARG VITE_API_URL=/api
ARG VITE_GOOGLE_CLIENT_ID=
ARG VITE_CLASSIC_URL=
ENV VITE_API_URL=$VITE_API_URL VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID VITE_CLASSIC_URL=$VITE_CLASSIC_URL
RUN npm test && npm run build

FROM nginx:alpine
# Dirección del backend dentro de la red de Docker
ENV BACKEND=piar_backend:8000
# La imagen de nginx sustituye ${BACKEND} al arrancar
ENV NGINX_ENVSUBST_FILTER=^BACKEND$
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO /dev/null http://127.0.0.1/ || exit 1
