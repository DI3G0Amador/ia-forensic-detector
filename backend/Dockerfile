# Usar uma imagem leve do Python
FROM python:3.11-slim

# Evitar que o Python gere arquivos .pyc e que os logs fiquem em buffer
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

# Instalar dependências de sistema necessárias para processamento de imagem (OpenCV/Pillow podem precisar)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Instalar dependências do Python
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# O código é montado via volume no docker-compose para desenvolvimento,
# mas copiamos aqui para garantir que o container funcione de forma independente.
COPY backend/ .

# Expõe a porta do FastAPI
EXPOSE 8000

# O comando padrão será sobrescrito pelo docker-compose.yml em desenvolvimento
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
