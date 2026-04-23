FROM node:22-alpine

WORKDIR /app

ARG VITE_API_URL=http://localhost:8000/api
ENV VITE_API_URL=${VITE_API_URL}

COPY package.json tsconfig.json vite.config.ts index.html ./
COPY src ./src
COPY public ./public

RUN npm install
RUN npm run build

EXPOSE 4173

CMD ["npm", "run", "preview", "--", "--port", "4173"]
