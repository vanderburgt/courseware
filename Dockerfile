# Course site: builds dist/ from courses/*/workshops/*/site and serves it with nginx on port 80.
FROM python:3.12-alpine AS build
WORKDIR /src
COPY . .
RUN python3 scripts/build_site.py --out /dist

FROM nginx:stable-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY deploy/headers.conf deploy/gate.conf /etc/nginx/snippets/
COPY deploy/toegang.html /usr/share/nginx/gate/toegang.html
# Writes the access key from SITE_KEY at every start (see the script).
COPY deploy/40-site-key.sh /docker-entrypoint.d/40-site-key.sh
RUN chmod 755 /docker-entrypoint.d/40-site-key.sh
COPY --from=build /dist /usr/share/nginx/html
EXPOSE 80
