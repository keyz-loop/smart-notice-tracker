FROM node:22-alpine AS builder
WORKDIR /app
ARG VITE_API_BASE_URL=http://localhost:8000/api/v1
ARG VITE_ANDROID_APK_URL=
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
ENV VITE_ANDROID_APK_URL=$VITE_ANDROID_APK_URL
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=builder /app/dist /usr/share/nginx/html
RUN printf 'server { listen 80; location / { root /usr/share/nginx/html; try_files $uri /index.html; } }\n' > /etc/nginx/conf.d/default.conf
EXPOSE 80
