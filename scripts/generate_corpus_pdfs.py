"""Gera um corpus heterogêneo realista em português (8 PDFs com layouts distintos + 4 MD/TXT).

Cada documento usa uma identidade visual, tipografia e estrutura de títulos própria
(contrato jurídico em Times-Roman, política corporativa, runbook SRE com monoespaço,
adendo regulatório LGPD, manual técnico de API com JSON, playbook comercial, relatório
de auditoria ISO 27001 e guia de RH), evitando viés de template único na avaliação.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class _FooterCanvas(canvas.Canvas):
    """Rodapé discreto parametrizável por documento."""

    def __init__(
        self,
        *args: object,
        footer_left: str,
        header_right: str | None = None,
        accent_hex: str = "#1F2937",
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._footer_left = footer_left
        self._header_right = header_right
        self._accent = colors.HexColor(accent_hex)
        self._states: list[dict[str, object]] = []

    def showPage(self) -> None:  # noqa: N802
        self._states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._states)
        for state in self._states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total: int) -> None:
        w, h = A4
        self.saveState()
        if self._header_right and self._pageNumber > 1:
            self.setStrokeColor(colors.HexColor("#D1D5DB"))
            self.setLineWidth(0.5)
            self.line(1.8 * cm, h - 1.5 * cm, w - 1.8 * cm, h - 1.5 * cm)
            self.setFont("Helvetica", 7.8)
            self.setFillColor(self._accent)
            self.drawRightString(w - 1.8 * cm, h - 1.3 * cm, self._header_right)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(1.8 * cm, 1.5 * cm, w - 1.8 * cm, 1.5 * cm)
        self.setFont("Helvetica", 7.8)
        self.setFillColor(colors.HexColor("#6B7280"))
        self.drawString(1.8 * cm, 1.12 * cm, self._footer_left)
        self.drawRightString(w - 1.8 * cm, 1.12 * cm, f"Página {self._pageNumber} de {total}")
        self.restoreState()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "legal_title": ParagraphStyle(
            "LegalTitle",
            parent=base["Title"],
            fontName="Times-Bold",
            fontSize=14.5,
            leading=19,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
            spaceAfter=6,
        ),
        "legal_sub": ParagraphStyle(
            "LegalSub",
            parent=base["Normal"],
            fontName="Times-Italic",
            fontSize=9.5,
            leading=13,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#374151"),
            spaceAfter=12,
        ),
        "legal_h": ParagraphStyle(
            "LegalH",
            parent=base["Heading2"],
            fontName="Times-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#111827"),
            spaceBefore=12,
            spaceAfter=4,
        ),
        "legal_body": ParagraphStyle(
            "LegalBody",
            parent=base["Normal"],
            fontName="Times-Roman",
            fontSize=10,
            leading=14.5,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#111827"),
            spaceAfter=5,
        ),
        "sans_h": ParagraphStyle(
            "SansH",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.2,
            leading=15,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=12,
            spaceAfter=4,
        ),
        "sans_body": ParagraphStyle(
            "SansBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.6,
            leading=14,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "Bullet",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.4,
            leading=13.5,
            leftIndent=14,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=3.5,
        ),
        "code": ParagraphStyle(
            "Code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8.3,
            leading=11.5,
            textColor=colors.HexColor("#0F172A"),
            backColor=colors.HexColor("#F1F5F9"),
            borderColor=colors.HexColor("#CBD5E1"),
            borderWidth=0.6,
            borderPadding=6,
            spaceAfter=7,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.6,
            leading=11,
            textColor=colors.white,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=colors.HexColor("#1F2937"),
        ),
    }


def _make_table(
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    accent_hex: str,
    st: dict[str, ParagraphStyle],
) -> Table:
    data = [[Paragraph(h, st["tbl_hdr"]) for h in headers]] + [
        [Paragraph(c, st["tbl_cell"]) for c in r] for r in rows
    ]
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(accent_hex)),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


def _banner(
    tag: str,
    title: str,
    subtitle: str,
    accent_hex: str,
    usable_w: float,
) -> Table:
    base = getSampleStyleSheet()
    s_tag = ParagraphStyle(
        "Tag", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.white
    )
    s_t = ParagraphStyle(
        "BT",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=15.5,
        leading=19.5,
        alignment=TA_LEFT,
        textColor=colors.white,
    )
    s_sub = ParagraphStyle(
        "BS",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#E2E8F0"),
    )
    t = Table(
        [[Paragraph(tag, s_tag)], [Paragraph(title, s_t)], [Paragraph(subtitle, s_sub)]],
        colWidths=[usable_w],
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(accent_hex)),
                ("LEFTPADDING", (0, 0), (-1, -1), 13),
                ("RIGHTPADDING", (0, 0), (-1, -1), 13),
                ("TOPPADDING", (0, 0), (0, 0), 11),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 11),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    return t


def _build_msa_legal_pdf(out_dir: Path) -> Path:
    """Layout 1: Contrato jurídico clássico em Times-Roman, sem banner colorido."""
    st = _styles()
    path = out_dir / "contrato_msa_2026.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.1 * cm,
        title="Contrato Master de Prestação de Serviços em Nuvem (MSA-2026)",
    )
    story: list[object] = [
        Paragraph(
            "CONTRATO MASTER DE PRESTAÇÃO DE SERVIÇOS EM NUVEM (MSA-2026)",
            st["legal_title"],
        ),
        Paragraph(
            "Instrumento Particular · Vértice Cloud Sistemas Ltda. (CNPJ 42.819.305/0001-84) · "
            "Vigência a partir de 01/01/2026",
            st["legal_sub"],
        ),
        HRFlowable(width="100%", thickness=1.0, color=colors.HexColor("#111827"), spaceAfter=10),
        Paragraph(
            "Pelo presente instrumento particular, as partes qualificadas no Quadro Resumo "
            "celebram o Contrato Master de Prestação de Serviços SaaS (MSA-2026), regido pelas "
            "cláusulas e condições jurídicas a seguir estipuladas.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 2ª (CL-2.1) — ESCOPO DOS SERVIÇOS E USUÁRIOS AUTORIZADOS",
            st["legal_h"],
        ),
        Paragraph(
            "Nos termos da cláusula CL-2.1, a Vértice Cloud concede ao Cliente licença não "
            "exclusiva e intransferível para acesso ao ambiente de produção exclusivamente para "
            "operações internas do negócio. § 1º A alocação de assentos contratados é auditada "
            "trimestralmente, e contas de consultores terceirizados ou prestadores externos exigem "
            "aprovação prévia por escrito do administrador de segurança do Cliente antes do "
            "provisionamento.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 4ª (CL-4.2) — CONDIÇÕES DE PAGAMENTO, MORA E SUSPENSÃO", st["legal_h"]
        ),
        Paragraph(
            "Nos termos da cláusula CL-4.2, todas as faturas incontroversas têm vencimento em "
            "30 dias corridos a partir da emissão (Net 30), pagáveis via boleto bancário, PIX "
            "corporativo ou TED/WIRE. § 1º Saldos em atraso sofrem incidência de multa moratória "
            "de 2% acrescida de juros de 1,5% ao mês pro rata die. § 2º A suspensão técnica da "
            "conta somente pode ocorrer após 45 dias corridos de inadimplência e mediante envio "
            "prévio de duas notificações formais com intervalo mínimo de 10 dias úteis.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 7ª (CL-7.3) — VIGÊNCIA, RENOVAÇÃO AUTOMÁTICA E RESCISÃO", st["legal_h"]
        ),
        Paragraph(
            "Nos termos da cláusula CL-7.3, a vigência inicial é de 12 meses contados da Data "
            "Efetiva, renovando-se automaticamente por períodos sucessivos de 12 meses, salvo "
            "envio de notificação formal de não renovação com antecedência mínima de 60 dias "
            "corridos antes do aniversário contratual. § 1º A rescisão motivada por "
            "descumprimento relevante exige notificação por escrito detalhando a infração e "
            "concessão de prazo de cura de 30 dias corridos antes do encerramento definitivo.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 9ª (CL-9.4) — LIMITAÇÃO DE RESPONSABILIDADE E SUPER-CAP", st["legal_h"]
        ),
        Paragraph(
            "Nos termos da cláusula CL-9.4, a responsabilidade civil agregada de cada parte por "
            "danos diretos fica limitada ao valor total de mensalidades pagas ou devidas pelo "
            "Cliente nos 12 meses imediatamente anteriores ao evento danoso. § 1º Aplica-se um "
            "super-cap equivalente a 2x o valor anual do contrato exclusivamente em hipóteses de "
            "violação de confidencialidade ou vazamento não autorizado de dados pessoais "
            "decorrente de dolo ou culpa grave comprovada.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 11ª (CL-11.1) — LEI APLICÁVEL, MEDIAÇÃO EXECUTIVA E ARBITRAGEM",
            st["legal_h"],
        ),
        Paragraph(
            "Nos termos da cláusula CL-11.1, este Contrato é regido pelas leis da República "
            "Federativa do Brasil, elegendo-se a Câmara de Comércio Brasil-Canadá (CAM-CCBC) em "
            "São Paulo para resolução definitiva de controvérsias. § 1º Antes de instaurar "
            "procedimento arbitral formal, os patrocinadores executivos de ambas as partes devem "
            "cumprir janela obrigatória de negociação direta de 15 dias úteis de boa-fé.",
            st["legal_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud Sistemas Ltda. · MSA-2026 · Instrumento Jurídico",
            header_right="MSA-2026 — Contrato Master de Serviços",
            **kw,
        ),
    )
    return path


def _build_billing_policy_pdf(out_dir: Path) -> Path:
    """Layout 2: Política financeira moderna (numeração decimal 1., 2., 3. + tabela)."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "politica_reembolso_cobranca.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Política de Reembolso, Créditos de SLA e Faturamento",
    )
    accent = "#0D4F5C"
    story: list[object] = [
        _banner(
            "POLÍTICA FINANCEIRA CORPORATIVA · REV. 2026.2",
            "Política de Reembolso, Créditos de SLA e Faturamento",
            "Controladoria e Operações Financeiras · Aplicável a assinaturas SaaS B2B",
            accent,
            usable_w,
        ),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Elegibilidade para Reembolso Integral de Assinaturas", st["sans_h"]),
        Paragraph(
            "A diretriz POL-REF-07 regulamenta pedidos de estorno de planos SaaS anuais e "
            "mensais. Assinaturas anuais pré-pagas têm direito a reembolso integral de 100% "
            "somente quando canceladas em até 14 dias corridos da ativação inicial e com consumo "
            "inferior a 500 chamadas de API. Planos mensais não são reembolsáveis após o início "
            "do ciclo de faturamento, exceto em casos comprovados de cobrança em duplicidade ou "
            "erro sistêmico.",
            st["sans_body"],
        ),
        Paragraph("2. Redução de Licenças e Downgrade no Meio da Vigência", st["sans_h"]),
        Paragraph(
            "Conforme a regra POL-REF-12, reduções de assentos ou migrações para planos "
            "inferiores no meio do ciclo contratual não geram estorno em dinheiro. O saldo "
            "proporcional não utilizado é convertido em crédito em conta, abatido automaticamente "
            "na próxima fatura de renovação e válido por 12 meses.",
            st["sans_body"],
        ),
        Paragraph("3. Créditos de Serviço por Indisponibilidade de SLA", st["sans_h"]),
        Paragraph(
            "A tabela POL-CRD-14 define créditos mensais para clientes Enterprise quando a "
            "disponibilidade medida ficar abaixo do SLA. O pedido de crédito deve ser aberto em "
            "até 30 dias corridos após o fechamento do mês afetado.",
            st["sans_body"],
        ),
        _make_table(
            ["Disponibilidade Mensal Medida", "Crédito na Fatura (POL-CRD-14)"],
            [
                ["De 99,90% até 99,50%", "10% de crédito na mensalidade"],
                ["De 99,49% até 99,00%", "25% de crédito na mensalidade"],
                ["Abaixo de 99,00%", "50% de crédito na mensalidade"],
            ],
            [usable_w * 0.50, usable_w * 0.50],
            accent,
            st,
        ),
        Spacer(1, 0.25 * cm),
        Paragraph("4. Procedimento de Contestação de Faturas", st["sans_h"]),
        Paragraph(
            "Pela regra POL-INV-03, contestações de itens faturados devem ser enviadas por "
            "escrito para financeiro-disputas@verticecloud.example em até 15 dias úteis após o "
            "recebimento da fatura. Valores incontroversos seguem exigíveis na data original "
            "enquanto a Controladoria responde a parcela contestada em até 10 dias úteis.",
            st["sans_body"],
        ),
        Paragraph("5. Isenção e Retenção Tributária em Notas Fiscais", st["sans_h"]),
        Paragraph(
            "Pela regra POL-TAX-09, regimes especiais ou certificados de isenção tributária "
            "(incluindo ISS e PIS/COFINS) passam a valer de forma prospectiva após upload no "
            "portal fiscal e validação pela equipe tributária. Ajustes fiscais retroativos ficam "
            "limitados a notas fiscais emitidas nos últimos 90 dias corridos.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · Controladoria · Política Financeira 2026.2",
            header_right="Política de Reembolso e Faturamento",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_sre_runbook_pdf(out_dir: Path) -> Path:
    """Layout 3: Runbook operacional de SRE (checklists, severidades, escalonamento)."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "runbook_sla_incidentes.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Acordo de Nível de Serviço (SLA) e Runbook de Incidentes",
    )
    accent = "#7A1F2B"
    story: list[object] = [
        _banner(
            "ENGENHARIA DE CONFIABILIDADE (SRE) · RUNBOOK OPERACIONAL",
            "Acordo de Nível de Serviço (SLA) e Resposta a Incidentes",
            "Metas de disponibilidade, matriz de severidade, plantão on-call e continuidade (DR)",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("SLA-T1 — Compromisso de Disponibilidade Enterprise", st["sans_h"]),
        Paragraph(
            "No nível SLA-T1, a plataforma garante disponibilidade mensal de 99,95% para os "
            "endpoints críticos de ingestão e consulta em implantação multi-zona. Janelas de "
            "manutenção programada aos domingos entre 02h00 e 04h00 UTC, avisadas com 72 horas "
            "de antecedência, não entram no cálculo de indisponibilidade.",
            st["sans_body"],
        ),
        Paragraph("SLA-T2 — Compromisso de Disponibilidade Growth", st["sans_h"]),
        Paragraph(
            "No nível SLA-T2, tenants do plano Growth possuem meta mensal de 99,50% e suporte em "
            "horário comercial de segunda a sexta-feira, das 08h00 às 20h00 BRT. Salas de crise "
            "dedicadas são exclusivas de contas Enterprise SLA-T1.",
            st["sans_body"],
        ),
        Paragraph("SEV-1 — Protocolo de Incidente Crítico em Produção", st["sans_h"]),
        Paragraph(
            "A severidade SEV-1 cobre indisponibilidade total das APIs principais, corrupção "
            "confirmada de dados ou incidente ativo de segurança multi-tenant. A primeira "
            "resposta ocorre em até 15 minutos em regime 24x7, um Comandante de Incidente assume "
            "em até 20 minutos e atualizações de status saem a cada 30 minutos. O relatório de "
            "causa raiz (RCA) é entregue em até 5 dias úteis.",
            st["sans_body"],
        ),
        Paragraph("SEV-2 — Performance Degradada ou Indisponibilidade Parcial", st["sans_h"]),
        Paragraph(
            "A severidade SEV-2 é acionada quando a taxa de erro ultrapassa 2% ou a latência p95 "
            "excede 3.000 milissegundos por mais de 10 minutos consecutivos, sem queda total. A "
            "primeira resposta ocorre em até 1 hora, com boletins de acompanhamento a cada "
            "2 horas.",
            st["sans_body"],
        ),
        Paragraph("RUN-ESC-04 — Escalonamento Automático de Plantão (On-Call)", st["sans_h"]),
        Paragraph(
            "No procedimento RUN-ESC-04, o engenheiro de plantão primário deve reconhecer alertas "
            "no PagerDuty em até 10 minutos. Alertas sem reconhecimento escalam automaticamente "
            "para o plantonista secundário no minuto 10 e para o Gerente de Engenharia no minuto "
            "20. Em incidentes SEV-1 acima de 2 horas, o VP de Engenharia e o Líder de Sucesso do "
            "Cliente entram na sala de crise.",
            st["sans_body"],
        ),
        Paragraph("RUN-DR-08 — Recuperação de Desastres e Failover Regional", st["sans_h"]),
        Paragraph(
            "O procedimento RUN-DR-08 estabelece Objetivo de Tempo de Recuperação (RTO) de "
            "4 horas e Objetivo de Ponto de Recuperação (RPO) de 15 minutos para failover "
            "regional completo. Snapshots replicados entre regiões são validados trimestralmente "
            "em simulações automatizadas de game-day.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · SRE · Runbook de Incidentes 2026",
            header_right="SLA e Runbook de Incidentes",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_lgpd_dpa_pdf(out_dir: Path) -> Path:
    """Layout 4: Adendo regulatório LGPD/DPA com estrutura de Artigos e Controles."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "adendo_lgpd_seguranca.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Adendo de Proteção de Dados (LGPD/DPA) e Segurança da Informação",
    )
    accent = "#273469"
    story: list[object] = [
        _banner(
            "CONFORMIDADE LGPD (LEI Nº 13.709/2018) · DPA-2026",
            "Adendo de Proteção de Dados e Segurança da Informação",
            "Residência regional, notificação de incidentes, suboperadores, CMEK e expurgo",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("DPA-3.2 — Residência de Dados e Restrição Regional", st["sans_h"]),
        Paragraph(
            "Sob o controle DPA-3.2, clientes Enterprise podem restringir o armazenamento "
            "primário e o processamento de inferência exclusivamente às regiões Brasil "
            "(southamerica-east1), Estados Unidos (us-central1) ou União Europeia "
            "(europe-west4). A transferência internacional de payloads permanece desabilitada "
            "por padrão, salvo ativação explícita de failover global pelo administrador.",
            st["sans_body"],
        ),
        Paragraph("DPA-5.1 — Notificação de Vazamento de Dados Pessoais", st["sans_h"]),
        Paragraph(
            "Sob o controle DPA-5.1, incidentes confirmados envolvendo dados pessoais são "
            "comunicados aos clientes afetados sem atraso indevido e no prazo máximo de 48 horas "
            "após confirmação pelo SIRT, incluindo categorias afetadas, linha do tempo e medidas "
            "de contenção para apoiar comunicações à ANPD.",
            st["sans_body"],
        ),
        Paragraph("DPA-6.4 — Aviso Prévio para Novos Suboperadores", st["sans_h"]),
        Paragraph(
            "Sob o controle DPA-6.4, a inclusão de novos suboperadores com acesso a dados do "
            "Cliente é comunicada com antecedência mínima de 30 dias corridos. O Cliente dispõe "
            "de 15 dias corridos para apresentar objeção fundamentada em proteção de dados.",
            st["sans_body"],
        ),
        Paragraph("SEC-KEY-02 — Criptografia e Chaves Gerenciadas (CMEK)", st["sans_h"]),
        Paragraph(
            "O controle SEC-KEY-02 exige TLS 1.3 para tráfego externo em trânsito e criptografia "
            "AES-256-GCM para índices, backups e payloads em repouso. Clientes no módulo Regulado "
            "podem habilitar Chaves Gerenciadas pelo Cliente (CMEK) via Cloud KMS ou Azure Key "
            "Vault com rotação automática a cada 90 dias.",
            st["sans_body"],
        ),
        Paragraph("SEC-RET-09 — Retenção Pós-Rescisão e Expurgo Criptográfico", st["sans_h"]),
        Paragraph(
            "O controle SEC-RET-09 garante janela de 30 dias corridos após o encerramento do "
            "contrato para exportação integral dos documentos e logs de avaliação. Encerrada a "
            "exportação, as bases de produção sofrem expurgo criptográfico em até 15 dias "
            "corridos e backups criptografados expiram automaticamente em até 35 dias corridos.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · DPO & Segurança da Informação · DPA-2026",
            header_right="Adendo LGPD e Segurança",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_api_manual_pdf(out_dir: Path) -> Path:
    """Layout 5: Manual técnico de API com blocos Courier/JSON e códigos HTTP."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "manual_operacoes_api.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Manual de Operações da API e Catálogo de Erros",
    )
    accent = "#1F2937"
    story: list[object] = [
        _banner(
            "REFERÊNCIA DE ENGENHARIA · API GATEWAY v2026.4",
            "Manual de Operações da API e Catálogo de Códigos de Erro",
            "Limites de ingestão, idempotência, rate limiting, grounding e fallback degradado",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("LIM-BATCH-500 — Limites de Ingestão em Lote", st["sans_h"]),
        Paragraph(
            "A especificação LIM-BATCH-500 limita cada requisição HTTP POST de ingestão a no "
            "máximo 500 documentos ou 15 MB por payload, o que ocorrer primeiro. Documentos "
            "individuais acima de 250.000 caracteres devem ser enviados via pipeline assíncrono "
            "com URL assinada em object storage.",
            st["sans_body"],
        ),
        Paragraph("ERR-2041 — Citação Inválida Durante a Geração (HTTP 422)", st["sans_h"]),
        Paragraph(
            "O código ERR-2041 ocorre quando o LLM retorna uma citação entre colchetes apontando "
            "para um chunk_id inexistente na janela recuperada. O gateway bloqueia imediatamente "
            "a resposta, registra métrica de grounding fault e executa uma única retentativa "
            "determinística antes de acionar abstenção segura.",
            st["sans_body"],
        ),
        Paragraph("ERR-4092 — Conflito de Chave de Idempotência (HTTP 409)", st["sans_h"]),
        Paragraph(
            "O código ERR-4092 (HTTP 409) é retornado quando o cliente reutiliza o cabeçalho "
            "X-Idempotency-Key dentro de 24 horas enviando um payload com hash diferente. Para "
            "corrigir ERR-4092, gere um novo UUIDv4 exclusivo para o payload modificado.",
            st["sans_body"],
        ),
        Preformatted(
            'HTTP/1.1 409 Conflict\n{"error": "ERR-4092", "action": "generate_new_uuidv4"}',
            st["code"],
        ),
        Paragraph("ERR-4290 — Limite de Requisições por Tenant (HTTP 429)", st["sans_h"]),
        Paragraph(
            "O código ERR-4290 (HTTP 429) indica cota excedida em janela deslizante: 120 "
            "consultas por minuto no plano Growth ou 600 consultas por minuto no Enterprise. "
            "Clientes devem respeitar o cabeçalho Retry-After e aplicar backoff exponencial com "
            "full jitter em até 5 tentativas.",
            st["sans_body"],
        ),
        Paragraph("ERR-5108 — Timeout no Índice Vetorial e Fallback BM25 (HTTP 504)", st["sans_h"]),
        Paragraph(
            "O código ERR-5108 (HTTP 504) indica que a busca vetorial ultrapassou o deadline de "
            "1.800 milissegundos. Com fallback degradado ativo, o roteador retorna resultados "
            "lexicais BM25 com o cabeçalho X-Retrieval-Fallback: bm25.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · Engenharia de Plataforma · API-OPS-2026",
            header_right="Manual de Operações da API",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_sales_playbook_pdf(out_dir: Path) -> Path:
    """Layout 6: Playbook comercial sem códigos nos títulos (seções numeradas + bullets)."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "playbook_comercial_descontos.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Playbook Comercial, Alçadas de Desconto e PoCs",
    )
    accent = "#1E40AF"
    story: list[object] = [
        _banner(
            "DIRETORIA COMERCIAL E REVENUE OPERATIONS · 2026",
            "Playbook Comercial, Alçadas de Desconto e Provas de Conceito",
            "Governança de propostas B2B, limites de aprovação, PoCs e política de clawback",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("1. Alçadas de Aprovação de Descontos Comerciais", st["sans_h"]),
        Paragraph(
            "Toda concessão de desconto sobre a tabela pública exige registro no CRM antes do "
            "envio da proposta ao prospect, respeitando estritamente a matriz de alçadas abaixo:",
            st["sans_body"],
        ),
        _make_table(
            ["Faixa de Desconto", "Aprovador Obrigatório", "Condição Adicional"],
            [
                ["Até 10% no anual", "Executivo de Contas (AE)", "Contrato mínimo de 12 meses"],
                ["De 10,1% até 20%", "Diretor Comercial", "Justificativa de volume ou multi-ano"],
                ["Acima de 20%", "CFO + VP Comercial", "Análise prévia de margem bruta >= 72%"],
            ],
            [usable_w * 0.28, usable_w * 0.32, usable_w * 0.40],
            accent,
            st,
        ),
        Spacer(1, 0.25 * cm),
        Paragraph("2. Regras para Prova de Conceito (PoC) e Pilotos", st["sans_h"]),
        Paragraph(
            "Provas de Conceito gratuitas em ambiente sandbox têm duração máxima improrrogável "
            "de 21 dias corridos e exigem definição prévia de três critérios mensuráveis de "
            "sucesso assinados pelo sponsor técnico do cliente. Pilotos assistidos com engenharia "
            "dedicada e dados em ambiente isolado têm taxa fixa de R$ 15.000, integralmente "
            "abatida na primeira anuidade caso o contrato feche em até 45 dias após o fim da PoC.",
            st["sans_body"],
        ),
        Paragraph("3. Comissionamento e Cláusula de Clawback", st["sans_h"]),
        Paragraph(
            "A comissão comercial é paga no mês subsequente ao recebimento da primeira fatura "
            "compensada. Caso o cliente cancele o contrato ou fique inadimplente nos primeiros "
            "90 dias corridos após a ativação, aplica-se estorno integral (clawback de 100%) da "
            "comissão paga ao executivo responsável.",
            st["sans_body"],
        ),
        Paragraph("4. Cláusulas Customizadas e Revisão Jurídica (Redlines)", st["sans_h"]),
        Paragraph(
            "Qualquer alteração na minuta padrão do MSA-2026 (redlines) só pode ser enviada ao "
            "cliente após validação formal do Jurídico, com SLA interno de 3 dias úteis para "
            "contratos acima de R$ 150.000 de ACV anual.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · RevOps · Playbook Comercial Interno",
            header_right="Playbook Comercial e Alçadas",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_iso_audit_pdf(out_dir: Path) -> Path:
    """Layout 7: Relatório de auditoria interna ISO 27001 com achados AUD-2026-XX."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "relatorio_auditoria_iso27001.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Relatório de Auditoria Interna de Segurança (ISO/IEC 27001)",
    )
    accent = "#374151"
    story: list[object] = [
        _banner(
            "AUDITORIA INTERNA DE SEGURANÇA · CICLO Q1/2026",
            "Relatório de Conformidade ISO/IEC 27001 e Plano de Remediação",
            "Avaliação de controles de acesso, gestão de vulnerabilidades e imutabilidade",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("Resumo Executivo da Auditoria", st["sans_h"]),
        Paragraph(
            "A auditoria interna avaliou 93 controles do Anexo A da norma ISO/IEC 27001:2022 nos "
            "ambientes de produção e corporativo. Foram registradas zero não conformidades "
            "críticas e três achados de melhoria obrigatória detalhados abaixo.",
            st["sans_body"],
        ),
        Paragraph("AUD-2026-01 — Autenticação Multifator (MFA) e Acesso VPN", st["sans_h"]),
        Paragraph(
            "O controle AUD-2026-01 determina que 100% dos colaboradores e prestadores com "
            "acesso à VPN corporativa ou consoles cloud utilizem MFA resistente a phishing "
            "(FIDO2/WebAuthn ou chave física YubiKey), sendo proibido uso de SMS como segundo "
            "fator em contas privilegiadas.",
            st["sans_body"],
        ),
        Paragraph("AUD-2026-02 — Rotação de Credenciais de Contas de Serviço", st["sans_h"]),
        Paragraph(
            "O achado AUD-2026-02 exige que chaves estáticas de contas de serviço sejam "
            "substituídas por Workload Identity Federation sempre que possível; onde chaves "
            "ainda forem necessárias, a rotação obrigatória deve ocorrer no máximo a cada "
            "60 dias corridos, com revogação automática após 75 dias.",
            st["sans_body"],
        ),
        Paragraph("AUD-2026-03 — SLA de Correção de Vulnerabilidades Críticas (CVE)", st["sans_h"]),
        Paragraph(
            "O achado AUD-2026-03 fixa o prazo máximo de 72 horas para aplicação de patch em "
            "vulnerabilidades críticas com pontuação CVSS igual ou superior a 9,0 em serviços "
            "expostos à internet, e de 15 dias corridos para vulnerabilidades de severidade alta "
            "(CVSS entre 7,0 e 8,9).",
            st["sans_body"],
        ),
        Paragraph("AUD-2026-04 — Backups Imutáveis (WORM) e Teste de Restauração", st["sans_h"]),
        Paragraph(
            "Pelo controle AUD-2026-04, snapshots críticos de banco de dados devem permanecer "
            "protegidos por política de retenção imutável (WORM / Object Lock) por no mínimo "
            "30 dias, com teste automatizado de restauração completa executado mensalmente.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · Auditoria Interna ISO 27001 · Confidencial",
            header_right="Auditoria Interna ISO/IEC 27001",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_hr_guide_pdf(out_dir: Path) -> Path:
    """Layout 8: Guia de RH/Despesas (cria colisão realista com 'reembolso' financeiro)."""
    st = _styles()
    usable_w = A4[0] - 3.6 * cm
    path = out_dir / "guia_beneficios_rh_2026.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.0 * cm,
        bottomMargin=2.0 * cm,
        title="Guia de Pessoas, Trabalho Híbrido e Reembolso de Viagens",
    )
    accent = "#047857"
    story: list[object] = [
        _banner(
            "GENTE & CULTURA · MANUAL DO COLABORADOR 2026",
            "Guia de Benefícios, Trabalho Híbrido e Reembolso de Despesas",
            "Regras de viagens corporativas, home office, certificações técnicas e férias",
            accent,
            usable_w,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("1. Modelo de Trabalho Híbrido e Auxílio Home Office", st["sans_h"]),
        Paragraph(
            "A Vértice Cloud adota modelo híbrido flexível com presença opcional no escritório "
            "de São Paulo para times de engenharia e dois encontros presenciais trimestrais. "
            "Todos os colaboradores CLT recebem ajuda de custo mensal de R$ 250,00 para internet "
            "e energia elétrica, além de verba única de R$ 1.800,00 no onboarding para ergonomia "
            "(cadeira, suporte e monitor).",
            st["sans_body"],
        ),
        Paragraph("2. Reembolso de Despesas em Viagens Corporativas", st["sans_h"]),
        Paragraph(
            "Colaboradores em viagem a trabalho têm direito a reembolso de despesas mediante "
            "apresentação de nota fiscal eletrônica no sistema ExpenseApp em até 10 dias úteis "
            "após o retorno. Os tetos diários aprovados sem necessidade de exceção são: "
            "alimentação até R$ 140,00 por dia (sem bebidas alcoólicas) e hospedagem até "
            "R$ 480,00 por diária em capitais brasileiras.",
            st["sans_body"],
        ),
        _make_table(
            ["Categoria de Despesa (RH)", "Teto Aprovado", "Comprovação"],
            [
                ["Alimentação em viagem", "Até R$ 140,00 / dia", "NF-e no ExpenseApp"],
                ["Hospedagem em capitais", "Até R$ 480,00 / diária", "NF-e + reserva corporativa"],
                ["Auxílio home office", "R$ 250,00 / mês", "Creditado em folha"],
                ["Orçamento de certificações", "Até R$ 4.500,00 / ano", "Aprovação do gestor"],
            ],
            [usable_w * 0.36, usable_w * 0.30, usable_w * 0.34],
            accent,
            st,
        ),
        Spacer(1, 0.25 * cm),
        Paragraph("3. Orçamento Anual de Educação e Certificações Técnicas", st["sans_h"]),
        Paragraph(
            "Cada colaborador com mais de 6 meses de casa conta com verba anual individual de "
            "R$ 4.500,00 para cursos, conferências técnicas e exames de certificação em nuvem "
            "(Google Cloud, Azure, AWS ou Kubernetes), reembolsados integralmente após aprovação "
            "no exame ou conclusão do curso.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _FooterCanvas(
            *a,
            footer_left="Vértice Cloud · Gente & Cultura · Guia Interno 2026",
            header_right="Guia de Benefícios e Reembolso de Viagens",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _write_non_pdf_documents(out_dir: Path) -> list[Path]:
    """Cria 4 documentos corporativos em Markdown e texto puro (FAQ, Ata, E-mail, Preços)."""
    docs = {
        "faq_suporte_clientes.md": "\n".join(
            [
                "# Base de Conhecimento e FAQ do Suporte Técnico",
                "",
                "## Como rotacionar ou revogar uma chave de API comprometida?",
                (
                    "No console administrativo, acesse Segurança > Chaves de API e clique em "
                    '"Revogar Imediatamente". A revogação propaga em todas as regiões de borda '
                    "em até 30 segundos, encerrando qualquer requisição que tente reutilizar "
                    "o token antigo."
                ),
                "",
                "## A plataforma suporta Single Sign-On (SSO) corporativo?",
                (
                    "Sim. Contas nos planos Growth e Enterprise suportam autenticação SSO via "
                    "SAML 2.0 e OpenID Connect (OIDC), com provisionamento automático de "
                    "usuários e grupos via SCIM 2.0 compatível com Microsoft Entra ID, Okta e "
                    "Google Workspace."
                ),
                "",
                "## Por quanto tempo ficam retidos os logs de auditoria de consultas?",
                (
                    "Logs de auditoria (usuário, timestamp, chunks recuperados, latência e "
                    "status da verificação de citações) ficam disponíveis para consulta no "
                    "painel por 90 dias no plano Starter, 180 dias no plano Growth e 365 dias "
                    "no plano Enterprise, com exportação contínua opcional para BigQuery ou S3."
                ),
                "",
                "## Como solicitar aumento temporário de cota de requisições (burst)?",
                (
                    "Clientes Enterprise podem solicitar aumento temporário de até 3x na cota "
                    "de requisições por minuto abrindo chamado com 48 horas de antecedência "
                    "antes de eventos sazonais como Black Friday ou fechamento trimestral."
                ),
            ]
        ),
        "catalogo_planos_precos.md": "\n".join(
            [
                "# Catálogo Comercial de Planos SaaS e Add-ons (2026)",
                "",
                "## Plano Starter",
                (
                    "Valor mensal de R$ 1.900,00 no ciclo anual. Inclui até 10 usuários "
                    "administradores, 25.000 documentos indexados, busca híbrida BM25 + "
                    "vetorial, retenção de logs de auditoria por 90 dias e suporte via ticket "
                    "em horário comercial."
                ),
                "",
                "## Plano Growth",
                (
                    "Valor mensal de R$ 6.500,00 no ciclo anual. Inclui até 50 usuários, "
                    "250.000 documentos indexados, SSO via SAML 2.0 e OIDC, cota de 120 "
                    "consultas por minuto, SLA-T2 de 99,50% e retenção de logs por 180 dias."
                ),
                "",
                "## Plano Enterprise",
                (
                    "Preço inicial a partir de R$ 18.000,00 por mês no contrato anual. Inclui "
                    "usuários ilimitados sob auditoria trimestral, residência de dados regional "
                    "(Brasil, EUA ou UE), cota de 600 consultas por minuto, SLA-T1 de 99,95%, "
                    "retenção de logs por 365 dias e sala de crise dedicada em incidentes SEV-1."
                ),
                "",
                "## Add-ons Opcionais",
                (
                    "O módulo Regulado (CMEK com Cloud KMS ou Azure Key Vault e isolamento "
                    "dedicado) acrescenta 25% sobre o valor mensal do plano Enterprise. O "
                    "add-on de Technical Account Manager (TAM) dedicado custa R$ 4.200,00 "
                    "mensais fixos."
                ),
            ]
        ),
        "ata_comite_arquitetura_q1.txt": "\n".join(
            [
                "ATA DE REUNIÃO — COMITÊ DE ARQUITETURA E IA (Q1/2026)",
                "Data: 12/02/2026 | Participantes: CTO, Staff AI Engineer, Lead SRE, DPO",
                "",
                "DECISÃO 1 — Migração de Banco Relacional para PostgreSQL 16",
                (
                    "Ficou aprovado o cronograma de migração de todos os clusters de metadados "
                    "do PostgreSQL 14 para o PostgreSQL 16 até 31 de agosto de 2026, utilizando "
                    "replicação lógica com janela de cutover inferior a 5 minutos."
                ),
                "",
                "DECISÃO 2 — Mascaramento Obrigatório de PII Antes de Modelos Externos",
                (
                    "Fica estritamente proibido enviar CPF, CNPJ de pessoa física, número de "
                    "cartão ou telefone em texto claro para provedores externos de LLM sem "
                    "passar previamente pelo middleware determinístico de anonimização "
                    "(PII Redactor) da camada de gateway."
                ),
                "",
                "DECISÃO 3 — Teto Mensal de FinOps para Inferência de IA",
                (
                    "O comitê estabeleceu teto orçamentário mensal de US$ 12.000 para chamadas "
                    "de embeddings e geração em provedores externos, com alerta automático no "
                    "Slack de FinOps ao atingir 80% da cota (US$ 9.600) e ativação de cache "
                    "semântico agressivo em 95%."
                ),
            ]
        ),
        "comunicado_migracao_v3.txt": "\n".join(
            [
                "De: engenharia-apis@verticecloud.example",
                "Para: clientes-integracoes@verticecloud.example",
                "Data: 05/03/2026",
                "Assunto: Descontinuação da API v2 e Migração Obrigatória para a API v3",
                "",
                "Prezados clientes e parceiros técnicos,",
                "",
                (
                    "Informamos que a API v2 será oficialmente descontinuada em 30 de setembro "
                    "de 2026. A partir dessa data, requisições para endpoints /v2/ passarão a "
                    "retornar HTTP 410 Gone."
                ),
                "",
                (
                    "Para migrar para a API v3, todas as integrações devem passar a enviar o "
                    "cabeçalho obrigatório X-API-Version: 2026-04 e adaptar o parser de "
                    "resposta para o campo estruturado citations[] contendo o número da página "
                    "do documento PDF."
                ),
                "",
                (
                    "Clientes no plano Enterprise que precisarem de prazo adicional podem "
                    "contratar formalmente uma janela de suporte estendido de 60 dias (até "
                    "29 de novembro de 2026) mediante abertura de chamado técnico até "
                    "15 de agosto de 2026."
                ),
            ]
        ),
    }
    written: list[Path] = []
    for name, text in docs.items():
        p = out_dir / name
        p.write_text(text.strip() + "\n", encoding="utf-8")
        written.append(p)
    return written


def generate_all(output_dir: Path = Path("data/corpus")) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    pdfs = [
        _build_msa_legal_pdf(output_dir),
        _build_billing_policy_pdf(output_dir),
        _build_sre_runbook_pdf(output_dir),
        _build_lgpd_dpa_pdf(output_dir),
        _build_api_manual_pdf(output_dir),
        _build_sales_playbook_pdf(output_dir),
        _build_iso_audit_pdf(output_dir),
        _build_hr_guide_pdf(output_dir),
    ]
    non_pdfs = _write_non_pdf_documents(output_dir)
    return [*pdfs, *non_pdfs]


if __name__ == "__main__":
    files = generate_all()
    for f in files:
        print(f"Generated {f} ({f.stat().st_size:,} bytes)")
