# syntax=docker/dockerfile:1

FROM nginx:1.27.5-alpine

COPY nginx.conf /etc/nginx/nginx.conf
COPY index.html styles.css app.js /usr/share/nginx/html/

RUN mkdir -p /tmp/client_temp /tmp/proxy_temp /tmp/fastcgi_temp /tmp/uwsgi_temp /tmp/scgi_temp \
    && chown -R nginx:nginx /tmp /usr/share/nginx/html /etc/nginx/nginx.conf

USER nginx
EXPOSE 8080
ENTRYPOINT ["nginx", "-g", "daemon off;"]

LABEL org.opencontainers.image.title="marketing-crew-frontend"
LABEL org.opencontainers.image.source="https://local/marketing-crew"
