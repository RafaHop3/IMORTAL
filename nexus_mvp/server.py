# server.py  —  Orbe Nexus Dashboard API
# Expõe o pipeline CLI como uma API REST para o dashboard web
import sys
import io
import os
import json
import time
import logging
import threading
from typing import TypedDict, List, Any
from flask import Flask, request, jsonify
from flask_cors import CORS

logger = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# Força UTF-8
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Importa o pipeline do Nexus
sys.path.insert(0, '.')
from main import ask_llm, _extract_json, ACTION_REGISTRY
from actions.system import sys_monitor, log_audit
from actions.network import net_check

app = Flask(__name__)
# CORS restrito ao loopback apenas
CORS(app, origins=["http://localhost:5000", "http://127.0.0.1:5000"])

# ─── Rate Limiting ────────────────────────────────────────────────────────────
# Limita requisições pesadas (LLM + sistema) para evitar DoS por abuso de API
_nexus_semaphore = threading.Semaphore(int(os.environ.get("NEXUS_MAX_CONCURRENT", "3")))

# ─── Configuração de ações válidas ───────────────────────────────────────────
VALID_ACTIONS = {"sys_monitor", "log_audit", "net_check"}

# ─── TypedDicts para tipagem estrita ──────────────────────────────────────────

class DetailItem(TypedDict):
    label: str
    value: str
    icon: str
    tip: str

class HumanizedResult(TypedDict):
    action: str
    emoji: str
    summary: str
    color: str
    details: List[DetailItem]
    raw: dict

def humanize_result(action: str, payload: dict, result: dict) -> dict:
    """Converte o JSON técnico em uma resposta amigável e empática."""

    status = result.get("status", "")

    if action == "sys_monitor":
        cpu = result.get("cpu_load", "?")
        disk = result.get("disk_usage", "?")

        cpu_num = float(cpu.replace("%","")) if "%" in cpu else 0
        disk_num = float(disk.replace("%","")) if "%" in disk else 0

        if cpu_num < 40 and disk_num < 70:
            mood = "excelente"
            emoji = "😊"
            summary = f"Sua máquina está ótima! Tudo funcionando tranquilamente."
            color = "green"
        elif cpu_num < 75 and disk_num < 85:
            mood = "normal"
            emoji = "🙂"
            summary = f"Está funcionando bem, sem nenhum problema grave."
            color = "blue"
        else:
            mood = "sobrecarregada"
            emoji = "😓"
            summary = f"Sua máquina está um pouco cansada agora. Pode valer fechar alguns programas."
            color = "orange"

        details = [
            {"label": "Processador (CPU)", "value": cpu, "icon": "⚡",
             "tip": _cpu_tip(cpu_num)},
            {"label": "Espaço no disco", "value": disk, "icon": "💾",
             "tip": _disk_tip(disk_num)},
        ]

        return {
            "action": action,
            "emoji": emoji,
            "summary": summary,
            "color": color,
            "details": details,
            "raw": result
        }

    elif action == "log_audit":
        file = result.get("file", "arquivo")
        count = result.get("anomalies_found", 0)
        sample = result.get("sample", [])

        if status == "ERROR":
            return {
                "action": action,
                "emoji": "🔍",
                "summary": f"Não consegui encontrar o arquivo '{file}'. Ele precisa estar na pasta do Nexus.",
                "color": "orange",
                "details": [],
                "raw": result
            }

        if count == 0:
            emoji = "✅"
            summary = f"Passei o arquivo '{file}' com um pente-fino e não encontrei nada suspeito. Está limpo!"
            color = "green"
        elif count <= 5:
            emoji = "⚠️"
            summary = f"Encontrei {count} coisas que merecem atenção no arquivo '{file}'. Nada urgente, mas vale dar uma olhada."
            color = "yellow"
        else:
            emoji = "🚨"
            summary = f"Ops! Encontrei {count} ocorrências suspeitas no arquivo '{file}'. Recomendo checar com calma."
            color = "red"

        friendly_sample = [_friendly_log_line(l) for l in sample]

        details = [
            {"label": "Arquivo analisado", "value": file, "icon": "📄", "tip": ""},
            {"label": "Ocorrências suspeitas", "value": str(count), "icon": "🔎", "tip": ""},
        ]

        return {
            "action": action,
            "emoji": emoji,
            "summary": summary,
            "color": color,
            "details": details,
            "log_sample": friendly_sample,
            "raw": result
        }

    elif action == "net_check":
        url = result.get("url", payload.get("host", "site"))
        http_code = result.get("http_code")
        status_val = result.get("status", "")
        reason = result.get("reason", "")

        if status_val == "SUCCESS" and http_code:
            if http_code < 300:
                emoji = "🟢"
                summary = f"O site está online e respondendo perfeitamente! Código de resposta: {http_code} (tudo certo)."
                color = "green"
            elif http_code < 400:
                emoji = "🟡"
                summary = f"O site está online, mas me redirecionou para outro endereço. Isso é normal às vezes."
                color = "yellow"
            elif http_code < 500:
                emoji = "🟠"
                summary = f"O site está online, mas parece ter um problema de acesso (código {http_code}). Pode ser que a página não exista."
                color = "orange"
            else:
                emoji = "🔴"
                summary = f"O site está com problemas internos (código {http_code}). É um problema do lado deles, não seu."
                color = "red"
        else:
            emoji = "❌"
            summary = f"Não consegui me conectar ao site. Pode estar fora do ar ou seu computador pode estar sem internet."
            color = "red"

        details = [
            {"label": "Endereço verificado", "value": url, "icon": "🌐", "tip": ""},
            {"label": "Resposta recebida", "value": f"HTTP {http_code}" if http_code else "Sem resposta", "icon": "📡", "tip": ""},
        ]

        return {
            "action": action,
            "emoji": emoji,
            "summary": summary,
            "color": color,
            "details": details,
            "raw": result
        }

    # Fallback genérico
    return {
        "action": action,
        "emoji": "🤖",
        "summary": "Executei o comando, mas não sei bem como explicar o resultado ainda.",
        "color": "blue",
        "details": [],
        "raw": result
    }


def _cpu_tip(pct: float) -> str:
    if pct < 30: return "Processador bem descansado."
    if pct < 60: return "Uso normal para o dia a dia."
    if pct < 85: return "Um pouco ocupado, mas ok."
    return "Muito ocupado! Feche programas que não está usando."

def _disk_tip(pct: float) -> str:
    if pct < 50: return "Bastante espaço disponível."
    if pct < 75: return "Espaço suficiente, mas fique de olho."
    if pct < 90: return "Começando a ficar cheio. Considere limpar arquivos."
    return "Disco quase cheio! Libere espaço urgente."

def _friendly_log_line(line: str) -> str:
    """Transforma uma linha técnica de log em algo legível."""
    line_lower = line.lower()
    if "failed password" in line_lower:
        return f"🔐 Tentativa de acesso com senha errada detectada"
    if "invalid user" in line_lower:
        return f"👤 Alguém tentou entrar com um usuário que não existe"
    if "authentication failure" in line_lower:
        return f"🚫 Falha de autenticação registrada"
    if "permission denied" in line_lower:
        return f"🔒 Acesso negado a algum recurso do sistema"
    if "failed" in line_lower:
        return f"⚠️ Uma operação falhou no sistema"
    if "error" in line_lower:
        return f"❗ Erro registrado no sistema"
    if "out of memory" in line_lower:
        return f"💥 Sistema ficou sem memória e precisou encerrar um programa"
    if "segfault" in line_lower or "panic" in line_lower:
        return f"💀 Erro crítico no sistema operacional"
    return f"⚠️ {line[:80]}{'...' if len(line) > 80 else ''}"


# ─── Histórico em memória (sem banco de dados) ───────────────────────────────
history: List[dict] = []
history_lock = threading.Lock()

# ─── Rotas da API ─────────────────────────────────────────────────────────────

@app.route("/api/query", methods=["POST"])
def query():
    """Recebe uma intenção em linguagem natural e retorna resultado amigável."""
    data = request.get_json(silent=True) or {}
    user_input = (data.get("input") or "").strip()

    if not user_input:
        return jsonify({"error": "Nenhum texto recebido."}), 400

    # Rate limiting: recusa se muitas operações pesadas já em andamento
    if not _nexus_semaphore.acquire(blocking=False):
        logger.warning("Rate limit do Nexus atingido para /api/query")
        return jsonify({
            "emoji": "⏳",
            "summary": "O servidor está muito ocupado agora. Aguarde alguns segundos e tente novamente.",
            "color": "orange",
            "details": [],
        }), 429

    start_time = time.time()

    try:
        # 1. Parser (Ollama)
        try:
            raw_json = ask_llm(user_input)
        except Exception as e:
            logger.error("Falha ao chamar LLM: %s", e)
            return jsonify({
                "emoji": "😵",
                "summary": "Não consegui me conectar ao motor de inteligência. Verifique se o Ollama está rodando.",
                "color": "red",
                "details": [],
                "error": str(e)
            }), 503

        # 2. Validação
        clean = _extract_json(raw_json)
        try:
            payload = json.loads(clean)
        except Exception:
            return jsonify({
                "emoji": "😕",
                "summary": "Não entendi bem o que você quis dizer. Pode tentar explicar de outro jeito?",
                "color": "orange",
                "details": [],
                "raw_llm": raw_json
            }), 422

        action = payload.get("action", "")
        if action not in VALID_ACTIONS:
            return jsonify({
                "emoji": "🤷",
                "summary": f"Entendi que você quer fazer '{action}', mas ainda não sei fazer isso. As coisas que sei fazer: ver saúde da máquina, checar sites e analisar logs.",
                "color": "yellow",
                "details": [],
            }), 422

        # 3. Executor
        result: dict = {}
        try:
            if action == "sys_monitor":
                result = sys_monitor()
            elif action == "log_audit":
                result = log_audit(payload.get("file", "auth.log"))
            elif action == "net_check":
                result = net_check(payload.get("host", ""))
        except Exception as e:
            logger.error("Erro na execução da ação '%s': %s", action, e)
            return jsonify({
                "emoji": "💥",
                "summary": "Algo deu errado na execução. Mas não se preocupe, sua máquina está bem.",
                "color": "red",
                "details": [],
                "error": str(e)
            }), 500

        elapsed = round((time.time() - start_time) * 1000)

        # 4. Humanização
        friendly = humanize_result(action, payload, result)
        friendly["elapsed_ms"] = elapsed
        friendly["user_input"] = user_input

        # Salva no histórico
        with history_lock:
            history.insert(0, {
                "input": user_input,
                "action": action,
                "emoji": friendly["emoji"],
                "summary": friendly["summary"],
                "color": friendly["color"],
                "elapsed_ms": elapsed,
                "timestamp": time.strftime("%H:%M")
            })
            if len(history) > 20:
                history.pop()

        return jsonify(friendly)

    finally:
        # Garante liberação do semáforo em TODOS os caminhos (erro ou sucesso)
        _nexus_semaphore.release()


@app.route("/api/history", methods=["GET"])
def get_history():
    with history_lock:
        return jsonify(history)


@app.route("/api/status", methods=["GET"])
def status():
    """Verifica se o servidor e o Ollama estão respondendo."""
    try:
        import ollama
        models = ollama.list()
        ollama_ok = True
        model_count = len(models.get("models", []))
    except Exception:
        ollama_ok = False
        model_count = 0

    return jsonify({
        "server": "online",
        "ollama": "online" if ollama_ok else "offline",
        "models_available": model_count
    })


if __name__ == "__main__":
    host = os.environ.get("NEXUS_HOST", "127.0.0.1")  # Apenas loopback por padrão
    port = int(os.environ.get("NEXUS_PORT", "5000"))
    print(f"\n  [NEXUS] Servidor iniciando em http://{host}:{port}")
    print("  [NEXUS] Abra o dashboard.html no seu navegador\n")
    app.run(host=host, port=port, debug=False)
