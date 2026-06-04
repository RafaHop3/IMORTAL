"""
tests/test_edge_cases.py
Testes de casos de borda e integração avançada para o Projeto IMORTAL.
Cobre: config central, segurança do servidor, emulador avançado, mock IR.
"""
import os
import re
import sys
import threading
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from imortal.ir import validate_ir, get_default_ir, TARGET_LIMITS, VALID_OPS
from imortal.ai import generate_mock_ir, SYSTEM_PROMPT
from imortal.prover import FormalVerifier
from imortal.sandbox import StateEmulator, SandboxFuzzer, RuntimeException
from imortal.compiler import CodeCompiler
from imortal.config import (
    PORT, HOST, MAX_BODY_SIZE, MAX_CONCURRENT_PIPELINES,
    OLLAMA_URL, DEFAULT_MODEL, OLLAMA_TIMEOUT,
    Z3_TIMEOUT_MS, FUZZ_RUNS, FUZZ_LOOP_ITERATIONS, OUTPUT_DIR
)


# ─── Grupo 1: Config Central ──────────────────────────────────────────────────

class TestConfig:
    def test_host_nao_e_0000(self):
        """HOST nunca deve ser 0.0.0.0 por padrão (risco de exposição de rede)."""
        assert HOST != "0.0.0.0", (
            f"HOST={HOST!r} — servidor exposto em todas as interfaces! "
            "Defina IMORTAL_HOST=127.0.0.1 no .env"
        )

    def test_port_valida(self):
        """PORT deve ser um número inteiro em faixa válida."""
        assert isinstance(PORT, int)
        assert 1024 <= PORT <= 65535, f"PORT={PORT} fora da faixa válida (1024-65535)"

    def test_max_body_size_razoavel(self):
        """MAX_BODY_SIZE deve ser positivo e não absurdamente grande."""
        assert MAX_BODY_SIZE > 0
        assert MAX_BODY_SIZE <= 10 * 1024 * 1024, "Limite de body acima de 10 MB parece excessivo"

    def test_max_concurrent_positivo(self):
        """MAX_CONCURRENT_PIPELINES deve ser pelo menos 1."""
        assert MAX_CONCURRENT_PIPELINES >= 1

    def test_z3_timeout_positivo(self):
        """Z3_TIMEOUT_MS deve ser um valor positivo."""
        assert Z3_TIMEOUT_MS > 0, f"Z3_TIMEOUT_MS={Z3_TIMEOUT_MS} inválido"

    def test_ollama_timeout_positivo(self):
        """OLLAMA_TIMEOUT deve ser positivo."""
        assert OLLAMA_TIMEOUT > 0

    def test_fuzz_params_coerentes(self):
        """FUZZ_RUNS e FUZZ_LOOP_ITERATIONS devem ser positivos."""
        assert FUZZ_RUNS > 0
        assert FUZZ_LOOP_ITERATIONS > 0

    def test_output_dir_configurado(self):
        """OUTPUT_DIR não deve ser vazio ou raiz do sistema."""
        assert OUTPUT_DIR
        assert OUTPUT_DIR not in ("/", "\\", "C:\\", "C:/")


# ─── Grupo 2: Segurança — Path Traversal ─────────────────────────────────────

class TestSecurity:
    """Testa proteções contra path traversal e injeção de nomes."""

    MALICIOUS_NAMES = [
        "../../etc/passwd",
        "../windows/system32/cmd",
        "C:\\Windows\\System32\\calc",
        "projeto\x00null",
        "a" * 300,           # Nome excessivamente longo
        "   espaços   ",
        "<script>alert(1)</script>",
        "'; DROP TABLE projects; --",
    ]

    @pytest.mark.parametrize("raw_name", MALICIOUS_NAMES)
    def test_sanitizacao_impede_traversal(self, raw_name):
        """Nomes maliciosos não devem gerar path traversal após sanitização."""
        safe = re.sub(r'[^\w\-]', '_', raw_name)[:64]
        assert ".." not in safe
        assert "/" not in safe
        assert "\\" not in safe
        assert "\x00" not in safe
        assert len(safe) <= 64

    def test_allowed_origins_nao_contem_wildcard(self):
        """ALLOWED_ORIGINS não deve conter '*' (abriria CORS para todos)."""
        from imortal.config import ALLOWED_ORIGINS
        assert "*" not in ALLOWED_ORIGINS, (
            "ALLOWED_ORIGINS contém '*' — isso expõe a API para qualquer origem!"
        )

    def test_ir_com_nome_de_variavel_com_injection(self):
        """IR com nome de variável inválido (injection attempt) deve ser rejeitada."""
        ir = get_default_ir()
        ir["declarations"].append({
            "name": "__import__('os').system('calc')",
            "type": "int",
            "initial_value": 0
        })
        valid, errors = validate_ir(ir)
        assert not valid, "IR com nome de variável inválido deveria ser rejeitada"


# ─── Grupo 3: Todos os Mock IRs são Válidos Estruturalmente ──────────────────

class TestMockIRs:
    """Verifica que todos os casos do generate_mock_ir passam na validação estrutural."""

    PROMPTS_EXPECTED_VALID = [
        "piscar led",
        "leia o sensor",
        "imprimir na serial",
        "acender luz quando sensor ativo",
    ]

    PROMPTS_EXPECTED_INVALID_Z3 = [
        "pino invalido 25",
        "delay longo 10 horas",
        "divisao por zero",
        "buffer overflow",
    ]

    @pytest.mark.parametrize("prompt", PROMPTS_EXPECTED_VALID)
    def test_mock_ir_valido_estruturalmente(self, prompt):
        """Todos os mocks de casos felizes devem ter estrutura IR válida."""
        ir = generate_mock_ir(prompt)
        valid, errors = validate_ir(ir)
        assert valid, f"Mock IR para '{prompt}' inválido: {errors}"

    @pytest.mark.parametrize("prompt", PROMPTS_EXPECTED_INVALID_Z3)
    def test_mock_ir_valido_estruturalmente_mesmo_se_z3_falha(self, prompt):
        """Mesmo mocks de falha devem ter estrutura IR válida (Z3 que falha, não o JSON)."""
        ir = generate_mock_ir(prompt)
        valid, errors = validate_ir(ir)
        assert valid, f"Mock IR para '{prompt}' inválido estruturalmente: {errors}"

    @pytest.mark.parametrize("prompt", PROMPTS_EXPECTED_INVALID_Z3)
    def test_mock_ir_reprovado_pelo_z3(self, prompt):
        """Mocks de casos de falha devem ser reprovados pelo Z3."""
        ir = generate_mock_ir(prompt)
        success, _ = FormalVerifier(ir).verify()
        assert not success, f"Z3 deveria ter reprovado IR para '{prompt}'"


# ─── Grupo 4: Emulador — Casos de Borda ──────────────────────────────────────

class TestEmulatorEdgeCases:
    def test_emulador_serial_print(self):
        """O emulador deve registrar saídas de serial_print no buffer."""
        ir = get_default_ir()
        ir["loop"].append({"op": "serial_print", "value": "leitura"})
        emulator = StateEmulator(ir)
        emulator.run_cycle(iterations=2)
        assert len(emulator.serial_buffer) > 0, "Serial buffer deveria ter entradas"

    def test_emulador_delay_negativo_lanca_excecao(self):
        """Delay negativo deve lançar RuntimeException."""
        ir = get_default_ir()
        ir["loop"] = [{"op": "delay_ms", "value": -100}]
        emulator = StateEmulator(ir)
        with pytest.raises(RuntimeException, match="[Nn]egativo|[Ii]nválido|negat"):
            emulator.run_cycle(iterations=1)

    def test_emulador_tempo_virtual_acumula(self):
        """O tempo virtual deve acumular corretamente com delays."""
        ir = {
            "project": "TesteTempo",
            "target": "atmega328p",
            "clock_hz": 16000000,
            "declarations": [],
            "setup": [],
            "loop": [{"op": "delay_ms", "value": 500}],
            "assertions": []
        }
        emulator = StateEmulator(ir)
        emulator.run_cycle(iterations=4)
        assert emulator.virtual_time_ms == 2000, (
            f"Tempo virtual esperado: 2000ms, obtido: {emulator.virtual_time_ms}ms"
        )

    def test_emulador_atribuicao_escalar(self):
        """Atribuição escalar deve atualizar o valor da variável corretamente."""
        ir = {
            "project": "TesteAssign",
            "target": "atmega328p",
            "clock_hz": 16000000,
            "declarations": [
                {"name": "contador", "type": "int", "initial_value": 0}
            ],
            "setup": [],
            "loop": [{"op": "assign", "variable": "contador", "value": 42}],
            "assertions": []
        }
        emulator = StateEmulator(ir)
        emulator.run_cycle(iterations=1)
        assert emulator.variables["contador"] == 42

    def test_emulador_if_then_else(self):
        """O emulador deve executar corretamente o ramo then/else de um if."""
        ir = {
            "project": "TesteIf",
            "target": "atmega328p",
            "clock_hz": 16000000,
            "declarations": [
                {"name": "resultado", "type": "int", "initial_value": 0},
                {"name": "flag", "type": "int", "initial_value": 1},
            ],
            "setup": [],
            "loop": [
                {
                    "op": "if",
                    "condition": {"op": "==", "left": "flag", "right": 1},
                    "then": [{"op": "assign", "variable": "resultado", "value": 99}],
                    "else": [{"op": "assign", "variable": "resultado", "value": 0}],
                }
            ],
            "assertions": []
        }
        emulator = StateEmulator(ir)
        emulator.run_cycle(iterations=1)
        assert emulator.variables["resultado"] == 99


# ─── Grupo 5: Prover — Assertions Explícitas ─────────────────────────────────

class TestProverAssertions:
    def test_z3_valida_assertion_de_bounds_valida(self):
        """Z3 deve aprovar assertion de bounds dentro do intervalo declarado."""
        ir = {
            "project": "TesteBounds",
            "target": "atmega328p",
            "clock_hz": 16000000,
            "declarations": [
                {"name": "val", "type": "int", "initial_value": 50, "min_val": 0, "max_val": 100}
            ],
            "setup": [],
            "loop": [],
            "assertions": [
                {"type": "bounds", "variable": "val", "min": 0, "max": 100}
            ]
        }
        success, errors = FormalVerifier(ir).verify()
        assert success, f"Z3 deveria ter aprovado bounds válidos: {errors}"

    def test_z3_rejeita_assertion_de_bounds_violada(self):
        """Z3 deve rejeitar quando initial_value viola os bounds declarados na assertion."""
        ir = {
            "project": "TesteBoundsViolado",
            "target": "atmega328p",
            "clock_hz": 16000000,
            "declarations": [
                {"name": "val", "type": "int", "initial_value": 200, "min_val": 0, "max_val": 300}
            ],
            "setup": [],
            "loop": [],
            "assertions": [
                {"type": "bounds", "variable": "val", "min": 0, "max": 100}  # 200 > 100
            ]
        }
        success, _ = FormalVerifier(ir).verify()
        assert not success, "Z3 deveria ter rejeitado: initial_value=200 viola max=100 na assertion"


# ─── Grupo 6: Compilador — Tipos de Declaração ───────────────────────────────

class TestCompilerDeclarations:
    def test_compila_bool(self):
        """O compilador deve gerar declaração `bool` correta."""
        ir = get_default_ir()
        ir["declarations"].append({"name": "ativo", "type": "bool", "initial_value": 1})
        cpp = CodeCompiler(ir).to_cpp()
        assert "bool ativo = true;" in cpp

    def test_compila_array(self):
        """O compilador deve gerar declaração de array correta."""
        ir = get_default_ir()
        ir["declarations"].append({"name": "buf", "type": "array", "size": 8})
        cpp = CodeCompiler(ir).to_cpp()
        assert "int buf[8] = {0};" in cpp

    def test_compila_expressao_aritmetica(self):
        """O compilador deve gerar expressão aritmética composta corretamente."""
        ir = get_default_ir()
        ir["declarations"].append({"name": "x", "type": "int", "initial_value": 0})
        ir["loop"].append({
            "op": "assign",
            "variable": "x",
            "value": {"op": "+", "left": 10, "right": 5}
        })
        cpp = CodeCompiler(ir).to_cpp()
        assert "(10 + 5)" in cpp

    def test_compila_while(self):
        """O compilador deve gerar código while correto."""
        ir = get_default_ir()
        ir["declarations"].append({"name": "n", "type": "int", "initial_value": 0})
        ir["loop"].append({
            "op": "while",
            "condition": {"op": "<", "left": "n", "right": 3},
            "body": [{"op": "assign", "variable": "n", "value": {"op": "+", "left": "n", "right": 1}}]
        })
        cpp = CodeCompiler(ir).to_cpp()
        assert "while (" in cpp


# ─── Grupo 7: Thread-Safety do Semáforo ──────────────────────────────────────

class TestRateLimiting:
    def test_semaforo_limita_concorrencia(self):
        """Semáforo deve rejeitar quando todos os slots estão ocupados."""
        import threading
        semaphore = threading.Semaphore(2)  # Simula MAX_CONCURRENT_PIPELINES=2

        results = []
        lock = threading.Lock()

        def tenta_adquirir():
            acquired = semaphore.acquire(blocking=False)
            with lock:
                results.append(acquired)
            if acquired:
                import time
                time.sleep(0.05)  # Segura o slot brevemente
                semaphore.release()

        # Dispara 5 threads ao mesmo tempo — apenas 2 devem adquirir
        threads = [threading.Thread(target=tenta_adquirir) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        acquired_count = sum(1 for r in results if r)
        rejected_count = sum(1 for r in results if not r)
        assert acquired_count <= 2, f"Semáforo permitiu {acquired_count} aquisições (limite: 2)"
        assert rejected_count >= 1, "Pelo menos uma tentativa deveria ter sido rejeitada"


# ─── Grupo 8: Faturamento e Admin API ────────────────────────────────────────

class TestBillingAndAdminAPI:
    @pytest.fixture(scope="class", autouse=True)
    def setup_server(self):
        """Inicia o servidor HTTP em uma porta efêmera para testes de integração de API."""
        from http.server import HTTPServer
        from imortal.server import IMORTALRequestHandler
        
        server = HTTPServer(("127.0.0.1", 0), IMORTALRequestHandler)
        port = server.server_address[1]
        
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        
        yield port
        
        server.shutdown()
        server.server_close()

    def test_stripe_webhook_invalid_event(self, setup_server):
        """Webhooks com eventos não checkout.session.completed devem ser ignorados gracefully."""
        import urllib.request
        import json
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/v1/webhooks/stripe"
        data = json.dumps({"type": "some.other.event"}).encode("utf-8")
        
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            assert response.status == 200
            assert res_data["success"] is True
            assert "ignora" in res_data["message"].lower()

    def test_stripe_webhook_missing_email(self, setup_server):
        """Webhooks sem email do cliente devem falhar com 400."""
        import urllib.request
        import urllib.error
        import json
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/v1/webhooks/stripe"
        data = json.dumps({
            "type": "checkout.session.completed",
            "data": {"object": {"id": "cs_test"}}
        }).encode("utf-8")
        
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req)
        assert exc_info.value.code == 400
        res_data = json.loads(exc_info.value.read().decode("utf-8"))
        assert "email ausente" in res_data["error"].lower()

    def test_stripe_webhook_nonexistent_user(self, setup_server):
        """Webhooks para e-mail inexistente devem retornar 404."""
        import urllib.request
        import urllib.error
        import json
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/v1/webhooks/stripe"
        data = json.dumps({
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test",
                    "customer_details": {"email": "doesnotexist@orbesystems.com.br"}
                }
            }
        }).encode("utf-8")
        
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req)
        assert exc_info.value.code == 404
        res_data = json.loads(exc_info.value.read().decode("utf-8"))
        assert "não localizado" in res_data["error"].lower()

    def test_stripe_webhook_success_promotion(self, setup_server):
        """Webhooks com e-mail cadastrado devem promover o usuário para premium e salvar no SQLite."""
        import urllib.request
        import json
        import sqlite3
        from imortal.server import DB_PATH
        
        # Garante que o usuário visitante existe no banco
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = 'visitor@orbesystems.com.br'")
        row = cursor.fetchone()
        if not row:
            cursor.execute(
                "INSERT INTO users (username, email, password_hash) VALUES ('Visitor', 'visitor@orbesystems.com.br', 'hash')"
            )
            user_id = cursor.lastrowid
        else:
            user_id = row[0]
        conn.commit()
        conn.close()
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/v1/webhooks/stripe"
        data = json.dumps({
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": "cs_test",
                    "customer_details": {"email": "visitor@orbesystems.com.br"}
                }
            }
        }).encode("utf-8")
        
        req = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            assert response.status == 200
            assert res_data["success"] is True
            assert "sincronizado" in res_data["message"].lower()
            
        # Verifica se o banco local foi atualizado
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT tier, status FROM subscriptions WHERE user_id = ?", (user_id,))
        sub = cursor.fetchone()
        conn.close()
        assert sub is not None
        assert sub[0] == "premium"
        assert sub[1] == "active"

    def test_admin_metrics_forbidden_without_token(self, setup_server):
        """admin/metrics sem cabeçalho Authorization ou com token incorreto deve retornar 403."""
        import urllib.request
        import urllib.error
        import json
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/admin/metrics"
        
        req = urllib.request.Request(url)
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req)
        assert exc_info.value.code == 403
        
        req_wrong = urllib.request.Request(
            url, headers={"Authorization": "Bearer wrong_token"}
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_wrong)
        assert exc_info.value.code == 403

    def test_admin_metrics_success_with_token(self, setup_server):
        """admin/metrics com Bearer admin_token deve retornar telemetria com status 200."""
        import urllib.request
        import json
        
        port = setup_server
        url = f"http://127.0.0.1:{port}/api/admin/metrics"
        
        req = urllib.request.Request(
            url, headers={"Authorization": "Bearer admin_token"}
        )
        with urllib.request.urlopen(req) as response:
            res_data = json.loads(response.read().decode("utf-8"))
            assert response.status == 200
            assert res_data["system_status"] == "OPERATIONAL"
            assert res_data["z3_engine_status"] == "ONLINE"
            assert "metrics" in res_data
            assert "total_users" in res_data["metrics"]
            assert "active_premium_subscribers" in res_data["metrics"]

