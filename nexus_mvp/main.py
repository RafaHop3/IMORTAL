# main.py  —  Orbe Nexus CLI (MVP)
# Pipeline: [ Input Humano ] > Parser (Ollama) > Engine (JSON) > Executor
import sys
import json
import ollama
from actions.system import sys_monitor, log_audit
from actions.network import net_check

# Modelo disponivel localmente (equivalente ao qwen2.5:1.5b do RDP)
MODEL = "qwen2.5-coder:1.5b"


def ask_llm(user_intent):
    """Forca o modelo local a traduzir texto em JSON estrito."""
    system_prompt = (
        "You are an interface compiler. Translate human intent into a structured JSON command.\n"
        "Allowed actions:\n"
        "1. For hardware/infrastructure health: {\"action\": \"sys_monitor\"}\n"
        "2. For analyzing log files: {\"action\": \"log_audit\", \"file\": \"filename.log\"}\n"
        "3. For checking if a domain/site is online: {\"action\": \"net_check\", \"host\": \"domain.com\"}\n"
        "Output ONLY the raw JSON block. No explanations, no markdown formatting."
    )

    response = ollama.generate(
        model=MODEL,
        prompt=f"{system_prompt}\nInput: {user_intent}\nOutput:",
        options={"temperature": 0.0}
    )
    return response["response"].strip()


def _extract_json(text):
    """Remove fences de markdown e extrai o primeiro objeto JSON da string."""
    text = text.strip()
    # Remove fences ```json ... ``` ou ``` ... ```
    if "```" in text:
        lines = text.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        text = "\n".join(lines).strip()
    # Localiza o primeiro { e o ultimo } para isolar o objeto JSON
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start:end + 1]
    return text


def main():
    if len(sys.argv) < 2:
        print("[-] Erro: Forneca uma instrucao em linguagem natural.")
        print(f"Exemplo: python main.py 'Cheque se o site google.com esta vivo'")
        sys.exit(1)

    user_intent = sys.argv[1]

    # 1. Fase de Parse
    print(f"[*] Processando: \"{user_intent}\"")
    print(f"[*] Modelo: {MODEL} | temperatura: 0.0")
    raw_json = ask_llm(user_intent)

    # 2. Fase de Validacao do Pipeline
    # Extrai JSON mesmo que o modelo adicione fences de markdown (ex: ```json ... ```)
    clean_json = _extract_json(raw_json)
    try:
        command = json.loads(clean_json)
    except Exception:
        print(f"[-] Erro Critico: O LLM quebrou o protocolo de saida.")
        print(f"    Retorno bruto: {raw_json}")
        sys.exit(1)

    action = command.get("action")
    print(f"[*] Intencao Traduzida: [Action: {action}]")

    # 3. Mapeamento Seguro de Execucao
    if action == "sys_monitor":
        output = sys_monitor()

    elif action == "log_audit":
        output = log_audit(command.get("file", "auth.log"))

    elif action == "net_check":
        output = net_check(command.get("host"))

    else:
        output = {
            "status": "REJECTED",
            "reason": "Acao desconhecida ou nao mapeada na Engine."
        }

    # 4. Output Final Estruturado
    print(json.dumps(output, indent=4, ensure_ascii=False))


if __name__ == "__main__":
    main()
