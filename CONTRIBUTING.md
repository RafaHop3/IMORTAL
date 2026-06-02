# Guia de Contribuição — Projeto IMORTAL

Obrigado por querer contribuir! Este documento descreve o processo para
enviar mudanças ao Projeto IMORTAL.

---

## 📋 Antes de Contribuir

1. **Leia o [README.md](README.md)** para entender o projeto
2. **Leia o [ARCHITECTURE.md](ARCHITECTURE.md)** para entender a arquitetura
3. **Verifique as Issues abertas** antes de criar uma nova
4. **Para mudanças grandes**, abra uma Issue primeiro para discussão

---

## 🔄 Fluxo de Contribuição

```bash
# 1. Fork o repositório no GitHub

# 2. Clone seu fork
git clone https://github.com/SEU_USUARIO/IMORTAL.git
cd IMORTAL

# 3. Crie uma branch descritiva
git checkout -b feat/nome-da-funcionalidade
# ou
git checkout -b fix/nome-do-bug

# 4. Faça suas mudanças

# 5. Rode os testes — TODOS devem passar
python -m pytest tests/ -v

# 6. Commit com mensagem semântica
git commit -m "feat: adiciona suporte a ATtiny85 no compiler"

# 7. Push para seu fork
git push origin feat/nome-da-funcionalidade

# 8. Abra um Pull Request
```

---

## 📝 Convenções de Commit

Use [Conventional Commits](https://www.conventionalcommits.org/):

| Prefixo | Uso |
|---------|-----|
| `feat:` | Nova funcionalidade |
| `fix:` | Correção de bug |
| `docs:` | Apenas documentação |
| `test:` | Adicionar/corrigir testes |
| `refactor:` | Refatoração sem mudança funcional |
| `security:` | Correção de segurança |
| `chore:` | Tarefas de manutenção |

---

## ✅ Checklist do Pull Request

Antes de abrir um PR, verifique:

- [ ] `python -m pytest tests/ -v` — todos os testes passam
- [ ] Novos módulos têm testes correspondentes em `tests/`
- [ ] Docstrings em funções públicas
- [ ] Sem `print()` — use `logging`
- [ ] Sem constantes hardcoded — use `imortal/config.py`
- [ ] SECURITY.md atualizado se houver mudanças de segurança

---

## 🚫 O que NÃO aceitar

- PRs que quebrem testes existentes sem justificativa
- Código sem testes para lógica nova
- Exposição de credenciais ou dados sensíveis
- Mudanças que exponham o servidor em `0.0.0.0` por padrão
- Remoção do HITL (Human-in-the-Loop)

---

## 🏗️ Adicionando Suporte a Novo Target

1. Adicione o target em `imortal/ir.py` → `TARGET_LIMITS`
2. Atualize `VALID_TARGETS` em `imortal/ir.py`
3. Adicione testes em `tests/test_edge_cases.py`
4. Documente os limites em `ARCHITECTURE.md`

---

## 📄 Licença das Contribuições

Ao submeter um Pull Request, você concorda que sua contribuição será
licenciada sob a **Apache License 2.0** do projeto, e que você tem
o direito de fazer tal contribuição.

---

Copyright © 2026 Rafael Hop3 — Apache License 2.0
