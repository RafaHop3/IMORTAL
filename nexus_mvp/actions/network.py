# actions/network.py
import urllib.request

def net_check(host):
    """Valida o estado de um host via requisicao HTTP direta."""
    url = host if host.startswith(("http://", "https://")) else f"https://{host}"
    headers = {"User-Agent": "OrbeNexusCLI/1.0"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return {"status": "SUCCESS", "url": url, "http_code": response.status}
    except Exception as e:
        return {"status": "OFFLINE", "url": url, "reason": str(e)}
