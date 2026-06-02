"""
tests/test_pipeline.py
Suite de testes automatizados do Projeto IMORTAL — migrada para pytest.

Execute com:
    pytest tests/ -v
    pytest tests/ -v --tb=short    # Traces compactos
    pytest tests/ -v -k "z3"       # Apenas testes do Z3
"""
import os
import sys
import pytest

# Garante que o pacote imortal é encontrado quando rodando a partir da raiz
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from imortal.ir import validate_ir, get_default_ir
from imortal.ai import generate_mock_ir
from imortal.prover import FormalVerifier
from imortal.sandbox import StateEmulator, SandboxFuzzer, RuntimeException
from imortal.compiler import CodeCompiler
from imortal.visualizer import IRVisualizer


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture
def default_ir():
    """IR do happy path padrão (BlinkSeguro com sensor)."""
    return get_default_ir()


@pytest.fixture
def bad_pin_ir():
    """IR com pino inválido 25 — deve falhar na prova Z3."""
    return generate_mock_ir("pino invalido 25")


@pytest.fixture
def bad_delay_ir():
    """IR com delay de 10 horas — deve falhar na prova Z3."""
    return generate_mock_ir("delay longo 10 horas")


@pytest.fixture
def bad_division_ir():
    """IR com divisão por zero — deve falhar na prova Z3."""
    return generate_mock_ir("divisao por zero")


@pytest.fixture
def bad_overflow_ir():
    """IR com buffer overflow — deve falhar no fuzzer."""
    return generate_mock_ir("buffer overflow")


# ─── Grupo 1: Validação Estrutural ────────────────────────────────────────────

class TestIRValidation:
    def test_default_ir_e_valido(self, default_ir):
        """A IR padrão deve ser estruturalmente válida."""
        valid, errors = validate_ir(default_ir)
        assert valid, f"IR padrão inválida: {errors}"

    def test_ir_sem_campo_obrigatorio_e_invalida(self):
        """IR sem o campo 'target' deve ser rejeitada."""
        ir_incompleta = {
            "project": "Incompleto",
            "clock_hz": 16000000,
            "declarations": [],
            "setup": [],
            "loop": [],
        }
        valid, errors = validate_ir(ir_incompleta)
        assert not valid
        assert any("target" in e for e in errors), f"Esperava erro sobre 'target', mas recebi: {errors}"

    def test_ir_com_target_invalido(self):
        """IR com target desconhecido deve ser rejeitada."""
        ir = get_default_ir()
        ir["target"] = "raspberry_pi_5"
        valid, errors = validate_ir(ir)
        assert not valid
        assert any("suportado" in e.lower() for e in errors)

    def test_ir_com_pino_invalido_na_estrutura(self):
        """IR com operação de modo de pino inválido deve ser rejeitada na validação estrutural."""
        ir = get_default_ir()
        ir["setup"].append({"op": "pin_mode", "pin": 13, "mode": "INVALID_MODE"})
        valid, errors = validate_ir(ir)
        assert not valid
        assert any("modo" in e.lower() for e in errors)

    def test_declaracao_const_sem_value(self):
        """Constante declarada sem campo 'value' deve ser rejeitada."""
        ir = get_default_ir()
        ir["declarations"].append({"name": "SEM_VALUE", "type": "const_int"})
        valid, errors = validate_ir(ir)
        assert not valid
        assert any("SEM_VALUE" in e for e in errors)


# ─── Grupo 2: Prova Formal Z3 ─────────────────────────────────────────────────

class TestFormalProver:
    def test_happy_path_passa_z3(self, default_ir):
        """O happy path padrão deve ser provado matematicamente correto."""
        success, errors = FormalVerifier(default_ir).verify()
        assert success, f"Z3 rejeitou o happy path: {errors}"

    def test_z3_rejeita_pino_invalido(self, bad_pin_ir):
        """Z3 deve rejeitar IR com pino 25 (inválido para ATMega328P)."""
        success, errors = FormalVerifier(bad_pin_ir).verify()
        assert not success, "Z3 deveria ter rejeitado o pino 25!"
        assert len(errors) > 0
        assert any("pino" in e.lower() or "pin" in e.lower() for e in errors)

    def test_z3_rejeita_delay_excessivo(self, bad_delay_ir):
        """Z3 deve rejeitar delay que causa watchdog lockup."""
        success, errors = FormalVerifier(bad_delay_ir).verify()
        assert not success, "Z3 deveria ter rejeitado delay de 10 horas!"
        assert any("delay" in e.lower() or "watchdog" in e.lower() for e in errors)

    def test_z3_rejeita_divisao_por_zero(self, bad_division_ir):
        """Z3 deve rejeitar IR com possível divisão por zero."""
        success, errors = FormalVerifier(bad_division_ir).verify()
        assert not success, "Z3 deveria ter rejeitado a divisão por zero!"
        assert any("zero" in e.lower() or "divis" in e.lower() for e in errors)


# ─── Grupo 3: Sandbox Emulator ────────────────────────────────────────────────

class TestStateEmulator:
    def test_emulador_executa_happy_path(self, default_ir):
        """O emulador deve executar o happy path sem exceção."""
        emulator = StateEmulator(default_ir)
        emulator.run_cycle(iterations=3)  # 3 iterações do loop sem crash

    def test_emulador_detecta_pino_invalido(self, bad_pin_ir):
        """O emulador deve lançar RuntimeException para pino inválido."""
        emulator = StateEmulator(bad_pin_ir)
        with pytest.raises(RuntimeException, match="[Pp]ino"):
            emulator.run_cycle(iterations=1)

    def test_emulador_detecta_buffer_overflow(self, bad_overflow_ir):
        """O emulador deve detectar acesso fora dos limites do array."""
        emulator = StateEmulator(bad_overflow_ir)
        with pytest.raises(RuntimeException, match="[Bb]uffer|[Mm]emory|[Ii]ndice|[Ii]ndex|\u00edndice"):
            emulator.run_cycle(iterations=1)

    def test_emulador_detecta_divisao_por_zero(self, bad_division_ir):
        """O emulador deve lançar RuntimeException para divisão por zero."""
        emulator = StateEmulator(bad_division_ir)
        with pytest.raises(RuntimeException, match="[Zz]ero"):
            emulator.run_cycle(iterations=1)


# ─── Grupo 4: Sandbox Fuzzer ──────────────────────────────────────────────────

class TestSandboxFuzzer:
    def test_fuzzer_happy_path_sem_crashes(self, default_ir):
        """O fuzzer deve passar 50 runs no happy path sem crashes."""
        success, errors = SandboxFuzzer(default_ir).fuzz(num_runs=50, loop_iterations=10)
        assert success, f"Fuzzer encontrou falhas no happy path: {errors}"

    def test_fuzzer_detecta_buffer_overflow(self, bad_overflow_ir):
        """O fuzzer deve detectar o estouro de array em até 5 runs."""
        success, errors = SandboxFuzzer(bad_overflow_ir).fuzz(num_runs=5, loop_iterations=5)
        assert not success, "Fuzzer deveria ter detectado o buffer overflow!"
        assert len(errors) > 0


# ─── Grupo 5: Compilador ──────────────────────────────────────────────────────

class TestCodeCompiler:
    def test_gera_cpp_com_pinmode(self, default_ir):
        """O compilador deve gerar código com `pinMode(LED_PIN, OUTPUT)`."""
        cpp = CodeCompiler(default_ir).to_cpp()
        assert "pinMode(LED_PIN, OUTPUT);" in cpp

    def test_gera_cpp_com_delay(self, default_ir):
        """O compilador deve gerar código com chamada `delay()`."""
        cpp = CodeCompiler(default_ir).to_cpp()
        assert "delay(" in cpp

    def test_gera_cpp_com_define_f_cpu(self, default_ir):
        """O compilador deve definir F_CPU correto."""
        cpp = CodeCompiler(default_ir).to_cpp()
        assert "#define F_CPU 16000000UL" in cpp

    def test_gera_cpp_serial_begin_quando_ha_serial_print(self):
        """Quando há serial_print no IR, o compilador deve inserir Serial.begin()."""
        ir = get_default_ir()
        ir["loop"].append({"op": "serial_print", "value": "leitura"})
        cpp = CodeCompiler(ir).to_cpp()
        assert "Serial.begin(" in cpp

    def test_compila_retorna_hex(self, default_ir):
        """O compilador deve retornar uma string HEX não vazia (mock ou real)."""
        hex_code, is_mock, log = CodeCompiler(default_ir).compile()
        assert hex_code, "O binário HEX não deve ser vazio."
        assert ":00000001FF" in hex_code, "O HEX deve ter o record de fim de arquivo."


# ─── Grupo 6: Visualizador ────────────────────────────────────────────────────

class TestVisualizer:
    def test_gera_pseudocodigo_nao_vazio(self, default_ir):
        """O visualizador deve gerar pseudocódigo não vazio."""
        viz = IRVisualizer(default_ir)
        pseudo = viz.to_pseudocode()
        assert pseudo, "Pseudocódigo não deve ser vazio."
        assert "LED_PIN" in pseudo or "SETUP" in pseudo.upper()

    def test_gera_flowchart_nodes(self, default_ir):
        """O visualizador deve gerar ao menos um nó de fluxograma."""
        viz = IRVisualizer(default_ir)
        nodes = viz.to_flowchart_nodes()
        assert isinstance(nodes, list), "Flowchart nodes deve ser uma lista."
        assert len(nodes) > 0


# ─── Grupo 7: Segurança do CLI ────────────────────────────────────────────────

class TestCLISecurity:
    def test_sanitizacao_nome_projeto(self):
        """Nomes de projeto com caracteres especiais devem ser sanitizados."""
        import re
        raw_names = [
            ("../../malicious", r"______malicious"),
            ("Projeto Normal", "Projeto_Normal"),
            ("blink-led_v2", "blink-led_v2"),
            ("../etc/passwd", "__etc_passwd"),
        ]
        for raw, expected_pattern in raw_names:
            safe = re.sub(r'[^\w\-]', '_', raw)[:64]
            # Garante que não há separadores de caminho no nome sanitizado
            assert "/" not in safe, f"Nome '{safe}' ainda contém '/'"
            assert "\\" not in safe, f"Nome '{safe}' ainda contém '\\'"
            assert ".." not in safe, f"Nome '{safe}' ainda contém '..'"
