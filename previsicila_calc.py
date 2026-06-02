import sys
import math
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, FloatPrompt, IntPrompt
from rich.align import Align

console = Console()

def print_banner():
    banner = """
[bold magenta]┌────────────────────────────────────────────────────────┐[/]
[bold magenta]│[/]   [bold cyan]PREVISICILA[/] - Financial & Tax Engine for Startups      [bold magenta]│[/]
[bold magenta]│[/]   [bold white]Valuation, Predictable Revenue & Reforma Tributária[/]  [bold magenta]│[/]
[bold magenta]└────────────────────────────────────────────────────────┘[/]
    """
    console.print(Align.center(banner))

def menu_principal():
    print_banner()
    table = Table(title="Selecione o Módulo de Cálculo", border_style="magenta", show_header=False)
    table.add_row("[bold cyan]1[/]", "🧮 Valuation pelo Método Venture Capital (VC)")
    table.add_row("[bold cyan]2[/]", "📈 Unit Economics & Renda Previsível (SaaS)")
    table.add_row("[bold cyan]3[/]", "⚖️ Simulador Tributário pós-Reforma (IBS/CBS)")
    table.add_row("[bold cyan]4[/]", "🧑‍🌾 Cooperativa Orgânica (Stardew Commons)")
    table.add_row("[bold cyan]5[/]", "🚪 Sair")
    console.print(Align.center(table))

def run_valuation_vc():
    console.clear()
    console.print(Panel("[bold cyan]🧮 CÁLCULO DE VALUATION - MÉTODO VENTURE CAPITAL (VC)[/]\n"
                        "Ideal para rodadas de captação Early-Stage (Anjo, Pré-Seed, Seed).\n"
                        "Mapeia o valor da startup com base na projeção de saída (Exit).", border_style="cyan"))
    
    try:
        investimento = FloatPrompt.ask("[bold white]Quanto capital você deseja captar hoje (R$)[/]")
        exit_revenue = FloatPrompt.ask("[bold white]Qual a Receita Anual projetada para o Ano 5 (R$)[/]")
        net_margin = FloatPrompt.ask("[bold white]Qual a Margem Líquida estimada para o Ano 5 (%) (ex: 20)[/]") / 100.0
        multiple = FloatPrompt.ask("[bold white]Qual o Múltiplo de Receita ou P/E de saída esperado (ex: 10)[/]")
        target_moic = FloatPrompt.ask("[bold white]Qual o retorno esperado pelo investidor (MOIC) (ex: 10 para 10x)[/]")
        
        # 1. Terminal Value
        net_income_y5 = exit_revenue * net_margin
        terminal_value = net_income_y5 * multiple
        
        # 2. Post-Money Valuation
        post_money = terminal_value / target_moic
        
        # 3. Pre-Money Valuation
        pre_money = post_money - investimento
        
        # 4. Diluição
        diluicao = (investimento / post_money) * 100
        
        # Exibe Resultados
        res_table = Table(title="[bold green]📊 Resultado da Rodada e Valuation[/]", show_header=True, header_style="bold green")
        res_table.add_column("Métrica", style="cyan")
        res_table.add_column("Valor Calculado", style="white")
        
        res_table.add_row("Lucro Líquido Projetado (Ano 5)", f"R$ {net_income_y5:,.2f}")
        res_table.add_row("Terminal Value (Exit Est.)", f"R$ {terminal_value:,.2f}")
        res_table.add_row("Post-Money Valuation", f"R$ {post_money:,.2f}")
        res_table.add_row("Pre-Money Valuation", f"R$ {pre_money:,.2f}")
        res_table.add_row("Diluição do Investidor na Rodada", f"{diluicao:.2f}%")
        
        console.print("\n")
        console.print(Align.center(res_table))
        
        # Alerta sobre diluição excessiva
        if diluicao > 30:
            console.print("\n[bold yellow]⚠️ ALERTA: Diluição acima de 30% nesta rodada! Investidores de VC geralmente preferem rodadas iniciais com diluição entre 10% e 20% para evitar desincentivo dos founders.[/]")
        else:
            console.print("\n[bold green]✅ Estrutura de diluição saudável! Founders retêm controle robusto para futuras rodadas (Seed/Series A).[/]")
            
    except Exception as e:
        console.print(f"[bold red]Erro nos cálculos: {e}[/]")
    
    Prompt.ask("\nPressione Enter para voltar ao menu principal...")

def run_unit_economics():
    console.clear()
    console.print(Panel("[bold cyan]📈 UNIT ECONOMICS & RENDA PREVISÍVEL[/]\n"
                        "Analisa a tração, a saúde do modelo de recorrência (SaaS) e prevê o crescimento.", border_style="cyan"))
    
    try:
        mrr = FloatPrompt.ask("[bold white]Qual o seu MRR (Monthly Recurring Revenue) atual (R$)[/]")
        arpu = FloatPrompt.ask("[bold white]Qual o Ticket Médio Mensal por cliente (ARPU) (R$)[/]")
        cac = FloatPrompt.ask("[bold white]Qual o seu CAC (Custo de Aquisição de Cliente) (R$)[/]")
        churn = FloatPrompt.ask("[bold white]Qual a taxa de Churn mensal de clientes (%) (ex: 2.5)[/]") / 100.0
        exp_rate = FloatPrompt.ask("[bold white]Qual a taxa de expansão mensal de receita (%) (ex: 1.5)[/]") / 100.0
        
        # 1. ARR
        arr = mrr * 12
        
        # 2. Lifetime (Tempo de Vida do Cliente em meses)
        lifetime_months = 1.0 / churn if churn > 0 else float('inf')
        
        # 3. LTV
        ltv = arpu * lifetime_months
        
        # 4. LTV/CAC Ratio
        ltv_cac = ltv / cac if cac > 0 else float('inf')
        
        # 5. CAC Payback Period
        payback = cac / arpu if arpu > 0 else float('inf')
        
        # 6. SaaS Quick Ratio
        # Assumindo nova receita de aquisição de ex: 15% do MRR atual para a simulação do Quick Ratio
        nova_receita_est = mrr * 0.15
        receita_churn_est = mrr * churn
        receita_exp_est = mrr * exp_rate
        quick_ratio = (nova_receita_est + receita_exp_est) / receita_churn_est if receita_churn_est > 0 else float('inf')
        
        # Exibe Resultados
        res_table = Table(title="[bold green]📊 Métricas de Unit Economics[/]", show_header=True, header_style="bold green")
        res_table.add_column("Métrica de Tração", style="cyan")
        res_table.add_column("Valor Atual/Calculado", style="white")
        
        res_table.add_row("ARR (Faturamento Recorrente Anual)", f"R$ {arr:,.2f}")
        res_table.add_row("Customer Lifetime (Tempo de Vida)", f"{lifetime_months:.1f} meses" if lifetime_months != float('inf') else "Infinito")
        res_table.add_row("LTV (Lifetime Value)", f"R$ {ltv:,.2f}")
        res_table.add_row("Relação LTV / CAC", f"{ltv_cac:.2f}x (Alvo ideal > 3x)")
        res_table.add_row("CAC Payback Period", f"{payback:.1f} meses (Alvo ideal < 12 meses)")
        res_table.add_row("Quick Ratio Recorrente Est.", f"{quick_ratio:.2f}x (Alvo ideal > 2.0x)")
        
        console.print("\n")
        console.print(Align.center(res_table))
        
        # Recomendações
        if ltv_cac < 3:
            console.print("[bold yellow]⚠️ Atenção: Relação LTV/CAC abaixo do ideal de 3x. Considere reduzir custos de marketing (CAC) ou aumentar o LTV diminuindo o churn ou aumentando o ticket.[/]")
        else:
            console.print("[bold green]🔥 Excelente eficiência de captação! Sua relação LTV/CAC é saudável e propícia para aceleração de vendas.[/]")
            
    except Exception as e:
        console.print(f"[bold red]Erro nos cálculos: {e}[/]")
        
    Prompt.ask("\nPressione Enter para voltar ao menu principal...")

def run_tax_reform():
    console.clear()
    console.print(Panel("[bold cyan]⚖️ SIMULADOR TRIBUTÁRIO - REFORMA TRIBUTÁRIA BRASILEIRA (IBS/CBS)[/]\n"
                        "Demonstra como o novo modelo de IVA Dual elimina o efeito cascata e beneficia\n"
                        "startups SaaS, especialmente em vendas corporativas (B2B).", border_style="cyan"))
    
    try:
        console.print("[bold white]Escolha o modelo de atuação da sua startup:[/]")
        console.print("1) [cyan]B2B SaaS[/] (Clientes corporativos que recolhem tributos no Lucro Real)")
        console.print("2) [cyan]B2C / B2B PMEs[/] (Clientes finais ou empresas do Simples que não se creditam)")
        modelo_idx = Prompt.ask("Selecione", choices=["1", "2"], default="1")
        
        faturamento = FloatPrompt.ask("[bold white]Faturamento ou Preço Base analisado (R$)[/]")
        
        # 1. Regime Antigo (Cumulativo / PIS + COFINS + ISS)
        # Assumindo PIS/COFINS de 3.65% e ISS médio de 3%
        aliquota_antiga = 0.0665  # 6.65%
        imposto_antigo = faturamento * aliquota_antiga
        net_antigo = faturamento - imposto_antigo
        
        # No regime antigo, clientes corporativos B2B PAGAVAM R$ faturamento e não tinham direito a crédito de ISS/PIS/COFINS (no modelo cumulativo comum).
        custo_real_cliente_antigo = faturamento
        
        # 2. Regime Pós-Reforma (CBS + IBS = IVA Dual de ~26.5%)
        # A cobrança é "por fora" ou inclusa. Assumindo a alíquota padrão estimada de 26.5%
        aliquota_nova = 0.265
        imposto_novo = faturamento * aliquota_nova
        
        # Se for B2B SaaS (Regime do Lucro Real no cliente)
        if modelo_idx == "1":
            # O cliente B2B recupera 100% do IVA Dual (IBS/CBS) pago na nota!
            credito_cliente = imposto_novo
            custo_real_cliente_novo = (faturamento + imposto_novo) - credito_cliente
            neutralidade = "100% Neutro (Cliente recupera todo o imposto como crédito fiscal!)"
        else:
            credito_cliente = 0.0
            custo_real_cliente_novo = faturamento + imposto_novo
            neutralidade = "Sem crédito (Consumidor final assume toda a carga tributária)"
            
        # Tabela Comparativa
        comp_table = Table(title="[bold green]⚖️ Impacto Tributário Comparativo[/]", show_header=True, header_style="bold green")
        comp_table.add_column("Métrica Fiscal", style="cyan")
        comp_table.add_column("Modelo Antigo (PIS/COFINS/ISS)", style="yellow")
        comp_table.add_column("Modelo Pós-Reforma (IBS/CBS Dual)", style="green")
        
        comp_table.add_row("Preço Base do Serviço", f"R$ {faturamento:,.2f}", f"R$ {faturamento:,.2f}")
        comp_table.add_row("Alíquota Aplicada", f"{(aliquota_antiga*100):.2f}% (Média)", f"{(aliquota_nova*100):.2f}% (Estimada)")
        comp_table.add_row("Valor do Imposto Emitido", f"R$ {imposto_antigo:,.2f}", f"R$ {imposto_novo:,.2f}")
        comp_table.add_row("Crédito Fiscal Gerado p/ Cliente B2B", "R$ 0.00 (Efeito Cascata)", f"R$ {credito_cliente:,.2f}")
        comp_table.add_row("[bold white]Custo Real Efetivo para o Cliente[/]", f"[bold yellow]R$ {custo_real_cliente_antigo:,.2f}[/]", f"[bold green]R$ {custo_real_cliente_novo:,.2f}[/]")
        
        console.print("\n")
        console.print(Align.center(comp_table))
        
        # Análise Educativa
        console.print("\n[bold cyan]💡 ANÁLISE ESTRATÉGICA PREVISICILA PÓS-REFORMA:[/]")
        if modelo_idx == "1":
            console.print("👉 [bold green]A REFORMA VALE MUITO A PENA PARA O SEU NEGÓCIO![/] Por conta do creditamento imediato de IBS/CBS, o seu cliente B2B que "
                          "está no Lucro Real pode comprar sua solução SaaS e deduzir integralmente os 26.5% de IBS/CBS contra os impostos dele. "
                          "Isso significa que, mesmo com a alíquota nominal maior, o [bold white]custo de aquisição líquido para grandes empresas é exatamente o mesmo[/], "
                          "enquanto sua startup se beneficia de insumos e aquisições 100% creditáveis de seus próprios fornecedores! O efeito cascata sumiu.")
        else:
            console.print("👉 [bold yellow]DESAFIO DE PRECIFICAÇÃO NO B2C:[/] Para vendas a consumidores finais (B2C), o cliente não consegue recuperar o crédito de "
                          "IBS/CBS de 26.5%. Portanto, startups B2C precisarão ser extremamente eficientes ou analisar a manutenção no Simples Nacional para reduzir o impacto, "
                          "ou repassar gradativamente o imposto, otimizando o LTV.")
            
    except Exception as e:
        console.print(f"[bold red]Erro nos cálculos: {e}[/]")
        
    Prompt.ask("\nPressione Enter para voltar ao menu principal...")

def run_stardew_commons():
    console.clear()
    console.print(Panel("[bold green]🧑‍🌾 COOPERATIVA ORGÂNICA - MODELO STARDEW COMMONS[/]\n"
                        "Simula a separação da Camada Financeira (Money Layer) da Camada Social.\n"
                        "Mapeia a economia de reputação baseada em Community Bundles.", border_style="green"))
    
    try:
        console.print("[bold white]Selecione a escala do Community Bundle cooperativo:[/]")
        console.print("1) [cyan]Pequeno[/] (ex: Integração de layout ou revisão de código simples)")
        console.print("2) [cyan]Médio[/] (ex: Desenvolvimento de MVP ou modelagem de infraestrutura)")
        console.print("3) [cyan]Grande[/] (ex: Auditoria de segurança total ou lançamento conjunto)")
        bundle_scale = Prompt.ask("Selecione", choices=["1", "2", "3"], default="1")
        
        # Mapeamentos
        if bundle_scale == "1":
            horas_necessarias = 15
            valor_mercado_est = 2500.0
            Hearts_multiplicador = 1.0
        elif bundle_scale == "2":
            horas_necessarias = 50
            valor_mercado_est = 10000.0
            Hearts_multiplicador = 1.5
        else:
            horas_necessarias = 120
            valor_mercado_est = 28000.0
            Hearts_multiplicador = 2.0
            
        membros_contribuindo = IntPrompt.ask("[bold white]Quantos cooperados participarão da entrega?[/]", default=3)
        custo_medio_hora = FloatPrompt.ask("[bold white]Custo médio de mercado da hora técnica (R$)[/]", default=150.0)
        
        # Cálculos de Economia e Reputação
        custo_real_est_mercado = horas_necessarias * custo_medio_hora
        capital_financeiro_preservado = custo_real_est_mercado  # Preservado na Money Layer!
        
        # Geração de corações e reputação na camada social
        coracoes_gerados_total = (horas_necessarias * 10) * Hearts_multiplicador
        coracoes_por_membro = coracoes_gerados_total / membros_contribuindo
        
        # Exibe Resultados
        res_table = Table(title="[bold green]🌾 Resultados do Simulador Cooperativo[/]", show_header=True, header_style="bold green")
        res_table.add_column("Métrica da Economia Dual", style="cyan")
        res_table.add_column("Money Layer (Financeira)", style="yellow")
        res_table.add_column("Stardew Commons (Social)", style="green")
        
        res_table.add_row("Custo Estimado de Mercado", f"R$ {custo_real_est_mercado:,.2f}", "N/A (Não-monetário)")
        res_table.add_row("Caixa Preservado na Startup", f"R$ {capital_financeiro_preservado:,.2f} ✅", "N/A")
        res_table.add_row("Reputação Gerada (Hearts Total)", "R$ 0.00 (Intangível)", f"{coracoes_gerados_total:.0f} ❤️")
        res_table.add_row("Média de Reputação por Membro", "N/A", f"{coracoes_por_membro:.1f} ❤️ / cooperado")
        
        console.print("\n")
        console.print(Align.center(res_table))
        
        # Conclusão Visionária
        console.print("\n[bold cyan]💡 ENGENHARIA COOPERATIVA STARDEW COMMONS:[/]")
        console.print("👉 [bold green]CAIXA PRESERVADO NA MONEY LAYER![/] Ao utilizar a cooperação orgânica, a startup "
                      f"concluiu uma entrega avaliada em [bold white]R$ {custo_real_est_mercado:,.2f}[/] sem gastar "
                      "um único centavo de seu saldo fiduciário. Esse caixa fica 100% blindado para contratações externas inevitáveis ou marketing.\n"
                      "👉 [bold green]RELAÇÃO E CONFIANÇA FORTALECIDAS![/] Em vez de uma transação comercial fria, os cooperados acumularam "
                      f"[bold white]{coracoes_gerados_total:.0f} ❤️ de reputação[/]. Isso atesta o nível de confiança mútua e engajamento deles "
                      "para futuras rodadas de sobras (dividendos cooperativos) e votações de governança. É o modelo Stardew Valley operando em escala de mercado!")
                      
    except Exception as e:
        console.print(f"[bold red]Erro na simulação: {e}[/]")
        
    Prompt.ask("\nPressione Enter para voltar ao menu principal...")

def main():
    while True:
        console.clear()
        menu_principal()
        opcao = Prompt.ask("\n[bold magenta]Selecione uma opção[/]", choices=["1", "2", "3", "4", "5"], default="1")
        
        if opcao == "1":
            run_valuation_vc()
        elif opcao == "2":
            run_unit_economics()
        elif opcao == "3":
            run_tax_reform()
        elif opcao == "4":
            run_stardew_commons()
        elif opcao == "5":
            console.print("\n[bold green]Previsicila desligando. Bons negócios e ótimos valuations![/]\n")
            break

if __name__ == "__main__":
    main()
