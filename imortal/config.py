"""
config.py — Configuração Central do Projeto IMORTAL
Todas as constantes configuráveis são lidas de variáveis de ambiente.
Copie .env.example para .env e ajuste os valores conforme seu ambiente.
"""
import os
import logging

# Carrega .env se python-dotenv estiver disponível (graceful fallback)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv opcional; variáveis de ambiente do sistema são suficientes

# ─── Modo de Operação ────────────────────────────────────────────────────────────
PRODUCTION_MODE: bool = os.getenv("PRODUCTION_MODE", "false").lower() == "true"

# ─── Servidor HTTP ────────────────────────────────────────────────────────────
PORT: int = int(os.getenv("PORT", os.getenv("IMORTAL_PORT", "8000")))
# Em produção: bind em 0.0.0.0 para aceitar conexões externas no container
HOST: str = os.getenv("IMORTAL_HOST", "0.0.0.0" if PRODUCTION_MODE else "127.0.0.1")

# CORS: em prod aceita qualquer origem; em dev só loopback
_default_origins = "*" if PRODUCTION_MODE else f"http://localhost:{PORT},http://127.0.0.1:{PORT}"
ALLOWED_ORIGINS: set = set(os.getenv("IMORTAL_ALLOWED_ORIGINS", _default_origins).split(","))

# Tamanho máximo do corpo de requisição HTTP (1 MB por padrão)
MAX_BODY_SIZE: int = int(os.getenv("IMORTAL_MAX_BODY_BYTES", str(1 * 1024 * 1024)))

# Máximo de requisições pesadas simultâneas (Z3 + Fuzzing)
MAX_CONCURRENT_PIPELINES: int = int(os.getenv("IMORTAL_MAX_CONCURRENT", "3"))

# ─── Motor de IA ────────────────────────────────────────────────────────────
# Google Gemini API (produção / cloud)
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

# Ollama local (desenvolvimento)
OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
DEFAULT_MODEL: str = os.getenv("IMORTAL_MODEL", "qwen2.5-coder:7b")
OLLAMA_TIMEOUT: float = float(os.getenv("OLLAMA_TIMEOUT", "4.0"))

# ─── Prova Formal Z3 ──────────────────────────────────────────────────────────
Z3_TIMEOUT_MS: int = int(os.getenv("Z3_TIMEOUT_MS", "5000"))  # 5 segundos por propriedade

# ─── Sandbox / Fuzzer ─────────────────────────────────────────────────────────
FUZZ_RUNS: int = int(os.getenv("FUZZ_RUNS", "150"))
FUZZ_LOOP_ITERATIONS: int = int(os.getenv("FUZZ_LOOP_ITERATIONS", "12"))

# ─── Saída de Arquivos ────────────────────────────────────────────────────────
OUTPUT_DIR: str = os.getenv("IMORTAL_OUTPUT_DIR", "output")

# ─── Logging ─────────────────────────────────────────────────────────────────
LOG_LEVEL: str = os.getenv("IMORTAL_LOG_LEVEL", "WARNING")
LOG_FILE: str = os.getenv("IMORTAL_LOG_FILE", "imortal.log")

def setup_logging() -> None:
    """Configura o sistema de logging global do IMORTAL."""
    level = getattr(logging, LOG_LEVEL.upper(), logging.WARNING)
    handlers: list = [logging.StreamHandler()]
    try:
        handlers.append(logging.FileHandler(LOG_FILE, encoding="utf-8"))
    except OSError:
        pass  # Se não conseguir criar o arquivo de log, usa só o terminal

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )
