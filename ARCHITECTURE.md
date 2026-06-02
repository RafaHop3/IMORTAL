# Arquitetura Técnica — Projeto IMORTAL

> **Documento de Referência de Arquitetura**  
> Copyright © 2026 Rafael Hop3 — Apache License 2.0  
> Este documento serve como registro oficial da arquitetura original do sistema.

---

## 1. Visão Geral

O IMORTAL é um **compilador de múltiplos estágios** que substitui o frontend léxico/sintático tradicional por um **modelo de linguagem (LLM)**, mantendo todas as etapas restantes do pipeline com rigor de engenharia de software crítico.

### Analogia com Compiladores Clássicos

| Fase Clássica | Equivalente IMORTAL |
|---------------|---------------------|
| Lexer + Parser | LLM (Ollama) |
| AST | IR (Intermediate Representation) em JSON |
| Análise Semântica | Validação Estrutural (`ir.py`) |
| Otimização / Análise Estática | Prova Formal Z3 (`prover.py`) |
| Teste de Unidade | Sandbox Fuzzing (`sandbox.py`) |
| Code Generation | Compiler (`compiler.py`) → C++ → HEX |
| Review Humano | HITL — Human-in-the-Loop |

---

## 2. Representação Intermediária (IR)

### 2.1 Schema

A IR é um JSON estritamente validado com os seguintes campos obrigatórios:

```json
{
  "project": "string — nome do projeto",
  "target": "atmega328p | attiny85 | arduino_uno",
  "clock_hz": 16000000,
  "declarations": [
    {
      "name": "LED_PIN",
      "type": "const_int | int | bool | float | array",
      "initial_value": 13,
      "value": 13
    }
  ],
  "setup": [ "<instruções de inicialização>" ],
  "loop": [ "<instruções do loop principal>" ],
  "assertions": [
    { "type": "bounds | no_div_zero | ...", "variable": "x", "min": 0, "max": 255 }
  ]
}
```

### 2.2 Conjunto de Operações (VALID_OPS)

```
pin_mode, digital_write, digital_read, analog_read, analog_write,
delay_ms, assign, if, while, for, serial_print, serial_begin,
array_write, array_read, div, mod, add, sub, mul,
sensor_read, pwm_write
```

### 2.3 Limites por Target

| Target | Pinos Digitais | Pinos Analógicos | RAM | Flash |
|--------|---------------|-----------------|-----|-------|
| ATMega328P | 0–13 | A0–A5 | 2KB | 32KB |
| ATtiny85 | 0–5 | A0–A3 | 512B | 8KB |
| Arduino Uno | 0–13 | A0–A5 | 2KB | 32KB |

---

## 3. Prova Formal Z3

### 3.1 Técnica: SSA (Static Single Assignment)

Cada atribuição a uma variável cria uma nova versão SSA:

```
x = 0        →  x₀ = 0
x = x + 1   →  x₁ = x₀ + 1
x = x * 2   →  x₂ = x₁ * 2
```

Isso permite ao Z3 raciocinar sobre o estado exato de cada variável em cada ponto do programa.

### 3.2 Propriedades Verificadas

Para cada IR, o Z3 prova matematicamente:

1. **Pinos válidos** — `∀ pin_op: 0 ≤ pin ≤ MAX_PIN`
2. **Sem divisão por zero** — `∀ div_op: divisor ≠ 0`
3. **Sem overflow de variável** — `∀ var: MIN_INT ≤ var ≤ MAX_INT`
4. **Delay seguro** — `∀ delay: delay ≤ WATCHDOG_TIMEOUT`
5. **Bounds de array** — `∀ arr_op: 0 ≤ index < array.size`
6. **Bounds de assertions explícitas** — `∀ assertion: min ≤ var ≤ max`
7. **Modos de pino válidos** — `∀ pin_mode: mode ∈ {INPUT, OUTPUT, INPUT_PULLUP}`

### 3.3 Timeout e Resultado Unknown

O solver tem timeout configurável (`Z3_TIMEOUT_MS`, padrão 5000ms).  
Resultado `unknown` (timeout ou indecidível) é reportado como aviso, não como aprovação.

---

## 4. Sandbox Fuzzer

### 4.1 Emulador de Hardware

O `StateEmulator` mantém estado completo do microcontrolador virtual:

```python
state = {
    "variables": {...},      # Variáveis declaradas
    "pins": {i: 0 for i in range(14)},  # GPIO
    "analog_pins": {...},    # ADC simulado
    "virtual_time_ms": 0,    # Relógio virtual
    "cycles": 0,             # Contador de ciclos
    "serial_buffer": [],     # Saída serial
    "memory": bytearray(2048),  # RAM virtual
}
```

### 4.2 Estratégia de Fuzzing

```
Para cada run (1..150):
  1. Gera valores aleatórios para todos os analog_read
  2. Injeta ruído gaussiano nos pinos analógicos
  3. Executa o loop por N iterações
  4. Verifica: sem exceções, sem overflow, sem loop infinito
  5. Registra crashes com seed aleatória para reprodução
```

### 4.3 Salvaguarda de Ciclos

O `while` no emulador verifica `cycles > max_cycles` **antes de cada iteração**, garantindo detecção de loops infinitos mesmo sem `run_instruction()` no corpo.

---

## 5. Servidor HTTP

### 5.1 Endpoints

| Método | Path | Descrição | Rate Limited |
|--------|------|-----------|-------------|
| GET | `/` | Dashboard Web | ❌ |
| GET | `/api/default` | IR padrão | ❌ |
| POST | `/api/generate` | Gerar IR via IA | ✅ |
| POST | `/api/verify` | Prova Z3 | ✅ |
| POST | `/api/fuzz` | Sandbox Fuzzing | ✅ |
| POST | `/api/compile` | Compilar para HEX | ✅ |

### 5.2 Loop asyncio Dedicado

```python
_async_loop = asyncio.new_event_loop()
_async_thread = threading.Thread(target=_async_loop.run_forever, daemon=True)
_async_thread.start()

def _run_async(coro):
    future = asyncio.run_coroutine_threadsafe(coro, _async_loop)
    return future.result(timeout=30)
```

Resolve o bug de `asyncio.run()` em contexto multi-thread (Python 3.10+).

---

## 6. Fluxo de Dados Completo

```
Input: "piscar LED 13 a cada 500ms"
    │
    ├─ [ai.py] POST /api/ollama → IR JSON
    │          Timeout: 4s | Fallback: mock IR
    │
    ├─ [ir.py] validate_ir(ir_dict)
    │          Checa: campos obrigatórios, target, pinos, ops
    │
    ├─ [prover.py] FormalVerifier(ir_dict).verify()
    │              SSA + Z3.check() por propriedade | Timeout: 5s
    │
    ├─ [sandbox.py] SandboxFuzzer(ir_dict).fuzz(150, 12)
    │               StateEmulator × 150 | Ciclos máx: 10000
    │
    ├─ [cli.py] Prompt HITL → Aprovação do Operador
    │
    └─ [compiler.py] CodeCompiler(ir_dict)
                     .to_cpp() → C++
                     .compile() → avr-gcc → Intel HEX
                     Sanitização: re.sub(r'[^\w\-]', '_', name)[:64]
                     Output: output/{safe_name}.hex
```

---

## 7. Decisões de Design

### Por que IR em JSON?

- Serializável (API REST, logs, replay)
- Validável com schema (sem AST customizado)
- Legível por humanos (auditoria)
- Extensível sem quebrar compatibilidade

### Por que Z3 antes do Fuzzing?

Z3 é determinístico e cobre 100% dos casos para as propriedades definidas.  
Fuzzing é probabilístico mas cobre comportamentos em runtime.  
Juntos são complementares: Z3 prova o invariante, Fuzzing verifica o comportamento.

### Por que HITL?

Sistemas embarcados são hardware físico. Uma decisão errada não pode ser desfeita com `Ctrl+Z`. A aprovação humana é a última linha de defesa.

---

## 8. Limitações Conhecidas

| Limitação | Workaround |
|-----------|-----------|
| Z3 não prova loops com invariantes complexos | Unrolling manual até `max_cycles` |
| Fuzzer não simula interrupções AVR | Planejado para v2 |
| IR não suporta ponteiros/referências | Intencional — simplifica a prova |
| Ollama requer GPU/CPU dedicada | Mock automático sem degradação |

---

## 9. Registro de Autoria Original

| Elemento | Data de Criação | Autor |
|----------|----------------|-------|
| Arquitetura de tripla verificação | 2026-06 | Rafael Hop3 |
| IR customizada para AVR | 2026-06 | Rafael Hop3 |
| Pipeline SSA + Z3 para embarcados | 2026-06 | Rafael Hop3 |
| Protocolo HITL para hardware | 2026-06 | Rafael Hop3 |
| Nexus MVP — monitoramento NLP | 2026-06 | Rafael Hop3 |

**Este documento, em conjunto com o histórico de commits do Git, constitui evidência de autoria e anterioridade para fins de propriedade intelectual.**

---

*Documento gerado em: 2026-06-02*  
*Repositório: https://github.com/RafaHop3/IMORTAL*
