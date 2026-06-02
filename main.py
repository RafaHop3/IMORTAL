import os
import sys
import asyncio
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from imortal.config import PORT, HOST, setup_logging
from imortal.cli import print_banner, run_cli_pipeline
from imortal.server import start_server_in_thread

# Inicializa o sistema de logging estruturado antes de qualquer operação
setup_logging()

console = Console()

async def main():
    # 1. Limpa o console para iniciar com estética refinada
    os.system('cls' if os.name == 'nt' else 'clear')
    
    # 2. Imprime Banner
    print_banner()
    
    # 3. Inicializa Servidor HTTP do Dashboard Web em segundo plano
    try:
        start_server_in_thread()
        console.print(Panel(
            f"[bold green]🖥️  DASHBOARD WEB ATIVADO COM SUCESSO![/]\n\n"
            f"Acesse agora a interface visual interativa de auditoria em:\n"
            f"👉 [bold white]http://{HOST}:{PORT}[/]\n\n"
            f"Você pode utilizar o Dashboard Web no navegador ou rodar o pipeline\n"
            f"diretamente pelo console de comando abaixo simultaneamente.",
            title="Dashboard Interface",
            border_style="green",
            expand=False
        ))
    except Exception as e:
        console.print(f"[bold red]✖ Alerta: Não foi possível subir o servidor do Dashboard Web: {e}[/]")
        console.print("[bold yellow]O pipeline continuará operando normalmente em modo puramente CLI.[/]\n")

    # 4. Loop de Comando Interativo (CLI)
    console.print("[bold white]Digite sua intenção de hardware abaixo (ou digite 'sair' para encerrar):[/]")
    
    while True:
        try:
            intent = Prompt.ask("\n[bold cyan]IMORTAL[/] >")
            if not intent:
                continue
            if intent.strip().lower() in ("sair", "exit", "quit"):
                console.print("\n[bold magenta]Cadeia de compilação IMORTAL desligando com segurança. Até breve![/]")
                break
                
            # Executa o pipeline para a intenção digitada
            await run_cli_pipeline(intent.strip())
            
        except KeyboardInterrupt:
            console.print("\n[bold magenta]Encerrando terminal interativo...[/]")
            break
        except Exception as e:
            console.print(f"[bold red]Ocorreu um erro no pipeline: {e}[/]")

if __name__ == "__main__":
    # Garante suporte a event loop assíncrono no Windows (evita erros de loop em subprocessos)
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
