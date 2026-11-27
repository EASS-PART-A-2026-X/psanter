# syntax=docker/dockerfile:1

# 1) Build the page with Node: plain HTML, CSS and JavaScript files in dist/.
FROM node:22.23-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY . .
# The browser asks the page's own server for /api/...; nginx below forwards it to
# the backend. One origin, so no CORS. Vite writes this into the JavaScript.
ARG VITE_BACKEND_URL=/api
RUN npm run build

# 2) Serve those files with nginx. This image runs nginx as a normal user (uid 101),
# never as root, so it listens on 8080 instead of 80.
FROM nginxinc/nginx-unprivileged:1.30-alpine
# At start, nginx's image fills ${BACKEND_URL} in this file from the environment.
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 8080
