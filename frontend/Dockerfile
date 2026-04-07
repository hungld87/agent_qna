FROM node:20-alpine AS build
WORKDIR /app
ARG GOOGLE_CLIENT_ID
ARG GOOGLE_PROJECT_ID
ARG GOOGLE_API_KEY
ARG GOOGLE_DRIVE_SCOPE
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN : > .env.production.local \
	&& if [ -n "$GOOGLE_CLIENT_ID" ]; then echo "VITE_GOOGLE_CLIENT_ID=$GOOGLE_CLIENT_ID" >> .env.production.local; fi \
	&& if [ -n "$GOOGLE_PROJECT_ID" ]; then echo "VITE_GOOGLE_PROJECT_ID=$GOOGLE_PROJECT_ID" >> .env.production.local; fi \
	&& if [ -n "$GOOGLE_API_KEY" ]; then echo "VITE_GOOGLE_API_KEY=$GOOGLE_API_KEY" >> .env.production.local; fi \
	&& if [ -n "$GOOGLE_DRIVE_SCOPE" ]; then echo "VITE_GOOGLE_DRIVE_SCOPE=$GOOGLE_DRIVE_SCOPE" >> .env.production.local; fi \
	&& npm run build

FROM nginx:1.27-alpine
COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
