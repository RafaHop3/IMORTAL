# IMORTAL 🔬⚙️

> **AI-Powered Formal Verification Toolchain for Embedded Systems**  
> Compilador orientado por IA com tripla verificação matemática para microcontroladores AVR/Arduino

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-green.svg)](https://python.org)
[![Tests](https://img.shields.io/badge/tests-65%20passed-brightgreen.svg)](tests/)
[![Z3](https://img.shields.io/badge/formal%20verification-Z3%20Solver-purple.svg)](https://github.com/Z3Prover/z3)
[![Platform](https://img.shields.io/badge/target-ATMega328P-orange.svg)](https://www.microchip.com/en-us/product/atmega328p)

---

## 🎯 O que é o IMORTAL?

O **IMORTAL** é uma toolchain de compilação de nova geração que:

1. **Aceita intenções em linguagem natural** ("piscar LED a cada 1 segundo")
2. **Traduz para uma IR estruturada** via IA local (Ollama/LLM)
3. **Prova matematicamente a segurança** com o Z3 Theorem Prover (Microsoft Research)
4. **Simula o hardware** com fuzzing estocástico (150 runs aleatórios)
5. **Exige aprovação humana (HITL)** antes de gravar qualquer binário
6. **Gera C++ e Intel HEX** prontos para flash no ATMega328P

### Por que isso importa?

> Sistemas embarcados operam sem sistema operacional, sem MMU, sem recuperação de erros.  
> Um bug em firmware pode causar danos físicos, incêndios, ou falhas em equipamentos médicos.  
> O IMORTAL aplica as mesmas técnicas de verificação formal usadas em aviação e medicina.

---

## 🏗️ Arquitetura

```
┌──────────────────────────────────────────────────────────────────┐
│                        PIPELINE IMORTAL                          │
│                                                                  │
│  Linguagem Natural                                               │
│       │                                                          │
│       ▼                                                          │
│  ┌─────────┐    ┌──────────┐    ┌─────────┐    ┌────────────┐   │
│  │ AI/LLM  │───▶│Validação │───▶│  Z3     │───▶│  Sandbox   │   │
│  │(Ollama) │    │Estrutural│    │ Formal  │    │  Fuzzing   │   │
│  └─────────┘    └──────────┘    └─────────┘    └────────────┘   │
│       │              │               │                │          │
│  IR (JSON)      Schema Check    Math Proof       150 Runs        │
│                                                       │          │
│                                               ┌───────────────┐  │
│                                               │  HITL — Human │  │
│                                               │  Authorization│  │
│                                               └───────┬───────┘  │
│                                                       │          │
│                                               ┌───────────────┐  │
│                                               │  C++ → HEX   │  │
│                                               │  (avr-gcc)   │  │
│                                               └───────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

### Módulos

| Módulo | Responsabilidade |
|--------|-----------------|
| `imortal/config.py` | Configuração central via variáveis de ambiente |
| `imortal/ir.py` | Definição e validação da Representação Intermediária |
| `imortal/ai.py` | Interface com Ollama (LLM local) + mock inteligente |
| `imortal/prover.py` | Prova formal com Z3 Theorem Prover + SSA |
| `imortal/sandbox.py` | Emulador de hardware + fuzzing estocástico |
| `imortal/compiler.py` | Geração de C++ e compilação AVR |
| `imortal/visualizer.py` | Pseudocódigo e fluxograma da IR |
| `imortal/server.py` | API REST segura para Dashboard Web |
| `imortal/cli.py` | Interface de terminal interativa (Rich) |
| `nexus_mvp/` | Dashboard de monitoramento de sistema em linguagem natural |

---

## 🚀 Instalação Rápida

### Pré-requisitos

- Python 3.10+
- [Ollama](https://ollama.ai) (opcional — o sistema funciona com mocks sem IA)
- `avr-gcc` (opcional — gera HEX mock sem compilador)

### Instalação

```bash
git clone https://github.com/RafaHop3/IMORTAL.git
cd IMORTAL
pip install -r requirements.txt
cp .env.example .env
python main.py
```

### Com Ollama (IA real)

```bash
ollama pull qwen2.5-coder:7b
python main.py
```

---

## 🖥️ Uso

### Interface de Terminal (CLI)

```
python main.py

IMORTAL — AI Formal Verification Toolchain
> piscar LED na porta 13 a cada 500ms

[IA Engine]  Gerando IR via Ollama...          ✅
[Validação]  Estrutura IR válida               ✅
[Z3 Prover]  7 propriedades provadas           ✅
[Fuzzing]    150 runs — 0 crashes              ✅
[HITL]       Autorizar gravação? (y/n): y
[Compilador] output/piscar_led.hex gerado      ✅
```

### Dashboard Web

Acesse `http://127.0.0.1:8000` após iniciar com `python main.py`.

---

## 🔒 Segurança

**10 camadas de proteção** entre o input do usuário e o hardware:

| Camada | Mecanismo |
|--------|-----------|
| Rede | Bind em `127.0.0.1` (loopback only) |
| HTTP | CORS restrito a origens configuradas |
| Payload | Limite de 1 MB por requisição (HTTP 413) |
| Concorrência | `Semaphore` thread-safe (HTTP 429) |
| Arquivo | Path traversal bloqueado (`realpath` + prefixo) |
| Nome | Sanitização regex `[^\w\-][:64]` |
| IR | Validação estrutural de schema |
| Lógica | Prova formal Z3 |
| Runtime | Fuzzing estocástico 150 runs |
| Humano | HITL — aprovação obrigatória |

Veja [SECURITY.md](SECURITY.md) para reportar vulnerabilidades.

---

## 🧪 Testes

```bash
python -m pytest tests/ -v          # Todos os 65 testes
python -m pytest tests/ -k "z3"    # Apenas Z3
python -m pytest tests/ -k "security"  # Apenas segurança
```

**Resultado:** `65 testes | 0 falhas | 1.21s`

---

## ⚙️ Configuração

```env
# .env (copie de .env.example)
IMORTAL_HOST=127.0.0.1
IMORTAL_PORT=8000
IMORTAL_MODEL=qwen2.5-coder:7b
Z3_TIMEOUT_MS=5000
FUZZ_RUNS=150
IMORTAL_LOG_LEVEL=WARNING
```

---

## 📐 Conceitos Técnicos

| Conceito | Aplicação |
|----------|-----------|
| **Compiladores / IR** | Pipeline Lexer→Parser→IR→Codegen |
| **SSA** | Rastreamento de versões de variáveis no prover |
| **Verificação Formal** | Z3 Theorem Prover (Microsoft Research) |
| **Fuzzing** | Injeção estocástica de ruído no emulador AVR |
| **Defense-in-Depth** | 10 camadas entre input e hardware |
| **Graceful Degradation** | Fallbacks automáticos para Ollama e avr-gcc |
| **HITL** | Aprovação humana obrigatória para hardware |

---

## 📄 Licença e Propriedade Intelectual

Copyright © 2026 **Rafael Hop3**  
Licenciado sob **Apache License 2.0** — veja [LICENSE](LICENSE).

**A arquitetura de tripla verificação, o pipeline IR customizado e o protocolo HITL para hardware embarcado são criações originais documentadas desde o primeiro commit deste repositório.**

Veja [NOTICE](NOTICE) para aviso completo de propriedade intelectual (PT/EN).

---

## 🤝 Contribuições

Veja [CONTRIBUTING.md](CONTRIBUTING.md).

---

## 📞 Contato

**Repositório:** https://github.com/RafaHop3/IMORTAL  
**Issues:** https://github.com/RafaHop3/IMORTAL/issues
