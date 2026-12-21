# Dockerfile - the frontend: static files served by nginx (P2 exercise 6).
FROM nginx:1.29-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html style.css app.js /usr/share/nginx/html/
