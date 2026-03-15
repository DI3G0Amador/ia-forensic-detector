# Usar a versão LTS do Node
FROM node:20-slim

# Instalar pnpm
RUN corepack enable && corepack prepare pnpm@latest --activate

WORKDIR /app

# Copiar arquivos de dependências
COPY package.json pnpm-lock.yaml* ./

# Instalar dependências
RUN pnpm install

# Copiar o restante do código
COPY . .

# Expõe a porta padrão do Vite em modo dev
EXPOSE 5173

# O comando padrão para dev será sobrescrito se necessário no docker-compose
CMD ["pnpm", "dev", "--host", "0.0.0.0"]
