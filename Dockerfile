# ─── Dockerfile — IMORTAL Production ─────────────────────────────────────────
# Imagem base: Python 3.11 slim (menor tamanho, sem extras desnecessários)
FROM python:3.11-slim

# Metadados de autoria
LABEL maintainer="Rafael Hop3 <https://github.com/RafaHop3>"
LABEL description="IMORTAL — AI Formal Verification Toolchain for Embedded Systems"
LABEL license="Apache-2.0"

# Instala avr-gcc e dependências do sistema
# avr-gcc: compilador para ATMega328P / Arduino
# binutils-avr: objcopy, objdump etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc-avr \
    binutils-avr \
    avr-libc \
    && rm -rf /var/lib/apt/lists/*

# Diretório de trabalho dentro do container
WORKDIR /app

# Copia e instala dependências Python primeiro (melhor cache de layers)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia todo o código-fonte
COPY . .

# Cria o diretório de saída para os HEX gerados
RUN mkdir -p output

# Variáveis de ambiente padrão para produção
# Serão sobrescritas pelas variáveis do Render/Railway em runtime
ENV PRODUCTION_MODE=true
ENV IMORTAL_LOG_LEVEL=INFO
ENV IMORTAL_HOST=0.0.0.0
# PORT é injetado automaticamente pelo Render (sempre 10000 ou similar)
# GEMINI_API_KEY deve ser definida no painel do Render — NÃO no Dockerfile

# Expõe a porta padrão (o Render usa a variável PORT automaticamente)
EXPOSE 8000

# Healthcheck para o Render saber que o container está saudável
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:${PORT:-8000}/api/default')" || exit 1

# Comando de inicialização
CMD ["python", "main.py"]
