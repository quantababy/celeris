FROM node:24-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
CMD ["/bin/sh", "-c", "if [ -z \"${NGINX_RESOLVER:-}\" ]; then NGINX_RESOLVER=$(awk '/^nameserver/{if ($2 ~ /:/) print \"[\"$2\"]\"; else print $2; exit}' /etc/resolv.conf); fi; export PORT=\"${PORT:-80}\" BACKEND_ORIGIN=\"${BACKEND_ORIGIN:-http://backend:8000}\" NGINX_RESOLVER; envsubst '${PORT} ${BACKEND_ORIGIN} ${NGINX_RESOLVER}' < /etc/nginx/default.conf.template > /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'"]
