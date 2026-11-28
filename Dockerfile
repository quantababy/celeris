FROM node:24-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 nginx && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

ENV HOME=/home/user \
    PYTHONUNBUFFERED=1

WORKDIR /home/user/backend
COPY backend/requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt \
    && mkdir -p /home/user/backend/data/raw /home/user/backend/data/processed /home/user/backend/outputs /home/user/backend/logs \
    && chown -R user:user /home/user

COPY --chown=user:user backend/app ./app
COPY --chown=user:user backend/config ./config
COPY --chown=user:user --from=frontend-build /frontend/dist /home/user/frontend/dist
COPY --chown=user:user deploy/huggingface/nginx.conf.template /etc/nginx/nginx.conf.template

USER user
EXPOSE 7860

CMD ["sh", "-c", "mkdir -p /tmp/nginx_body /tmp/nginx_proxy /tmp/nginx_fastcgi /tmp/nginx_uwsgi /tmp/nginx_scgi && sed \"s/__PORT__/${PORT:-7860}/g\" /etc/nginx/nginx.conf.template > /tmp/nginx.conf && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 & UVICORN_PID=$!; nginx -c /tmp/nginx.conf -g 'daemon off;' & NGINX_PID=$!; trap 'kill $UVICORN_PID $NGINX_PID 2>/dev/null || true' TERM INT; while kill -0 $UVICORN_PID 2>/dev/null && kill -0 $NGINX_PID 2>/dev/null; do sleep 2; done; kill $UVICORN_PID $NGINX_PID 2>/dev/null || true; exit 1"]
