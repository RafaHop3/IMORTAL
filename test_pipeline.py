import sys
from imortal.ir import validate_ir, get_default_ir
from imortal.ai import generate_mock_ir
from imortal.prover import FormalVerifier
from imortal.sandbox import StateEmulator, SandboxFuzzer
from imortal.compiler import CodeCompiler
from imortal.visualizer import IRVisualizer

def run_tests():
    print("=== INICIANDO SUITE DE TESTES AUTOMATIZADOS (IMORTAL) ===\n")
    
    # Teste 1: Validação do IR default
    print("Teste 1: Validando sintaxe da IR padrao...")
    default_ir = get_default_ir()
    valid, errors = validate_ir(default_ir)
    assert valid, f"IR padrao invalido: {errors}"
    print("[OK] IR padrao validada com sucesso!\n")

    # Teste 2: Prova Formal Z3 - Caso de Sucesso
    print("Teste 2: Provando formalmente a IR padrao (Z3)...")
    verifier = FormalVerifier(default_ir)
    success, z3_errors = verifier.verify()
    assert success, f"Z3 rejeitou o Happy Path: {z3_errors}"
    print("[OK] Z3 provou matematicamente a seguranca do Happy Path!\n")

    # Teste 3: Prova Formal Z3 - Pino Inválido (Deve Rejeitar)
    print("Teste 3: Provando protecao contra pino invalido (Z3)...")
    bad_pin_ir = generate_mock_ir("pino invalido 25")
    verifier_bad = FormalVerifier(bad_pin_ir)
    success_bad, z3_bad_errors = verifier_bad.verify()
    assert not success_bad, "Z3 deveria ter rejeitado o pino 25!"
    print(f"[OK] Z3 barrou com sucesso o pino invalido! Mensagem: {z3_bad_errors[0]}\n")

    # Teste 4: Prova Formal Z3 - Watchdog delay (Deve Rejeitar)
    print("Teste 4: Provando protecao contra delay longo (Z3)...")
    bad_delay_ir = generate_mock_ir("delay longo 10 horas")
    verifier_delay = FormalVerifier(bad_delay_ir)
    success_delay, z3_delay_errors = verifier_delay.verify()
    assert not success_delay, "Z3 deveria ter rejeitado o delay longo de 10 horas!"
    print(f"[OK] Z3 barrou com sucesso o delay excessivo! Mensagem: {z3_delay_errors[0]}\n")

    # Teste 5: Prova Formal Z3 - Divisão por Zero (Deve Rejeitar)
    print("Teste 5: Provando protecao contra divisao por zero (Z3)...")
    bad_div_ir = generate_mock_ir("divisao por zero")
    verifier_div = FormalVerifier(bad_div_ir)
    success_div, z3_div_errors = verifier_div.verify()
    assert not success_div, "Z3 deveria ter rejeitado a divisao por zero!"
    print(f"[OK] Z3 barrou com sucesso a divisao por zero! Mensagem: {z3_div_errors[0]}\n")

    # Teste 6: Sandbox Fuzzer - Estresse do Happy Path
    print("Teste 6: Executando Sandbox Fuzzer no Happy Path...")
    fuzzer = SandboxFuzzer(default_ir)
    fuzz_success, fuzz_errors = fuzzer.fuzz(num_runs=50, loop_iterations=10)
    assert fuzz_success, f"Fuzzer quebrou no Happy Path: {fuzz_errors}"
    print("[OK] Fuzzer de Sandbox provou resiliencia de 50 ciclos sem crashes!\n")

    # Teste 7: Sandbox Fuzzer - Detecção de Buffer Overflow (Deve Rejeitar)
    print("Teste 7: Executando Fuzzer contra estouro de array...")
    bad_overflow_ir = generate_mock_ir("buffer overflow")
    fuzzer_overflow = SandboxFuzzer(bad_overflow_ir)
    fuzz_off_success, fuzz_off_errors = fuzzer_overflow.fuzz(num_runs=5, loop_iterations=5)
    assert not fuzz_off_success, "Fuzzer deveria ter detectado o estouro de array!"
    print(f"[OK] Fuzzer barrou com sucesso o estouro de array! Mensagem: {fuzz_off_errors[0]}\n")

    # Teste 8: Geração de C++
    print("Teste 8: Validando gerador de codigo C++...")
    compiler = CodeCompiler(default_ir)
    cpp = compiler.to_cpp()
    # default_ir usa LED_PIN como constante
    assert "pinMode(LED_PIN, OUTPUT);" in cpp
    assert "delay(" in cpp
    print("[OK] Codigo C++ gerado com fidelidade bare-metal!\n")

    print("=== TODOS OS TESTES PASSARAM COM EXCELENCIA (100% CORRETOS) ===")

if __name__ == "__main__":
    run_tests()
