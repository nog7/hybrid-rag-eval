"""Gera 5 PDFs corporativos estilizados em português para o corpus de avaliação."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


@dataclass(frozen=True)
class SectionSpec:
    code: str
    heading: str
    paragraphs: tuple[str, ...]
    callout: tuple[str, str] | None = None
    table: tuple[list[str], list[list[str]]] | None = None


@dataclass(frozen=True)
class DocumentSpec:
    filename: str
    doc_code: str
    category: str
    title: str
    subtitle: str
    accent_hex: str
    effective_date: str
    owner: str
    version: str
    summary_intro: str
    sections: tuple[SectionSpec, ...]
    footer_note: str


DOCUMENTS: tuple[DocumentSpec, ...] = (
    DocumentSpec(
        filename="contrato_msa_2026.pdf",
        doc_code="MSA-2026-BR",
        category="CONTRATO MASTER DE SERVIÇOS SAAS",
        title="Contrato Master de Prestação de Serviços em Nuvem (MSA-2026)",
        subtitle="Termos Comerciais, Pagamento, Vigência, Limitação de Responsabilidade e Foro",
        accent_hex="#0F2942",
        effective_date="01/01/2026",
        owner="Diretoria Jurídica e Comercial · Vértice Cloud Sistemas Ltda.",
        version="2026.1",
        summary_intro=(
            "Este Contrato Master de Prestação de Serviços (MSA-2026) rege a contratação da "
            "plataforma corporativa de dados e IA da Vértice Cloud Sistemas Ltda. (CNPJ "
            "42.819.305/0001-84) por clientes pessoa jurídica no Brasil e no exterior."
        ),
        sections=(
            SectionSpec(
                code="CL-2.1",
                heading="Escopo dos Serviços e Usuários Autorizados",
                paragraphs=(
                    "Nos termos da cláusula CL-2.1, a Vértice Cloud concede ao Cliente licença não "
                    "exclusiva e intransferível para acesso ao ambiente de produção exclusivamente "
                    "para operações internas do negócio.",
                    "A alocação de assentos contratados é auditada trimestralmente, e contas de "
                    "consultores terceirizados ou prestadores externos exigem aprovação prévia por "
                    "escrito do administrador de segurança do Cliente antes do provisionamento.",
                ),
            ),
            SectionSpec(
                code="CL-4.2",
                heading="Condições de Pagamento, Juros e Suspensão por Inadimplência",
                paragraphs=(
                    "Nos termos da cláusula CL-4.2, todas as faturas incontroversas têm vencimento "
                    "em 30 dias corridos a partir da emissão (Net 30), pagáveis via boleto "
                    "bancário, PIX corporativo ou transferência TED/WIRE.",
                    "Saldos em atraso sofrem incidência de multa moratória de 2% acrescida de "
                    "juros de 1,5% ao mês pro rata die. A suspensão técnica da conta somente "
                    "pode ocorrer após 45 dias corridos de inadimplência e mediante envio prévio "
                    "de duas notificações formais com intervalo mínimo de 10 dias úteis.",
                ),
                table=(
                    ["Parâmetro Financeiro", "Regra Contratual (CL-4.2)"],
                    [
                        ["Prazo padrão de pagamento", "30 dias corridos (Net 30)"],
                        ["Multa e juros de mora", "Multa de 2% + juros de 1,5% ao mês"],
                        ["Gatilho mínimo para suspensão", "45 dias corridos em atraso"],
                        [
                            "Notificações obrigatórias",
                            "2 avisos formais espaçados em 10 dias úteis",
                        ],
                    ],
                ),
            ),
            SectionSpec(
                code="CL-7.3",
                heading="Vigência, Renovação Automática e Aviso Prévio de Rescisão",
                paragraphs=(
                    "Nos termos da cláusula CL-7.3, a vigência inicial é de 12 meses contados da "
                    "Data Efetiva, renovando-se automaticamente por períodos sucessivos de 12 "
                    "meses, salvo envio de notificação formal de não renovação com antecedência "
                    "mínima de 60 dias corridos antes da data de aniversário do contrato.",
                    "A rescisão motivada por descumprimento relevante exige notificação formal "
                    "detalhando a infração e concessão de prazo de cura de 30 dias corridos antes "
                    "do encerramento definitivo.",
                ),
                callout=(
                    "ATENÇÃO CONTRATUAL",
                    "Pedidos de cancelamento enviados com menos de 60 dias corridos da renovação "
                    "não interrompem o ciclo subsequente, exceto em caso de rescisão motivada.",
                ),
            ),
            SectionSpec(
                code="CL-9.4",
                heading="Teto de Responsabilidade Civil e Super-Cap",
                paragraphs=(
                    "Nos termos da cláusula CL-9.4, a responsabilidade civil agregada de cada "
                    "parte por danos diretos fica limitada ao valor total de mensalidades pagas ou "
                    "devidas pelo Cliente nos 12 meses imediatamente anteriores ao evento danoso.",
                    "Aplica-se um super-cap equivalente a 2x o valor anual do contrato "
                    "exclusivamente em hipóteses de violação de confidencialidade ou vazamento não "
                    "autorizado de dados pessoais decorrente de dolo ou culpa grave comprovada.",
                ),
            ),
            SectionSpec(
                code="CL-11.1",
                heading="Lei Aplicável, Mediação Executiva e Arbitragem",
                paragraphs=(
                    "Nos termos da cláusula CL-11.1, este Contrato é regido pelas leis da "
                    "República Federativa do Brasil, elegendo-se a Câmara Brasil-Canadá "
                    "(CAM-CCBC) em São Paulo para resolução de controvérsias.",
                    "Antes de instaurar procedimento arbitral formal, os patrocinadores executivos "
                    "de ambas as partes devem cumprir janela obrigatória de negociação direta de "
                    "15 dias úteis de boa-fé.",
                ),
            ),
        ),
        footer_note=(
            "Vértice Cloud Sistemas Ltda. · MSA-2026-BR · Documento Contratual Confidencial"
        ),
    ),
    DocumentSpec(
        filename="politica_reembolso_cobranca.pdf",
        doc_code="POL-FIN-2026",
        category="POLÍTICA FINANCEIRA E FATURAMENTO",
        title="Política de Reembolso, Créditos de SLA e Faturamento",
        subtitle="Regras de Estorno, Downgrades, Créditos por Indisponibilidade e Contestação",
        accent_hex="#0D4F5C",
        effective_date="15/01/2026",
        owner="Controladoria e Operações Financeiras · Vértice Cloud",
        version="2026.2",
        summary_intro=(
            "Esta política estabelece critérios objetivos e auditáveis para pedidos de reembolso, "
            "redução de licenças no meio do ciclo, concessão de créditos por falha de SLA, "
            "contestação de faturas e emissão de notas fiscais com isenção tributária."
        ),
        sections=(
            SectionSpec(
                code="POL-REF-07",
                heading="Elegibilidade para Reembolso Integral de Assinaturas",
                paragraphs=(
                    "A política POL-REF-07 regulamenta pedidos de reembolso de planos SaaS anuais "
                    "e mensais. Assinaturas anuais pré-pagas têm direito a reembolso integral de "
                    "100% somente quando canceladas em até 14 dias corridos da ativação inicial e "
                    "com consumo inferior a 500 chamadas de API.",
                    "Planos mensais não são reembolsáveis após o início do ciclo de faturamento, "
                    "exceto nos casos comprovados de cobrança em duplicidade ou erro sistêmico de "
                    "faturamento.",
                ),
            ),
            SectionSpec(
                code="POL-REF-12",
                heading="Redução de Licenças e Downgrade no Meio da Vigência",
                paragraphs=(
                    "A política POL-REF-12 determina que reduções de assentos ou migrações para "
                    "planos inferiores durante a vigência contratual não geram estorno em "
                    "dinheiro.",
                    "O saldo proporcional não utilizado é convertido em crédito em conta, "
                    "abatido automaticamente na próxima fatura de renovação e válido por 12 meses "
                    "a partir da data de emissão.",
                ),
            ),
            SectionSpec(
                code="POL-CRD-14",
                heading="Tabela de Créditos de Serviço por Indisponibilidade de SLA",
                paragraphs=(
                    "A política POL-CRD-14 define os créditos mensais de disponibilidade para "
                    "clientes Enterprise. Disponibilidade mensal abaixo de 99,90% até 99,50% gera "
                    "crédito de 10% na mensalidade; entre 99,49% e 99,00% gera crédito de 25%; e "
                    "abaixo de 99,00% garante crédito de 50%.",
                    "Para receber o benefício, o Cliente deve abrir chamado formal de solicitação "
                    "de crédito em até 30 dias corridos após o fechamento do mês afetado.",
                ),
                table=(
                    ["Disponibilidade Mensal Medida", "Crédito Aplicado (POL-CRD-14)"],
                    [
                        ["99,90% a 99,50%", "10% da fatura mensal"],
                        ["99,49% a 99,00%", "25% da fatura mensal"],
                        ["Abaixo de 99,00%", "50% da fatura mensal"],
                        ["Prazo limite de abertura de chamado", "30 dias corridos após o mês"],
                    ],
                ),
            ),
            SectionSpec(
                code="POL-INV-03",
                heading="Procedimento de Contestação de Faturas",
                paragraphs=(
                    "A política POL-INV-03 exige que qualquer contestação de item faturado seja "
                    "notificada por escrito para financeiro-disputas@verticecloud.example em até "
                    "15 dias úteis após o recebimento da fatura.",
                    "Os valores incontroversos permanecem exigíveis na data original enquanto a "
                    "Controladoria audita e responde a parcela contestada em até 10 dias úteis.",
                ),
            ),
            SectionSpec(
                code="POL-TAX-09",
                heading="Certificados de Isenção e Retenção Tributária",
                paragraphs=(
                    "A política POL-TAX-09 estabelece que regimes especiais ou isenções "
                    "tributárias (incluindo retenções de ISS, PIS/COFINS ou certificados de "
                    "isenção internacional) passam a valer apenas de forma prospectiva após envio "
                    "do comprovante válido no portal fiscal e validação pela equipe tributária.",
                    "Ajustes fiscais retroativos ficam estritamente limitados a notas fiscais "
                    "emitidas nos últimos 90 dias corridos.",
                ),
            ),
        ),
        footer_note="Vértice Cloud Sistemas Ltda. · POL-FIN-2026 · Política Financeira Oficial",
    ),
    DocumentSpec(
        filename="runbook_sla_incidentes.pdf",
        doc_code="OPS-SLA-2026",
        category="SLA E RUNBOOK DE INCIDENTES EM PRODUÇÃO",
        title="Acordo de Nível de Serviço (SLA) e Runbook de Incidentes",
        subtitle="Metas de Disponibilidade, Severidades, Escalonamento On-Call e Recuperação",
        accent_hex="#7A1F2B",
        effective_date="01/02/2026",
        owner="Engenharia de Confiabilidade (SRE) · Vértice Cloud",
        version="2026.3",
        summary_intro=(
            "Este documento consolida os compromissos de disponibilidade por plano, os critérios "
            "objetivos de classificação de incidentes em produção, a matriz de acionamento "
            "on-call e as metas de continuidade de negócios (RTO e RPO)."
        ),
        sections=(
            SectionSpec(
                code="SLA-T1",
                heading="Meta de Disponibilidade do Plano Enterprise",
                paragraphs=(
                    "Sob o nível SLA-T1, a Vértice Cloud compromete-se com disponibilidade mensal "
                    "de 99,95% para os endpoints críticos de ingestão e consulta em arquitetura "
                    "multi-zona.",
                    "Janelas de manutenção programada realizadas aos domingos entre 02h00 e 04h00 "
                    "UTC, comunicadas com antecedência mínima de 72 horas, são excluídas do "
                    "cálculo de indisponibilidade.",
                ),
            ),
            SectionSpec(
                code="SLA-T2",
                heading="Meta de Disponibilidade do Plano Growth",
                paragraphs=(
                    "Sob o nível SLA-T2, ambientes do plano Growth contam com compromisso de "
                    "99,50% de disponibilidade mensal e atendimento comercial de segunda a "
                    "sexta-feira, das 08h00 às 20h00 BRT.",
                    "Salas dedicadas de crise (war rooms) e canais diretos de engenharia são "
                    "exclusivos de contas Enterprise SLA-T1.",
                ),
            ),
            SectionSpec(
                code="SEV-1",
                heading="Protocolo de Incidente Crítico em Produção",
                paragraphs=(
                    "A severidade SEV-1 abrange indisponibilidade total das APIs principais, "
                    "corrupção confirmada de dados ou incidente ativo de segurança multi-tenant.",
                    "O tempo de primeira resposta é de 15 minutos em regime 24x7, um Comandante "
                    "de Incidente deve ser designado em até 20 minutos e atualizações na página "
                    "pública de status são publicadas a cada 30 minutos até a normalização. Um "
                    "relatório formal de causa raiz (RCA) é entregue em até 5 dias úteis.",
                ),
                table=(
                    ["Severidade", "Primeira Resposta", "Cadência de Status", "Prazo de RCA"],
                    [
                        [
                            "SEV-1 (Crítico)",
                            "15 minutos (24x7)",
                            "A cada 30 minutos",
                            "5 dias úteis",
                        ],
                        ["SEV-2 (Degradado)", "1 hora", "A cada 2 horas", "10 dias úteis"],
                    ],
                ),
            ),
            SectionSpec(
                code="SEV-2",
                heading="Performance Degradada ou Indisponibilidade Parcial",
                paragraphs=(
                    "A severidade SEV-2 caracteriza-se por taxa de erro acima de 2% ou latência "
                    "p95 superior a 3.000 milissegundos por mais de 10 minutos consecutivos, sem "
                    "queda completa do serviço.",
                    "O tempo máximo de primeira resposta é de 1 hora, com comunicados de progresso "
                    "emitidos a cada 2 horas até o retorno das métricas para dentro dos limites "
                    "de SLO.",
                ),
            ),
            SectionSpec(
                code="RUN-ESC-04",
                heading="Matriz de Escalonamento de Plantão (On-Call)",
                paragraphs=(
                    "O procedimento RUN-ESC-04 determina que o engenheiro de plantão primário "
                    "reconheça alertas no PagerDuty em até 10 minutos.",
                    "Alertas não reconhecidos escalam automaticamente para o plantonista "
                    "secundário no minuto 10 e para o Gerente de Engenharia no minuto 20. Em "
                    "incidentes SEV-1 com duração superior a 2 horas, o VP de Engenharia e o Líder "
                    "de Sucesso do Cliente entram obrigatoriamente na sala de crise.",
                ),
            ),
            SectionSpec(
                code="RUN-DR-08",
                heading="Objetivos de Recuperação de Desastres (RTO e RPO)",
                paragraphs=(
                    "O procedimento RUN-DR-08 define Objetivo de Tempo de Recuperação (RTO) de "
                    "4 horas e Objetivo de Ponto de Recuperação (RPO) de 15 minutos em cenários "
                    "de failover regional completo.",
                    "Snapshots replicados entre regiões de bancos relacionais e storage de objetos "
                    "são validados trimestralmente em exercícios automatizados de game-day.",
                ),
            ),
        ),
        footer_note="Vértice Cloud Sistemas Ltda. · OPS-SLA-2026 · Runbook Operacional SRE",
    ),
    DocumentSpec(
        filename="adendo_lgpd_seguranca.pdf",
        doc_code="DPA-LGPD-2026",
        category="PROTEÇÃO DE DADOS (LGPD) E SEGURANÇA",
        title="Adendo de Proteção de Dados (LGPD/DPA) e Segurança da Informação",
        subtitle="Residência de Dados, Notificação de Incidentes, Suboperadores e Criptografia",
        accent_hex="#273469",
        effective_date="10/01/2026",
        owner="Encarregado de Dados (DPO) e Segurança da Informação · Vértice Cloud",
        version="2026.1",
        summary_intro=(
            "Este Adendo de Tratamento de Dados (DPA-2026) complementa o MSA-2026 em conformidade "
            "com a Lei Geral de Proteção de Dados (Lei nº 13.709/2018 — LGPD) e normas "
            "internacionais de segurança corporativa."
        ),
        sections=(
            SectionSpec(
                code="DPA-3.2",
                heading="Residência de Dados e Restrição Regional",
                paragraphs=(
                    "Nos termos do controle DPA-3.2, clientes Enterprise podem fixar o "
                    "armazenamento primário e o processamento de inferência exclusivamente nas "
                    "regiões Brasil (southamerica-east1), Estados Unidos (us-central1) ou União "
                    "Europeia (europe-west4).",
                    "A transferência internacional de payloads documentais permanece desabilitada "
                    "por padrão, salvo ativação explícita de failover global pelo administrador no "
                    "console do tenant.",
                ),
            ),
            SectionSpec(
                code="DPA-5.1",
                heading="Prazo de Notificação de Vazamento de Dados Pessoais",
                paragraphs=(
                    "Nos termos do controle DPA-5.1, a Vértice Cloud notificará clientes afetados "
                    "sobre qualquer incidente confirmado de segurança envolvendo dados pessoais "
                    "sem atraso indevido e no prazo máximo de 48 horas após a confirmação pelo "
                    "Time de Resposta a Incidentes de Segurança (SIRT).",
                    "O comunicado formal inclui categorias de dados impactados, linha do tempo do "
                    "acesso indevido e medidas técnicas de contenção adotadas.",
                ),
                callout=(
                    "CONFORMIDADE LGPD",
                    "O prazo máximo contratual de 48 horas permite ao Controlador cumprir "
                    "tempestivamente as comunicações obrigatórias à ANPD e aos titulares.",
                ),
            ),
            SectionSpec(
                code="DPA-6.4",
                heading="Aviso Prévio para Inclusão de Novos Suboperadores",
                paragraphs=(
                    "Nos termos do controle DPA-6.4, a Vértice Cloud mantém lista pública de "
                    "suboperadores autorizados e fornece aviso prévio por escrito de no mínimo "
                    "30 dias corridos antes de habilitar um novo fornecedor com acesso a dados do "
                    "Cliente.",
                    "O Cliente pode apresentar objeção fundamentada em critérios objetivos de "
                    "proteção de dados em até 15 dias corridos após o aviso.",
                ),
            ),
            SectionSpec(
                code="SEC-KEY-02",
                heading="Padrões de Criptografia e Chaves Gerenciadas pelo Cliente (CMEK)",
                paragraphs=(
                    "O controle SEC-KEY-02 exige TLS 1.3 para todo tráfego externo em trânsito e "
                    "criptografia AES-256-GCM para índices armazenados, backups e payloads em "
                    "repouso.",
                    "Clientes Enterprise no módulo Regulado podem configurar Chaves de "
                    "Criptografia Gerenciadas pelo Cliente (CMEK) via Cloud KMS ou Azure Key "
                    "Vault, com rotação automática obrigatória a cada 90 dias.",
                ),
                table=(
                    ["Camada / Controle", "Especificação Técnica (SEC-KEY-02 / SEC-RET-09)"],
                    [
                        ["Tráfego em trânsito", "TLS 1.3 obrigatório"],
                        [
                            "Dados e índices em repouso",
                            "AES-256-GCM + opção CMEK (KMS / Key Vault)",
                        ],
                        ["Rotação de chaves CMEK", "Automática a cada 90 dias"],
                        ["Exportação pós-rescisão", "Janela garantida de 30 dias corridos"],
                        ["Expurgo definitivo", "15 dias produção / 35 dias backups"],
                    ],
                ),
            ),
            SectionSpec(
                code="SEC-RET-09",
                heading="Retenção de Dados e Expurgo Pós-Rescisão",
                paragraphs=(
                    "O controle SEC-RET-09 assegura que, após o encerramento do contrato, o "
                    "Cliente dispõe de janela de 30 dias corridos para exportar todos os "
                    "documentos indexados e registros de avaliação.",
                    "Encerrada a janela de exportação, as bases de produção passam por expurgo "
                    "criptográfico em até 15 dias corridos, e os backups criptografados expiram "
                    "automaticamente em até 35 dias corridos.",
                ),
            ),
        ),
        footer_note="Vértice Cloud Sistemas Ltda. · DPA-LGPD-2026 · Segurança e Privacidade",
    ),
    DocumentSpec(
        filename="manual_operacoes_api.pdf",
        doc_code="API-OPS-2026",
        category="MANUAL TÉCNICO DE INTEGRAÇÃO E ERROS",
        title="Manual de Operações da API e Catálogo de Códigos de Erro",
        subtitle="Limites de Ingestão, Guardrails de Citação, Idempotência, Rate Limit e Fallback",
        accent_hex="#1F2937",
        effective_date="20/02/2026",
        owner="Engenharia de Plataforma e APIs · Vértice Cloud",
        version="2026.4",
        summary_intro=(
            "Este manual técnico especifica limites operacionais dos endpoints REST de ingestão e "
            "consulta híbrida, comportamentos de degradação controlada e ações recomendadas para "
            "cada código de erro retornado pelo gateway."
        ),
        sections=(
            SectionSpec(
                code="LIM-BATCH-500",
                heading="Limites de Throughput e Tamanho de Payload na Ingestão",
                paragraphs=(
                    "A especificação LIM-BATCH-500 limita cada requisição HTTP POST de ingestão a "
                    "no máximo 500 documentos ou 15 MB por payload, o que for atingido primeiro.",
                    "Documentos individuais que excedam 250.000 caracteres devem ser particionados "
                    "previamente ou enviados de forma assíncrona pelo pipeline de URL assinada em "
                    "object storage.",
                ),
            ),
            SectionSpec(
                code="ERR-2041",
                heading="Referência de Citação Inválida Durante a Geração",
                paragraphs=(
                    "O código de erro ERR-2041 é disparado quando o modelo de linguagem retorna "
                    "uma citação entre colchetes apontando para um chunk_id inexistente na janela "
                    "de contexto recuperada.",
                    "O gateway bloqueia imediatamente a resposta, registra métrica de falha de "
                    "aterramento (grounding fault) e executa uma única retentativa determinística "
                    "com restrições reforçadas antes de recorrer à abstenção segura.",
                ),
            ),
            SectionSpec(
                code="ERR-4092",
                heading="Conflito de Chave de Idempotência (HTTP 409)",
                paragraphs=(
                    "O código de erro ERR-4092 (HTTP 409) ocorre quando o cliente reutiliza um "
                    "cabeçalho X-Idempotency-Key dentro da janela de 24 horas enviando um hash de "
                    "payload diferente do original.",
                    "Para resolver ERR-4092, a aplicação cliente deve gerar um novo identificador "
                    "UUIDv4 para o payload modificado, em vez de reenviar a chave em conflito.",
                ),
            ),
            SectionSpec(
                code="ERR-4290",
                heading="Limite de Requisições por Tenant Excedido (HTTP 429)",
                paragraphs=(
                    "O código de erro ERR-4290 (HTTP 429) indica que o tenant ultrapassou a cota "
                    "em janela deslizante de 120 requisições de consulta por minuto no plano "
                    "Growth ou 600 requisições por minuto no plano Enterprise.",
                    "Os clientes devem respeitar o cabeçalho Retry-After e aplicar backoff "
                    "exponencial com full jitter em até 5 tentativas.",
                ),
                table=(
                    ["Parâmetro de Rate Limit", "Regra Operacional (ERR-4290)"],
                    [
                        ["Cota Plano Growth", "120 requisições de consulta por minuto"],
                        ["Cota Plano Enterprise", "600 requisições de consulta por minuto"],
                        ["Cabeçalho de controle", "Retry-After (obrigatório respeitar)"],
                        ["Política de retentativa", "Backoff exponencial + full jitter (máx. 5)"],
                    ],
                ),
            ),
            SectionSpec(
                code="ERR-5108",
                heading="Timeout no Índice Vetorial e Degradação Controlada (HTTP 504)",
                paragraphs=(
                    "O código de erro ERR-5108 (HTTP 504) indica que o cálculo de similaridade "
                    "vetorial excedeu o deadline de 1.800 milissegundos.",
                    "Quando o modo de fallback degradado está habilitado, o roteador de busca "
                    "serve automaticamente resultados lexicais BM25 acompanhados do cabeçalho "
                    "X-Retrieval-Fallback: bm25, preservando a disponibilidade da consulta.",
                ),
            ),
        ),
        footer_note="Vértice Cloud Sistemas Ltda. · API-OPS-2026 · Documentação Técnica",
    ),
)


class NumberedCorporateCanvas(canvas.Canvas):
    """Canvas com cabeçalho discreto (páginas >= 2) e rodapé numerado 'Página X de Y'."""

    def __init__(self, *args: object, doc_spec: DocumentSpec, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._doc_spec = doc_spec
        self._saved_page_states: list[dict[str, object]] = []

    def showPage(self) -> None:  # noqa: N802
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int) -> None:
        page_num = self._pageNumber
        width, height = A4
        accent = colors.HexColor(self._doc_spec.accent_hex)

        self.saveState()
        # Running header on pages 2+
        if page_num > 1:
            self.setStrokeColor(colors.HexColor("#D1D5DB"))
            self.setLineWidth(0.6)
            self.line(1.8 * cm, height - 1.55 * cm, width - 1.8 * cm, height - 1.55 * cm)
            self.setFont("Helvetica-Bold", 8)
            self.setFillColor(accent)
            self.drawString(1.8 * cm, height - 1.35 * cm, self._doc_spec.doc_code)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#4B5563"))
            self.drawRightString(width - 1.8 * cm, height - 1.35 * cm, self._doc_spec.title[:70])

        # Running footer on every page
        self.setStrokeColor(colors.HexColor("#D1D5DB"))
        self.setLineWidth(0.6)
        self.line(1.8 * cm, 1.55 * cm, width - 1.8 * cm, 1.55 * cm)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#6B7280"))
        self.drawString(1.8 * cm, 1.15 * cm, self._doc_spec.footer_note)
        self.drawRightString(width - 1.8 * cm, 1.15 * cm, f"Página {page_num} de {total_pages}")
        self.restoreState()


def build_pdf(spec: DocumentSpec, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / spec.filename
    accent = colors.HexColor(spec.accent_hex)
    light_tint = colors.HexColor("#F3F6FA")
    border_gray = colors.HexColor("#CBD5E1")

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.1 * cm,
        title=spec.title,
        author="Vértice Cloud Sistemas Ltda.",
        subject=spec.category,
    )

    base = getSampleStyleSheet()
    s_badge = ParagraphStyle(
        "Badge",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=colors.white,
        leading=11,
    )
    s_title = ParagraphStyle(
        "DocTitle",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=16.5,
        leading=21,
        textColor=colors.white,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    s_subtitle = ParagraphStyle(
        "DocSubtitle",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#E2E8F0"),
    )
    s_meta = ParagraphStyle(
        "Meta",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#1F2937"),
    )
    s_intro = ParagraphStyle(
        "Intro",
        parent=base["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#334155"),
        alignment=TA_JUSTIFY,
        spaceAfter=10,
    )
    s_sec_heading = ParagraphStyle(
        "SecHeading",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        leading=15,
        textColor=accent,
        spaceBefore=12,
        spaceAfter=5,
    )
    s_body = ParagraphStyle(
        "Body",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.8,
        leading=14.5,
        textColor=colors.HexColor("#111827"),
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    s_tbl_hdr = ParagraphStyle(
        "TblHdr",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.8,
        leading=11.5,
        textColor=colors.white,
    )
    s_tbl_cell = ParagraphStyle(
        "TblCell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.6,
        leading=11.5,
        textColor=colors.HexColor("#1F2937"),
    )
    s_callout_title = ParagraphStyle(
        "CalloutTitle",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=accent,
        spaceAfter=2,
    )
    s_callout_body = ParagraphStyle(
        "CalloutBody",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.5,
        textColor=colors.HexColor("#1F2937"),
    )

    usable_width = A4[0] - 3.6 * cm
    story: list[object] = []

    # Executive header banner
    banner_content = [
        [Paragraph(f"{spec.category}  ·  {spec.doc_code}", s_badge)],
        [Paragraph(spec.title, s_title)],
        [Paragraph(spec.subtitle, s_subtitle)],
    ]
    banner = Table(banner_content, colWidths=[usable_width])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), accent),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 0.35 * cm))

    # Corporate metadata card
    meta_rows = [
        [
            Paragraph(f"<b>Código:</b> {spec.doc_code}", s_meta),
            Paragraph(f"<b>Versão:</b> {spec.version}", s_meta),
            Paragraph(f"<b>Vigência:</b> {spec.effective_date}", s_meta),
        ],
        [
            Paragraph(f"<b>Responsável:</b> {spec.owner}", s_meta),
            "",
            Paragraph("<b>Classificação:</b> Corporativo", s_meta),
        ],
    ]
    meta_table = Table(
        meta_rows,
        colWidths=[usable_width * 0.48, usable_width * 0.22, usable_width * 0.30],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 1), (1, 1)),
                ("BACKGROUND", (0, 0), (-1, -1), light_tint),
                ("BOX", (0, 0), (-1, -1), 0.7, border_gray),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, border_gray),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 0.35 * cm))
    story.append(Paragraph(spec.summary_intro, s_intro))
    story.append(HRFlowable(width="100%", thickness=0.8, color=border_gray, spaceAfter=6))

    # Sections
    for sec in spec.sections:
        block: list[object] = []
        sec_bar = Table(
            [[Paragraph(f"{sec.code} — {sec.heading}", s_sec_heading)]],
            colWidths=[usable_width],
        )
        sec_bar.setStyle(
            TableStyle(
                [
                    ("LINEBEFORE", (0, 0), (0, 0), 3.2, accent),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        block.append(sec_bar)
        block.append(Spacer(1, 0.15 * cm))

        for para in sec.paragraphs:
            block.append(Paragraph(para, s_body))

        if sec.table:
            headers, rows = sec.table
            col_count = len(headers)
            if col_count == 2:
                widths = [usable_width * 0.44, usable_width * 0.56]
            else:
                widths = [
                    usable_width * 0.18,
                    usable_width * 0.12,
                    usable_width * 0.40,
                    usable_width * 0.30,
                ]
            tbl_data = [[Paragraph(h, s_tbl_hdr) for h in headers]]
            for row in rows:
                tbl_data.append([Paragraph(cell, s_tbl_cell) for cell in row])
            tbl = Table(tbl_data, colWidths=widths, repeatRows=1)
            tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), accent),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_tint]),
                        ("BOX", (0, 0), (-1, -1), 0.6, border_gray),
                        ("INNERGRID", (0, 0), (-1, -1), 0.4, border_gray),
                        ("LEFTPADDING", (0, 0), (-1, -1), 7),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                        ("TOPPADDING", (0, 0), (-1, -1), 5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ]
                )
            )
            block.append(Spacer(1, 0.1 * cm))
            block.append(tbl)
            block.append(Spacer(1, 0.2 * cm))

        if sec.callout:
            c_title, c_body = sec.callout
            callout_tbl = Table(
                [[[Paragraph(c_title, s_callout_title), Paragraph(c_body, s_callout_body)]]],
                colWidths=[usable_width],
            )
            callout_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                        ("LINEBEFORE", (0, 0), (0, 0), 3.0, colors.HexColor("#B45309")),
                        ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#F59E0B")),
                        ("LEFTPADDING", (0, 0), (-1, -1), 10),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                        ("TOPPADDING", (0, 0), (-1, -1), 6),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            block.append(Spacer(1, 0.1 * cm))
            block.append(callout_tbl)
            block.append(Spacer(1, 0.2 * cm))

        block.append(Spacer(1, 0.2 * cm))
        story.append(KeepTogether(block))

    doc.build(
        story,
        canvasmaker=lambda *a, **kw: NumberedCorporateCanvas(*a, doc_spec=spec, **kw),
    )
    return out_path


def generate_all(output_dir: Path = Path("data/corpus")) -> list[Path]:
    return [build_pdf(spec, output_dir) for spec in DOCUMENTS]


if __name__ == "__main__":
    generated = generate_all()
    for path in generated:
        print(f"Generated {path} ({path.stat().st_size:,} bytes)")
