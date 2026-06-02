# actions/system.py
import shutil
import os

def sys_monitor():
    """Le recursos de hardware sem comandos externos."""
    try:
        load = os.getloadavg()
        cpu_per = f"{load[0]*10:.1f}%"
    except AttributeError:
        # Windows nao suporta getloadavg(); usa psutil como fallback
        try:
            import psutil
            cpu_per = f"{psutil.cpu_percent(interval=0.5):.1f}%"
        except Exception:
            cpu_per = "N/A (Windows)"

    try:
        total, used, free = shutil.disk_usage("/")
    except Exception:
        total, used, free = shutil.disk_usage("C:\\")

    disk_per = (used / total) * 100
    return {
        "status": "SUCCESS",
        "cpu_load": cpu_per,
        "disk_usage": f"{disk_per:.1f}%"
    }


def log_audit(filename):
    """Busca anomalias de autenticacao em arquivos de log locais."""
    # Garante que o usuario nao mude de diretorio (Path Traversal Protection)
    safe_filename = os.path.basename(filename)

    if not os.path.exists(safe_filename):
        return {
            "status": "ERROR",
            "reason": f"Arquivo '{safe_filename}' nao encontrado no diretorio atual."
        }

    indicators = [
        "Failed password",
        "invalid user",
        "Authentication failure",
        "FAILED",
        "permission denied",
        "Access denied",
    ]
    matches = []

    with open(safe_filename, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if any(ind.lower() in line.lower() for ind in indicators):
                matches.append(line.strip())

    return {
        "status": "SUCCESS",
        "file": safe_filename,
        "anomalies_found": len(matches),
        "sample": matches[-5:]   # ultimas 5 ocorrencias como amostra
    }
