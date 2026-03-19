# Usar uma imagem leve do Python
FROM python:3.11-slim

# Evitar que o Python gere arquivos .pyc e que os logs fiquem em buffer
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Instalar dependências de sistema para processamento de imagem e compilação matemática
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

# Atualizar o pip e instalar as ferramentas de compilação
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# A MÁGICA FINAL: Obriga o pip a procurar versões CPU-only para QUALQUER dependência que pedir o PyTorch
RUN pip install --no-cache-dir -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu

# Copia o código da aplicação
COPY . .

# Expõe a porta do FastAPI
EXPOSE 8000

# O comando padrão será sobrescrito pelo docker-compose.yml em desenvolvimento
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]