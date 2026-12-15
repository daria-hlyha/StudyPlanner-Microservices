
# Stage 1: Build React application
FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS build

WORKDIR /app

COPY package.json package-lock.json ./

RUN npm ci

COPY . .

ARG VITE_RABBITMQ_SYNC_ENABLED=true
ENV VITE_RABBITMQ_SYNC_ENABLED=${VITE_RABBITMQ_SYNC_ENABLED}

RUN npm run build


# Stage 2: Serve React application
FROM nginx:alpine@sha256:15306c4d74667b1bc983f3683fd35331b2eceb1325c860df6905b568b3a0ebbb AS runtime

# Automatically detect DNS resolvers
ENV NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1

# Substitute only the DNS environment variable
ENV NGINX_ENVSUBST_FILTER=^NGINX_LOCAL_RESOLVERS$

# Generate Nginx configuration from template
COPY nginx.conf /etc/nginx/templates/default.conf.template

COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
