# Course site: builds dist/ from courses/*/workshops/*/site and serves it with nginx on port 80.
FROM python:3.12-alpine AS build
WORKDIR /src
COPY . .
RUN python3 scripts/build_site.py --out /dist

FROM nginx:stable-alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /dist /usr/share/nginx/html
EXPOSE 80
