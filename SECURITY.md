# Política de Segurança — Projeto IMORTAL
# Security Policy — IMORTAL Project

## Versões Suportadas / Supported Versions

| Versão | Suportada |
|--------|-----------|
| `main` (branch principal) | ✅ Sim |
| Releases anteriores | ❌ Não |

---

## Reportando uma Vulnerabilidade / Reporting a Vulnerability

**NÃO abra uma Issue pública para vulnerabilidades de segurança.**  
**DO NOT open a public Issue for security vulnerabilities.**

### Como reportar / How to report

1. **Crie um GitHub Security Advisory** (privado) em:  
   https://github.com/RafaHop3/IMORTAL/security/advisories/new

2. Descreva:
   - **Módulo afetado** (`server.py`, `sandbox.py`, etc.)
   - **Tipo de vulnerabilidade** (OWASP category se aplicável)
   - **Passos para reproduzir**
   - **Impacto estimado**
   - **Sugestão de correção** (opcional)

3. Você receberá uma resposta em até **72 horas**.

---

## Escopo / Scope

### Em escopo / In scope

- Bypass de CORS ou binding de rede
- Path traversal nos endpoints de arquivo estático
- Rate limiting bypass (semáforo)
- Injeção via IR (payload malicioso que bypassa Z3 ou Fuzzer)
- Execução de código arbitrário via nome de projeto
- Vazamento de dados do sistema via `nexus_mvp`

### Fora do escopo / Out of scope

- Vulnerabilidades em dependências de terceiros (reporte diretamente ao projeto)
- Ataques que requerem acesso físico ao sistema
- Ataques a instâncias do Ollama (fora do escopo do IMORTAL)

---

## Modelo de Ameaça / Threat Model

O IMORTAL foi projetado para rodar **localmente** (`127.0.0.1`).  
**Não deve ser exposto à internet** sem um proxy reverso com autenticação.

Camadas de defesa implementadas:
- Bind loopback (`127.0.0.1`)
- CORS whitelist
- Rate limiting por semáforo
- Limite de payload 1 MB
- Path traversal via `os.path.realpath()`
- Sanitização de nomes de arquivo
- Validação de IR em múltiplas camadas

---

## Histórico de Vulnerabilidades / Vulnerability History

Nenhuma vulnerabilidade conhecida até o momento.

---

Copyright © 2026 Rafael Hop3 — Apache License 2.0
