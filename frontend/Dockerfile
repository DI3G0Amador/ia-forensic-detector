# Usar a versão LTS do Node
FROM node:20-slim

# Definir o diretório de trabalho ANTES de rodar os comandos
WORKDIR /app

# Instalar pnpm
RUN corepack enable && corepack prepare pnpm@latest --activate

# Copiar arquivos de dependências
COPY package.json pnpm-lock.yaml* ./

# Instalar dependências
RUN pnpm install

# Copiar o restante do código
COPY . .

# Expõe a porta padrão do Vite em modo dev
EXPOSE 5173

# Comando padrão
CMD ["pnpm", "dev", "--host", "0.0.0.0"]