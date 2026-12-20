"""Gera um corpus realista e heterogêneo da empresa fictícia Lojas Aurora Varejo S.A.

Produz 14 documentos interconectados em português:
- 10 PDFs estilizados multipágina (2 a 3 páginas cada) com layouts distintos por diretoria
- 4 documentos operacionais em Markdown e texto puro (regulamento, FAQ, ata e e-mail)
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
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class _RetailFooterCanvas(canvas.Canvas):
    """Canvas com cabeçalho discreto nas páginas >= 2 e rodapé numerado 'Página X de Y'."""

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
            self.setFont("Helvetica-Bold", 7.8)
            self.setFillColor(self._accent)
            self.drawString(1.8 * cm, h - 1.3 * cm, "LOJAS AURORA VAREJO S.A.")
            self.setFont("Helvetica", 7.8)
            self.setFillColor(colors.HexColor("#4B5563"))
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
            fontSize=9.4,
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
            leading=14.8,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#111827"),
            spaceAfter=6,
        ),
        "sans_h": ParagraphStyle(
            "SansH",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=11.4,
            leading=15.5,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=13,
            spaceAfter=5,
        ),
        "sans_body": ParagraphStyle(
            "SansBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.7,
            leading=14.5,
            alignment=TA_JUSTIFY,
            textColor=colors.HexColor("#1F2937"),
            spaceAfter=6,
        ),
        "callout_title": ParagraphStyle(
            "CalloutTitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.6,
            leading=11.5,
            textColor=colors.HexColor("#92400E"),
            spaceAfter=2,
        ),
        "callout_body": ParagraphStyle(
            "CalloutBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.8,
            leading=12.8,
            textColor=colors.HexColor("#1F2937"),
        ),
        "code": ParagraphStyle(
            "Code",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8.3,
            leading=11.8,
            textColor=colors.HexColor("#0F172A"),
            backColor=colors.HexColor("#F1F5F9"),
            borderColor=colors.HexColor("#CBD5E1"),
            borderWidth=0.6,
            borderPadding=7,
            spaceAfter=8,
        ),
        "tbl_hdr": ParagraphStyle(
            "TblHdr",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.6,
            leading=11.5,
            textColor=colors.white,
        ),
        "tbl_cell": ParagraphStyle(
            "TblCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.8,
            textColor=colors.HexColor("#1F2937"),
        ),
    }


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


def _meta_box(code: str, version: str, effective: str, owner: str, usable_w: float) -> Table:
    base = getSampleStyleSheet()
    s = ParagraphStyle("M", parent=base["Normal"], fontName="Helvetica", fontSize=8.4, leading=11.5)
    tbl = Table(
        [
            [
                Paragraph(f"<b>Código:</b> {code}", s),
                Paragraph(f"<b>Versão:</b> {version}", s),
                Paragraph(f"<b>Vigência:</b> {effective}", s),
            ],
            [
                Paragraph(f"<b>Área Responsável:</b> {owner}", s),
                "",
                Paragraph("<b>Empresa:</b> Lojas Aurora Varejo S.A.", s),
            ],
        ],
        colWidths=[usable_w * 0.46, usable_w * 0.20, usable_w * 0.34],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 1), (1, 1)),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def _table(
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


def _callout(title: str, body: str, usable_w: float, st: dict[str, ParagraphStyle]) -> Table:
    tbl = Table(
        [[[Paragraph(title, st["callout_title"]), Paragraph(body, st["callout_body"])]]],
        colWidths=[usable_w],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("LINEBEFORE", (0, 0), (0, 0), 3.2, colors.HexColor("#B45309")),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#F59E0B")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _build_01_trocas_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#0F5156"
    path = out_dir / "01_politica_trocas_devolucoes.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Política de Trocas, Devoluções e Estornos Omnichannel",
    )
    story: list[object] = [
        _banner(
            "EXPERIÊNCIA DO CLIENTE & SAC · POLÍTICA OFICIAL",
            "Política de Trocas, Devoluções e Estornos Omnichannel",
            "Regras para compras no e-commerce, aplicativo, marketplace e 42 lojas físicas",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("POL-SAC-2026", "4.2", "01/01/2026", "Diretoria de Experiência do Cliente", w),
        Spacer(1, 0.35 * cm),
        Paragraph("POL-TRK-01 — Direito de Arrependimento em Compras Online", st["sans_h"]),
        Paragraph(
            "Nos termos da diretriz POL-TRK-01 e do Art. 49 do Código de Defesa do Consumidor, "
            "pedidos realizados pelo site ou aplicativo da Lojas Aurora podem ser devolvidos por "
            "arrependimento em até 7 dias corridos contados da data de recebimento comprovada no "
            "rastreamento. O produto deve retornar sem indícios de uso, acompanhado de acessórios, "
            "manuais e primeira via da Nota Fiscal Eletrônica (DANFE).",
            st["sans_body"],
        ),
        Paragraph(
            "A logística reversa por arrependimento dentro do prazo legal não gera custo de frete "
            "ao cliente. Para itens de até 30 kg, o SAC gera código de postagem em agência dos "
            "Correios válido por 10 dias corridos; acima de 30 kg ou linha branca, é agendada "
            "coleta domiciliar pela transportadora em até 5 dias úteis.",
            st["sans_body"],
        ),
        Paragraph("POL-TRK-02 — Troca por Opção em Loja Física", st["sans_h"]),
        Paragraph(
            "Conforme a diretriz POL-TRK-02, compras realizadas presencialmente nas 42 lojas "
            "físicas podem ser trocadas por cor, voltagem ou outro item em até 30 dias corridos "
            "da emissão do cupom fiscal, desde que a embalagem original esteja íntegra e lacrada. "
            "Itens comprados no e-commerce também podem ser trocados diretamente no balcão de "
            "qualquer filial física mediante apresentação do DANFE e documento com foto.",
            st["sans_body"],
        ),
        Paragraph("POL-TRK-04 — Exceções de Móveis Sob Medida e Itens de Higiene", st["sans_h"]),
        Paragraph(
            "A diretriz POL-TRK-04 estabelece que móveis planejados ou sob encomenda da linha "
            "LIN-MOVEIS-SOB não são elegíveis a troca por arrependimento após confirmação do "
            "projeto técnico e início da fabricação, exceto em caso de vício de fabricação ou "
            "divergência dimensional comprovada na entrega. Produtos de cuidado pessoal e "
            "higiene (barbeadores, depiladores e fones intra-auriculares) só aceitam devolução "
            "se o lacre higiênico permanecer inviolado.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("POL-TRK-06 — Avaria no Transporte ou Produto Divergente", st["sans_h"]),
        Paragraph(
            "Pela regra POL-TRK-06, caso a embalagem chegue violada, molhada ou com avaria "
            "aparente no ato da entrega, o cliente deve recusar o recebimento e anotar o motivo "
            "no verso do comprovante da transportadora. Se a avaria for percebida após a "
            "abertura, o cliente dispõe de 48 horas corridas para registrar chamado no SAC com "
            "fotos nítidas do produto, da etiqueta da caixa e do número de série.",
            st["sans_body"],
        ),
        _callout(
            "ATENÇÃO OPERACIONAL — VERIFICAÇÃO DE VOLTAGEM",
            "Eletrodomésticos da linha LIN-ELETRO-220 ligados em tensão incompatível não são "
            "cobertos como avaria de transporte, mas podem ser trocados em até 7 dias se não "
            "houver dano elétrico constatado na triagem do CD-SP01.",
            w,
            st,
        ),
        Spacer(1, 0.25 * cm),
        Paragraph("POL-EST-09 — Prazos e Formas de Estorno Financeiro", st["sans_h"]),
        Paragraph(
            "A norma POL-EST-09 define os prazos máximos de restituição após aprovação da "
            "triagem reversa no Centro de Distribuição (que leva até 3 dias úteis após o "
            "recebimento físico do item):",
            st["sans_body"],
        ),
        _table(
            ["Meio de Pagamento Original", "Forma de Restituição", "Prazo Máximo (POL-EST-09)"],
            [
                ["PIX à vista", "Devolução automática via PIX", "Até 2 dias úteis após triagem"],
                [
                    "Boleto bancário",
                    "TED/PIX para conta do titular",
                    "Até 5 dias úteis após triagem",
                ],
                [
                    "Cartão de crédito",
                    "Estorno junto à administradora",
                    "Até 2 faturas subsequentes",
                ],
                ["Vale-Troca Aurora", "Crédito vinculado ao CPF", "Imediato (validade 180 dias)"],
            ],
            [w * 0.30, w * 0.36, w * 0.34],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("Resumo Operacional para Atendentes de SAC", st["sans_h"]),
        Paragraph(
            "Pedidos pagos parcialmente com Vale-Troca e cartão de crédito têm o estorno "
            "fracionado proporcionalmente em cada meio utilizado. Pedidos adquiridos de sellers "
            "terceiros no Marketplace Aurora seguem o mesmo prazo de 7 dias corridos de "
            "arrependimento, porém a autorização de coleta é disparada automaticamente pelo "
            "portal do seller em até 24 horas úteis sob risco de débito compulsório.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · POL-SAC-2026 · Trocas e Devoluções",
            header_right="Política de Trocas e Devoluções",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_02_logistica_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#0F2942"
    path = out_dir / "02_manual_logistica_cds_frete.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Manual de Logística, Centros de Distribuição e Política de Frete",
    )
    story: list[object] = [
        _banner(
            "DIRETORIA DE SUPPLY CHAIN & LOGÍSTICA · 2026",
            "Manual de Malha Logística, Centros de Distribuição e Frete",
            "Operação dos CDs regionais, janelas de corte, frete grátis e Clique e Retire",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("LOG-CD-2026", "3.1", "15/01/2026", "Supply Chain e Transportes", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Malha de Centros de Distribuição Regionais", st["sans_h"]),
        Paragraph(
            "A Lojas Aurora opera três Centros de Distribuição estratégicos interligados ao "
            "WMS corporativo para atender entregas expressas e reabastecimento das 42 lojas "
            "físicas em todo o território nacional:",
            st["sans_body"],
        ),
        _table(
            ["Código CD", "Localização", "Regiões Atendidas", "Capacidade Expedição"],
            [
                [
                    "CD-SP01",
                    "Cajamar (SP)",
                    "SP, RJ, PR, SC, RS e Centro-Oeste",
                    "18.000 pedidos/dia",
                ],
                ["CD-MG02", "Contagem (MG)", "MG, ES, DF e GO (leve e médio)", "7.500 pedidos/dia"],
                [
                    "CD-PE03",
                    "Jaboatão dos Guararapes (PE)",
                    "Nordeste e Norte",
                    "6.200 pedidos/dia",
                ],
            ],
            [w * 0.16, w * 0.27, w * 0.35, w * 0.22],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("2. Janela de Corte (Cut-Off) e Expedição no Mesmo Dia", st["sans_h"]),
        Paragraph(
            "Pedidos com pagamento aprovado e nota fiscal emitida até as 14h00 (horário de "
            "Brasília) em dias úteis são separados, conferidos e despachados no mesmo dia pelos "
            "CDs CD-SP01, CD-MG02 e CD-PE03. Pedidos aprovados após as 14h00 entram na onda de "
            "expedição das 07h00 do dia útil seguinte. Para entregas Same-Day na Grande São "
            "Paulo, o cut-off é antecipado para as 11h30 em itens leves até 10 kg.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("POL-FRT-04 — Política de Frete Grátis e Regras de Cubagem", st["sans_h"]),
        Paragraph(
            "A regra POL-FRT-04 concede frete grátis automático para pedidos do e-commerce "
            "próprio (itens vendidos e entregues pela Lojas Aurora) nas seguintes faixas: "
            "compras a partir de R$ 299,00 para endereços nas regiões Sul e Sudeste com peso "
            "cubado de até 15 kg; e compras a partir de R$ 499,00 para regiões Centro-Oeste, "
            "Norte e Nordeste com peso cubado de até 15 kg.",
            st["sans_body"],
        ),
        Paragraph(
            "Produtos pesados acima de 15 kg, refrigeradores, lavadoras e móveis da linha "
            "LIN-ELETRO-220 ou LIN-MOVEIS-SOB utilizam tabela dedicada de frete fracionado com "
            "fator de cubagem padrão de 300 kg por metro cúbico e não entram na regra automática "
            "de frete grátis, salvo campanhas sazonais aprovadas pela Diretoria Comercial.",
            st["sans_body"],
        ),
        Paragraph("3. Agendamento de Entrega para Linha Branca e Móveis", st["sans_h"]),
        Paragraph(
            "Entregas de produtos pesados acima de 30 kg exigem agendamento prévio de turno "
            "(manhã 08h-12h ou tarde 13h-18h) confirmado por WhatsApp ou e-mail com o cliente. "
            "A equipe de entrega sobe escadas até o 3º andar sem elevador sem taxa extra; a "
            "partir do 4º andar sem elevador ou necessidade de içamento externo, o transporte "
            "vertical fica sob responsabilidade do cliente.",
            st["sans_body"],
        ),
        Paragraph("4. Operação Clique e Retire (Retirada em Loja Física)", st["sans_h"]),
        Paragraph(
            "Na modalidade Clique e Retire, pedidos com estoque disponível na filial escolhida "
            "ficam prontos para retirada em até 4 horas úteis após a aprovação do pagamento. O "
            "cliente recebe aviso por e-mail e SMS e dispõe de prazo máximo de guarda de 7 dias "
            "corridos na loja. Caso não retire em 7 dias corridos, o pedido é cancelado "
            "automaticamente e o valor estornado conforme a política POL-EST-09.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · LOG-CD-2026 · Supply Chain e Frete",
            header_right="Manual de Logística e Centros de Distribuição",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_03_contrato_transp_pdf(out_dir: Path) -> Path:
    """Layout jurídico clássico em Times-Roman sem banner colorido."""
    st = _styles()
    path = out_dir / "03_contrato_transportadoras_2026.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=2.2 * cm,
        rightMargin=2.2 * cm,
        topMargin=2.2 * cm,
        bottomMargin=2.1 * cm,
        title="Contrato Padrão de Prestação de Serviços de Transporte Rodoviário",
    )
    story: list[object] = [
        Paragraph(
            "CONTRATO PADRÃO DE PRESTAÇÃO DE SERVIÇOS DE TRANSPORTE RODOVIÁRIO DE CARGAS",
            st["legal_title"],
        ),
        Paragraph(
            "Contratante: Lojas Aurora Varejo S.A. (CNPJ 18.492.710/0001-63) · "
            "Minuta Homologada 2026",
            st["legal_sub"],
        ),
        HRFlowable(width="100%", thickness=1.0, color=colors.HexColor("#111827"), spaceAfter=10),
        Paragraph(
            "Pelo presente instrumento particular, a CONTRATANTE e a TRANSPORTADORA HOMOLOGADA "
            "estabelecem as obrigações de coleta nos Centros de Distribuição CD-SP01, CD-MG02 e "
            "CD-PE03, transporte fracionado, entrega última milha e logística reversa.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 3ª (CL-3.2) — NÍVEL DE SERVIÇO (OTIF) E PRAZOS DE ENTREGA", st["legal_h"]
        ),
        Paragraph(
            "Nos termos da cláusula CL-3.2, a TRANSPORTADORA compromete-se a manter índice mensal "
            "OTIF (On-Time In-Full) igual ou superior a 96,5% sobre o volume total expedido em "
            "cada praça. § 1º A performance abaixo de 96,5% em dois meses consecutivos autoriza a "
            "CONTRATANTE a aplicar desconto de SLA de 4% sobre o faturamento mensal da praça "
            "afetada e redirecionar até 40% do volume para transportadora reserva.",
            st["legal_body"],
        ),
        Paragraph("CLÁUSULA 5ª (CL-5.4) — EXTRAVIO, ROUBO DE CARGA E AVARIA", st["legal_h"]),
        Paragraph(
            "Nos termos da cláusula CL-5.4, a TRANSPORTADORA responde integralmente por extravio, "
            "furto, roubo ou avaria da mercadoria desde a assinatura do manifesto de coleta até "
            "a entrega efetiva ao destinatário final. § 1º Em caso de sinistro ou extravio "
            "confirmado, a indenização devida equivale a 100% do valor total da Nota Fiscal "
            "Eletrônica acrescido de 15% a título de custo operacional de reenvio e atendimento, "
            "abatida diretamente na fatura de frete seguinte em até 15 dias corridos.",
            st["legal_body"],
        ),
        PageBreak(),
        Paragraph(
            "CLÁUSULA 8ª (CL-8.1) — COMPROVANTE DIGITAL DE ENTREGA (POD) E RASTREAMENTO",
            st["legal_h"],
        ),
        Paragraph(
            "Nos termos da cláusula CL-8.1, todas as entregas concluídas devem registrar "
            "comprovante digital de entrega (POD) via API em até 2 horas após a baixa, contendo "
            "obrigatoriamente nome completo e CPF do recebedor, coordenadas de geolocalização "
            "GPS e foto legível do canhoto assinado. § 1º Entregas baixadas sem POD válido ficam "
            "retidas para faturamento até regularização documental.",
            st["legal_body"],
        ),
        Paragraph(
            "CLÁUSULA 10ª (CL-10.3) — REAJUSTE TARIFÁRIO, VIGÊNCIA E RESCISÃO", st["legal_h"]
        ),
        Paragraph(
            "Nos termos da cláusula CL-10.3, a tabela de fretes vigora por 12 meses e sofre "
            "reajuste anual limitado à variação acumulada do IPCA dos últimos 12 meses, salvo "
            "gatilho extraordinário de diesel superior a 12% acumulado no trimestre. § 1º "
            "Qualquer das partes poderá rescindir o presente contrato imotivadamente mediante "
            "aviso prévio formal de 60 dias corridos, garantindo o escoamento integral das "
            "cargas em trânsito e das coletas reversas já abertas.",
            st["legal_body"],
        ),
        Paragraph("CLÁUSULA 12ª (CL-12.1) — FORO E RESOLUÇÃO DE CONFLITOS", st["legal_h"]),
        Paragraph(
            "Nos termos da cláusula CL-12.1, fica eleito o Foro Central da Comarca de São "
            "Paulo/SP para dirimir quaisquer controvérsias oriundas deste contrato, após tentativa "
            "obrigatória de composição amigável entre as diretorias jurídicas no prazo de "
            "10 dias úteis.",
            st["legal_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · Jurídico · Contrato de Transportadoras 2026",
            header_right="Contrato Padrão de Transportadoras",
            accent_hex="#111827",
            **kw,
        ),
    )
    return path


def _build_04_lojas_pdv_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#7A1F2B"
    path = out_dir / "04_manual_operacao_lojas_pdv.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Manual de Operações de Loja Física, Caixa e Contingência PDV",
    )
    story: list[object] = [
        _banner(
            "OPERAÇÕES DE VAREJO FÍSICO · 42 FILIAIS",
            "Manual de Operação de Lojas, Frente de Caixa e Contingência PDV",
            "Fundo de troco, sangria, contingência fiscal NFC-e e inventário rotativo",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("OPE-PDV-2026", "5.0", "10/01/2026", "Operações de Lojas e Fiscal", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Abertura de Caixa, Fundo de Troco e Sangria Obrigatória", st["sans_h"]),
        Paragraph(
            "Todos os terminais de ponto de venda (PDV) iniciam o expediente com fundo de troco "
            "padronizado de R$ 400,00 em cédulas e moedas, conferido em dupla custódia entre "
            "operador de caixa e líder de frente de loja. Durante o expediente, sempre que o "
            "saldo físico em dinheiro no caixa atingir R$ 2.500,00, o sistema bloqueia novas "
            "vendas em espécie até que seja executada sangria para o cofre inteligente da loja.",
            st["sans_body"],
        ),
        Paragraph(
            "No fechamento diário, divergências de caixa superiores a R$ 20,00 exigem abertura "
            "de ocorrência no portal de Tesouraria e conferência imediata das imagens de CFTV do "
            "terminal pelo gerente da filial.",
            st["sans_body"],
        ),
        Paragraph("PDV-504 — Contingência Offline da NFC-e por Queda de Internet", st["sans_h"]),
        Paragraph(
            "O código PDV-504 é exibido quando o terminal perde comunicação com a SEFAZ estadual "
            "por mais de 15 segundos durante a finalização da venda. O operador deve confirmar o "
            "acionamento da contingência offline (tpEmis=9), imprimindo duas vias do DANFE "
            "NFC-e (uma para o cliente e outra retida na gaveta). Assim que a internet retornar, "
            "o concentrador da loja transmite automaticamente as notas em contingência dentro do "
            "prazo legal máximo de 24 horas.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("NFE-902 — Rejeição Fiscal por Divergência de NCM ou CFOP", st["sans_h"]),
        Paragraph(
            "O código NFE-902 bloqueia a emissão de Nota Fiscal Eletrônica (modelo 55) para "
            "vendas B2B ou transferências entre filiais quando há divergência tributária de NCM, "
            "CFOP ou alíquota de ICMS interestadual no cadastro do SKU. A loja não pode alterar "
            "manualmente a tributação: deve abrir chamado urgente na fila Fiscal Nível 2, que "
            "possui SLA de correção de 45 minutos em horário comercial.",
            st["sans_body"],
        ),
        _table(
            ["Código PDV / Fiscal", "Situação Operacional", "Ação Imediata na Loja", "SLA / Prazo"],
            [
                [
                    "PDV-504",
                    "Sem comunicação SEFAZ",
                    "Ativar contingência offline",
                    "Transmitir <= 24h",
                ],
                [
                    "NFE-902",
                    "Erro NCM / CFOP no SKU",
                    "Abrir ticket Fiscal Nível 2",
                    "Correção em 45 min",
                ],
                [
                    "PDV-119",
                    "Pinpad TEF sem resposta",
                    "Reiniciar serviço TEF / PIX",
                    "Escalar TI em 10 min",
                ],
            ],
            [w * 0.19, w * 0.27, w * 0.32, w * 0.22],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("2. Inventário Rotativo Semanal de Itens Curva A", st["sans_h"]),
        Paragraph(
            "Todas as terças-feiras antes da abertura ao público, a equipe de estoque da loja "
            "realiza contagem cega obrigatória de 100% dos itens Curva A (smartphones, notebooks, "
            "smart TVs e eletroportáteis de alto giro) usando coletor RF integrado ao ERP. "
            "Diferenças de quantidade não justificadas por avaria ou transferência em trânsito "
            "geram alerta automático para Prevenção de Perdas (controle PER-04).",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · OPE-PDV-2026 · Operações de Loja",
            header_right="Manual de Operações de Loja e PDV",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_05_credito_pix_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#334155"
    path = out_dir / "05_politica_credito_crediario_pix.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Política de Meios de Pagamento, PIX, Cartão Aurora e Crediário",
    )
    story: list[object] = [
        _banner(
            "DIRETORIA FINANCEIRA & SERVIÇOS FINANCEIROS",
            "Política de Pagamentos, PIX, Cartão Aurora e Crediário Próprio",
            "Regras de parcelamento, desconto à vista, juros, análise antifraude e cobrança",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("FIN-PAG-2026", "2.8", "01/02/2026", "Financeiro e Crédito ao Consumidor", w),
        Spacer(1, 0.35 * cm),
        Paragraph("POL-PIX-02 — Desconto à Vista no PIX e Boleto", st["sans_h"]),
        Paragraph(
            "Nos termos da regra POL-PIX-02, compras quitadas à vista via PIX recebem desconto "
            "automático de 5% sobre o valor dos produtos vendidos pela Lojas Aurora. Esse "
            "desconto não é cumulativo com cupons promocionais de liquidação acima de 20% nem se "
            "aplica a produtos de sellers terceiros no Marketplace. O QR Code PIX gerado no "
            "checkout expira em 30 minutos; após expiração sem pagamento, a reserva do SKU no "
            "estoque é liberada automaticamente.",
            st["sans_body"],
        ),
        Paragraph("1. Regras de Parcelamento no Cartão de Crédito e Cartão Aurora", st["sans_h"]),
        Paragraph(
            "Compras no cartão de crédito próprio (Cartão Aurora Private Label) podem ser "
            "parceladas em até 10x sem juros com parcela mínima de R$ 60,00, ou de 11x a 18x com "
            "juros de 1,99% ao mês. Para cartões de crédito de bandeiras externas (Visa, "
            "Mastercard, Elo e Amex), o parcelamento sem juros é limitado a 6x com parcela "
            "mínima de R$ 60,00.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("POL-CRD-08 — Concessão e Inadimplência no Crediário Próprio", st["sans_h"]),
        Paragraph(
            "Pela política POL-CRD-08, o Crediário Digital Aurora está disponível para clientes "
            "maiores de 18 anos com CPF regular após consulta ao bureau de crédito. Novos "
            "clientes exigem entrada mínima obrigatória de 20% paga via PIX ou débito no ato da "
            "compra, com financiamento do saldo em 7x até 18x à taxa de juros de 2,9% ao mês. "
            "Parcelas em atraso sofrem multa de 2% mais juros moratórios de 1% ao mês, e o "
            "limite de crédito do cliente é bloqueado automaticamente após 15 dias corridos de "
            "atraso.",
            st["sans_body"],
        ),
        _table(
            ["Modalidade", "Parcelamento / Taxa", "Condição Principal"],
            [
                [
                    "PIX à vista (POL-PIX-02)",
                    "5% de desconto à vista",
                    "QR Code válido por 30 minutos",
                ],
                ["Cartão Aurora", "Até 10x sem juros", "Parcela mínima de R$ 60,00"],
                ["Cartões externos", "Até 6x sem juros", "Parcela mínima de R$ 60,00"],
                [
                    "Crediário Próprio (POL-CRD-08)",
                    "7x a 18x (2,9% a.m.)",
                    "Entrada 20% p/ novos clientes",
                ],
            ],
            [w * 0.34, w * 0.30, w * 0.36],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        Paragraph("2. Alçada de Análise Antifraude em Compras Online", st["sans_h"]),
        Paragraph(
            "Pedidos realizados no e-commerce com valor superior a R$ 3.500,00 em contas com "
            "menos de 60 dias de cadastro ou endereço de entrega divergente do endereço de "
            "faturamento são roteados para a Mesa de Análise Antifraude. A mesa realiza validação "
            "ativa e conclui aprovação ou cancelamento preventivo em até 6 horas úteis.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · FIN-PAG-2026 · Crédito e Pagamentos",
            header_right="Política de Crédito, PIX e Parcelamento",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_06_garantia_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#273469"
    path = out_dir / "06_guia_garantia_estendida_assistencia.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Guia de Garantia Legal, Garantia Estendida e Assistência Técnica",
    )
    story: list[object] = [
        _banner(
            "PÓS-VENDA & SERVIÇOS FINANCEIROS · SEGURO GARANTIA",
            "Guia de Garantia Legal, Garantia Estendida e Assistência Técnica",
            "Coberturas GAR-EST-12M e GAR-EST-24M, exclusões e prazos de reparo em autorizadas",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("POS-GAR-2026", "3.0", "01/01/2026", "Pós-Venda e Serviços", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Garantia Legal e Troca Rápida de Eletroportáteis em Balcão", st["sans_h"]),
        Paragraph(
            "Todos os bens duráveis comercializados pela Lojas Aurora possuem garantia legal de "
            "90 dias prevista no CDC, somada à garantia contratual concedida pelo fabricante "
            "(normalmente 9 meses adicionais, totalizando 12 meses). Como benefício adicional de "
            "experiência, eletroportáteis com preço unitário de até R$ 350,00 que apresentarem "
            "defeito funcional nos primeiros 15 dias corridos após a compra têm direito a troca "
            "imediata em balcão em qualquer filial física, sem necessidade de envio prévio à "
            "assistência técnica.",
            st["sans_body"],
        ),
        Paragraph("GAR-EST-12M e GAR-EST-24M — Planos de Garantia Estendida Aurora", st["sans_h"]),
        Paragraph(
            "Os planos GAR-EST-12M (+12 meses) e GAR-EST-24M (+24 meses) iniciam vigência "
            "imediatamente após o término da garantia original do fabricante e cobrem defeitos "
            "funcionais mecânicos, falhas de placas eletrônicas e oscilações de rede elétrica "
            "(danos elétricos), incluindo mão de obra especializada e peças originais sem "
            "cobrança de franquia.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("2. Exclusões de Cobertura da Garantia Estendida", st["sans_h"]),
        Paragraph(
            "Não são cobertos pelos planos GAR-EST-12M ou GAR-EST-24M: danos estéticos (riscos "
            "ou amassados que não afetem o funcionamento), quebras por queda ou impacto físico, "
            "oxidação por contato com líquidos, uso comercial intensivo de aparelhos residenciais "
            "e intervenções realizadas por oficinas não credenciadas.",
            st["sans_body"],
        ),
        Paragraph("3. Prazo Máximo de Reparo em Assistência Autorizada", st["sans_h"]),
        Paragraph(
            "A assistência técnica credenciada tem prazo máximo improrrogável de 30 dias "
            "corridos a partir da abertura da ordem de serviço para concluir o reparo e devolver "
            "o equipamento funcionando. Caso o prazo de 30 dias corridos seja ultrapassado sem "
            "solução definitiva, o cliente pode escolher entre a substituição imediata por "
            "produto novo equivalente ou a restituição integral do valor pago corrigido.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · POS-GAR-2026 · Garantia e Assistência",
            header_right="Guia de Garantia Estendida",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_07_prevencao_perdas_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#475569"
    path = out_dir / "07_manual_prevencao_perdas_auditoria.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Manual de Prevenção de Perdas, Quebra Operacional e Auditoria",
    )
    story: list[object] = [
        _banner(
            "AUDITORIA INTERNA & PREVENÇÃO DE PERDAS · 2026",
            "Manual de Prevenção de Perdas, Estoque e Auditoria de Filiais",
            "Meta de quebra operacional, controles PER-01 a PER-04 e gestão de sinistros",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("AUD-PER-2026", "2.4", "20/01/2026", "Prevenção de Perdas e Auditoria", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Meta Corporativa de Quebra Operacional", st["sans_h"]),
        Paragraph(
            "A meta consolidada da Lojas Aurora para o exercício de 2026 limita o índice de "
            "quebra operacional (soma de furto interno, furto externo, avaria não recuperada e "
            "erro administrativo de estoque) ao teto máximo de 0,85% sobre a receita líquida "
            "anual. Filiais que encerrarem o trimestre abaixo de 0,55% de quebra recebem "
            "pontuação extra no programa trimestral de participação nos resultados (PPR).",
            st["sans_body"],
        ),
        Paragraph("PER-01 — Conferência Cega no Recebimento de Cargas nos CDs", st["sans_h"]),
        Paragraph(
            "O controle PER-01 exige conferência cega via coletor WMS em 100% das docas de "
            "recebimento dos CDs CD-SP01, CD-MG02 e CD-PE03, sem exibição prévia da quantidade "
            "declarada na NF-e do fornecedor ao conferente. Para a categoria de eletrônicos e "
            "telefonia, aplica-se tolerância zero para divergências e registro obrigatório de "
            "IMEI ou número de série unidade a unidade.",
            st["sans_body"],
        ),
        PageBreak(),
        Paragraph("PER-02 — Alçada de Cancelamento de Cupom Fiscal em Loja", st["sans_h"]),
        Paragraph(
            "Pelo controle PER-02, qualquer cancelamento de item ou cupom fiscal concluído com "
            "valor superior a R$ 500,00 no PDV exige autenticação presencial com crachá RFID e "
            "senha pessoal do Gerente de Loja ou Subgerente, ficando bloqueado o "
            "compartilhamento de senhas sob pena de medida disciplinar.",
            st["sans_body"],
        ),
        Paragraph("PER-04 — Auditoria Surpresa de Estoque e Protocolo de Sinistro", st["sans_h"]),
        Paragraph(
            "O controle PER-04 determina que qualquer filial cuja divergência no inventário "
            "trimestral ultrapasse 1,2% do valor em estoque entra automaticamente na lista de "
            "auditoria presencial surpresa pela equipe regional de Prevenção de Perdas em até "
            "15 dias corridos. Em ocorrências de furto qualificado, arrombamento ou roubo, o "
            "gerente deve registrar Boletim de Ocorrência (B.O.) e preservar as gravações de "
            "CFTV no prazo máximo de 24 horas para acionamento da seguradora.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · AUD-PER-2026 · Prevenção de Perdas",
            header_right="Manual de Prevenção de Perdas",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_08_marketplace_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#1D4ED8"
    path = out_dir / "08_politica_fornecedores_marketplace.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Política Comercial de Marketplace, Sellers e Fornecedores",
    )
    story: list[object] = [
        _banner(
            "DIRETORIA COMERCIAL & MARKETPLACE · 2026",
            "Política de Marketplace, Comissionamento de Sellers e Fornecedores",
            "Comissões MKT-01, indicadores de qualidade MKT-04, repasses e verba cooperada",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("COM-MKT-2026", "2.1", "01/02/2026", "Comercial & Marketplace", w),
        Spacer(1, 0.35 * cm),
        Paragraph("MKT-01 — Comissionamento por Categoria e Ciclo de Repasse", st["sans_h"]),
        Paragraph(
            "A política MKT-01 estabelece as taxas de comissão cobradas sobre o valor bruto da "
            "venda (GMV incluindo frete quando subsidiado) de sellers parceiros no Marketplace "
            "Aurora, bem como o calendário de repasse financeiro quinzenal:",
            st["sans_body"],
        ),
        _table(
            ["Categoria no Marketplace", "Comissão (MKT-01)", "Ciclo de Repasse Financeiro"],
            [
                ["Linha Branca e Eletrodomésticos", "12% sobre GMV", "Dias 5 e 20 após entrega"],
                ["Eletrônicos e Tecnologia", "14% sobre GMV", "Dias 5 e 20 após entrega"],
                ["Casa, Móveis e Decoração", "16% sobre GMV", "Dias 5 e 20 após entrega"],
            ],
            [w * 0.40, w * 0.25, w * 0.35],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        PageBreak(),
        Paragraph("MKT-04 — SLA Obrigatório de Sellers e Regra de Quarentena", st["sans_h"]),
        Paragraph(
            "Pelo padrão de qualidade MKT-04, todo seller ativo deve manter taxa de "
            "cancelamento por ruptura inferior a 2%, postar pedidos aprovados em no máximo "
            "24 horas úteis e sustentar avaliação média de clientes igual ou superior a 4,3 "
            "estrelas nos últimos 90 dias. Sellers que descumprirem qualquer indicador por dois "
            "ciclos semanais seguidos entram em quarentena com visibilidade reduzida em 70% até "
            "apresentarem plano de ação validado.",
            st["sans_body"],
        ),
        Paragraph("1. Verba Cooperada de Marketing para Fornecedores 1P (Sell-In)", st["sans_h"]),
        Paragraph(
            "Fornecedores estratégicos Tier A da operação própria (1P) destinam verba cooperada "
            "de marketing equivalente a 3% sobre o volume mensal de compras (sell-in), aplicada "
            "em mídia patrocinada no site, encartes digitais e pontas de gôndola nas 42 lojas "
            "físicas, com prestação de contas trimestral pela área de Trade Marketing.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · COM-MKT-2026 · Marketplace e Fornecedores",
            header_right="Política de Marketplace e Fornecedores",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_09_rh_comissoes_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#047857"
    path = out_dir / "09_guia_comissoes_metas_rh_lojas.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Guia de Comissões de Vendas, Jornadas e Reembolso de Viagens (RH)",
    )
    story: list[object] = [
        _banner(
            "GENTE & GESTÃO VAREJO · MANUAL DO COLABORADOR 2026",
            "Guia de Comissões, Metas de Loja e Reembolso de Despesas",
            "Faixas de comissão, bônus de serviços, viagens de supervisores e banco de horas",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("RH-VAR-2026", "3.4", "01/01/2026", "Gente & Gestão — Operações", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Faixas de Comissão de Vendedores de Loja Física", st["sans_h"]),
        Paragraph(
            "A remuneração variável dos consultores de vendas das 42 lojas físicas incide sobre "
            "o faturamento líquido faturado e entregue no mês calendário (descontadas devoluções "
            "e cancelamentos), seguindo três degraus progressivos de atingimento de meta:",
            st["sans_body"],
        ),
        _table(
            ["Atingimento da Meta Mensal", "Comissão sobre Produtos", "Bônus Garantia Estendida"],
            [
                ["Até 99,9% da meta", "1,8% sobre vendas líquidas", "8% sobre GAR-EST-12M/24M"],
                [
                    "De 100% a 119,9% da meta",
                    "2,5% sobre vendas líquidas",
                    "8% sobre GAR-EST-12M/24M",
                ],
                [
                    "A partir de 120% (Supermeta)",
                    "3,2% sobre vendas líquidas",
                    "10% sobre GAR-EST-24M",
                ],
            ],
            [w * 0.36, w * 0.32, w * 0.32],
            accent,
            st,
        ),
        Spacer(1, 0.3 * cm),
        PageBreak(),
        Paragraph("2. Reembolso de Despesas em Viagens de Supervisores Regionais", st["sans_h"]),
        Paragraph(
            "Supervisores regionais e auditores em deslocamento entre filiais têm direito a "
            "reembolso de despesas mediante lançamento das notas fiscais no aplicativo RotaCorp "
            "em até 7 dias úteis após o retorno da viagem. Os tetos corporativos aprovados sem "
            "exceção são: alimentação até R$ 110,00 por dia (vedadas bebidas alcoólicas), "
            "hospedagem até R$ 380,00 por diária e ressarcimento de veículo próprio a R$ 1,35 "
            "por quilômetro rodado comprovado via GPS do RotaCorp.",
            st["sans_body"],
        ),
        Paragraph("3. Escala de Trabalho em Lojas e Banco de Horas", st["sans_h"]),
        Paragraph(
            "Equipes de loja operam em escala 6x1 com revezamento garantido de pelo menos dois "
            "domingos de folga por mês para mulheres e um domingo por mês para homens, conforme "
            "convenção coletiva. Horas extras acumuladas no banco de horas devem ser compensadas "
            "em folgas no prazo máximo de 90 dias corridos ou pagas integralmente com adicional "
            "de 50% (100% em feriados).",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · RH-VAR-2026 · Gente & Gestão",
            header_right="Guia de Comissões e Reembolso de Viagens",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _build_10_ti_erp_wms_pdf(out_dir: Path) -> Path:
    st = _styles()
    w = A4[0] - 3.6 * cm
    accent = "#1F2937"
    path = out_dir / "10_manual_ti_erp_wms_integracoes.pdf"
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=2.1 * cm,
        bottomMargin=2.0 * cm,
        title="Manual Técnico de Integrações ERP, WMS e Gateway de E-commerce",
    )
    story: list[object] = [
        _banner(
            "TECNOLOGIA & ENGENHARIA DE VAREJO · ARQUITETURA",
            "Manual Técnico de Integrações ERP, WMS e E-commerce",
            "Sincronização de estoque, reserva de carrinho e catálogo de erros WMS/ERP/API",
            accent,
            w,
        ),
        Spacer(1, 0.3 * cm),
        _meta_box("TI-INT-2026", "4.0", "15/02/2026", "Engenharia de Sistemas de Varejo", w),
        Spacer(1, 0.35 * cm),
        Paragraph("1. Sincronização de Estoque e Reserva de SKU no Carrinho", st["sans_h"]),
        Paragraph(
            "A camada de mensageria sincroniza movimentações de estoque entre o WMS dos três "
            "Centros de Distribuição (CD-SP01, CD-MG02 e CD-PE03), o ERP financeiro e a vitrine "
            "do e-commerce com latência máxima de 60 segundos. Ao avançar para o checkout, o "
            "serviço de inventário aplica uma reserva temporária do SKU por 15 minutos (30 "
            "minutos se o cliente escolher pagamento via QR Code PIX) para evitar overselling.",
            st["sans_body"],
        ),
        Paragraph("WMS-318 — Divergência de Lote ou Endereço no Picking", st["sans_h"]),
        Paragraph(
            "O código WMS-318 interrompe automaticamente a onda de separação no CD quando o "
            "coletor lê um código de barras de produto ou lote divergente do endereço de picking "
            "alocado. O operador deve bloquear o endereço para auditoria cíclica e acionar o "
            "supervisor de expedição para realocar o pedido a partir de um pulmão secundário.",
            st["sans_body"],
        ),
        Preformatted(
            '{"code": "WMS-318", "warehouse": "CD-SP01", "action": "lock_bin_and_reroute"}',
            st["code"],
        ),
        PageBreak(),
        Paragraph("ERP-701 — Falha na Conciliação de Adquirente PIX ou Cartão", st["sans_h"]),
        Paragraph(
            "O código ERP-701 ocorre quando o retorno bancário da adquirente não encontra o "
            "identificador NSU correspondente no ERP de tesouraria. O pedido é encaminhado para "
            "a fila automática de reprocessamento a cada 30 minutos; após 3 falhas consecutivas, "
            "abre-se alerta prioritário no painel da Conciliação Financeira sem cancelar o "
            "pedido do cliente.",
            st["sans_body"],
        ),
        Paragraph("API-429 — Limite de Requisições no Gateway do Marketplace", st["sans_h"]),
        Paragraph(
            "O código API-429 (HTTP 429) indica que a integração de um seller parceiro excedeu a "
            "cota de 300 requisições por minuto na API de atualização de preço e estoque do "
            "Marketplace Aurora. Integradores devem respeitar o cabeçalho Retry-After e aplicar "
            "backoff exponencial com jitter em até 5 retentativas.",
            st["sans_body"],
        ),
    ]
    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RetailFooterCanvas(
            *a,
            footer_left="Lojas Aurora Varejo S.A. · TI-INT-2026 · Integrações ERP/WMS",
            header_right="Manual de Integrações ERP e WMS",
            accent_hex=accent,
            **kw,
        ),
    )
    return path


def _write_non_pdf_retail_docs(out_dir: Path) -> list[Path]:
    docs = {
        "11_clube_aurora_fidelidade.md": "\n".join(
            [
                "# Regulamento do Clube Aurora (Fidelidade e Cashback 2026)",
                "",
                "## Níveis e Acúmulo de Pontos",
                (
                    "Clientes cadastrados gratuitamente no Clube Aurora acumulam pontos a cada "
                    "compra faturada nas lojas físicas ou no e-commerce próprio: nível Bronze "
                    "acumula 1 ponto a cada R$ 2,00 gastos; nível Prata (acima de R$ 2.500/ano) "
                    "acumula 1,5 ponto a cada R$ 2,00; e nível Ouro (acima de R$ 6.000/ano) "
                    "acumula 2 pontos a cada R$ 2,00 gastos."
                ),
                "",
                "## Validade e Resgate de Pontos",
                (
                    "Os pontos creditados têm validade de 180 dias corridos após a confirmação "
                    "da entrega do pedido. O resgate mínimo é de 500 pontos, equivalentes a um "
                    "voucher de R$ 25,00 utilizável em qualquer categoria sem valor mínimo de "
                    "compra."
                ),
                "",
                "## Benefício de Cashback de Aniversário",
                (
                    "Durante o mês de aniversário do titular, membros Prata e Ouro recebem "
                    "cashback especial de 10% em uma compra (limitado ao teto de R$ 150,00 em "
                    "crédito), liberado 7 dias após a entrega e válido por 60 dias."
                ),
            ]
        ),
        "12_faq_sac_atendimento.md": "\n".join(
            [
                "# Base de Conhecimento do SAC Omnichannel — Lojas Aurora",
                "",
                "## Posso alterar o endereço de entrega depois que a Nota Fiscal foi emitida?",
                (
                    "Não. Por exigência fiscal da SEFAZ, após a emissão da NF-e não é possível "
                    "alterar o endereço de destino do pedido. O cliente deve solicitar "
                    "cancelamento com recusa na entrega ou aguardar o retorno ao CD para "
                    "recompra no endereço correto."
                ),
                "",
                "## Quantas tentativas de entrega a transportadora realiza?",
                (
                    "As transportadoras homologadas realizam até 3 tentativas de entrega em dias "
                    "úteis consecutivos no endereço informado. Após a terceira tentativa sem "
                    "sucesso por destinatário ausente, a mercadoria retorna ao CD de origem e o "
                    "SAC entra em contato para escolher entre reenvio ou estorno."
                ),
                "",
                "## Como funciona o serviço de montagem de móveis?",
                (
                    "Para móveis adquiridos na Lojas Aurora com serviço de montagem contratado, "
                    "a equipe credenciada agenda a visita técnica em até 5 dias úteis após a "
                    "entrega física do volume no endereço do cliente. A garantia do serviço de "
                    "montagem é de 90 dias corridos."
                ),
            ]
        ),
        "13_ata_comite_black_friday_2026.txt": "\n".join(
            [
                "ATA DE REUNIÃO — COMITÊ EXECUTIVO DE BLACK FRIDAY 2026 (LOJAS AURORA)",
                "Data: 04/09/2026 | Participantes: COO, CFO, Diretor de Logística, CTO",
                "",
                "DECISÃO 1 — Janela de Code Freeze nos Sistemas de Venda",
                (
                    "Fica decretado congelamento total de deploys (code freeze) no e-commerce, "
                    "PDV e integrações WMS entre 18 de novembro e 2 de dezembro de 2026, "
                    "permitindo apenas hotfixes críticos de severidade P1 aprovados pelo CTO."
                ),
                "",
                "DECISÃO 2 — Reforço Temporário nos Centros de Distribuição",
                (
                    "Aprovada a contratação de 180 operadores logísticos temporários para o "
                    "CD-SP01 (Cajamar) e 75 temporários para o CD-MG02 (Contagem), com "
                    "treinamento no coletor WMS concluído até 10 de novembro de 2026."
                ),
                "",
                "DECISÃO 3 — Alçada de Desconto Promocional na Black Friday",
                (
                    "Descontos promocionais de campanha ficam limitados ao teto de 35% sobre o "
                    "preço de tabela; qualquer oferta de vitrine acima de 35% requer aprovação "
                    "prévia da Diretoria Financeira com validação de margem líquida positiva."
                ),
                "",
                "DECISÃO 4 — Sala de Guerra 24x7",
                (
                    "A sala de guerra multidisciplinar (TI, Logística, SAC e Antifraude) "
                    "operará em regime contínuo 24x7 da quinta-feira 26/11 às 18h00 até "
                    "segunda-feira 30/11 às 23h59."
                ),
            ]
        ),
        "14_comunicado_fechamento_cd_antigo.txt": "\n".join(
            [
                "De: diretoria-logistica@lojasaurora.example",
                "Para: operacoes-cds@lojasaurora.example; fiscal@lojasaurora.example",
                "Data: 15/05/2026",
                "Assunto: Encerramento do Depósito Satélite CD-SP00 (Guarulhos) e Migração",
                "",
                "Prezados gestores de operações e equipe fiscal,",
                "",
                (
                    "Confirmamos que o antigo depósito satélite de Guarulhos (código CD-SP00) "
                    "encerrará definitivamente suas atividades operacionais em 30 de junho de "
                    "2026."
                ),
                "",
                (
                    "Todo o saldo remanescente de linha branca e eletrodomésticos pesados "
                    "(LIN-ELETRO-220) será transferido integralmente para o CD-SP01 em Cajamar "
                    "até 22 de junho de 2026, sem interrupção da janela de corte das 14h00."
                ),
                "",
                (
                    "A partir de 1º de julho de 2026, todas as notas fiscais de transferência "
                    "para as filiais da Grande São Paulo deverão utilizar exclusivamente o "
                    "estabelecimento remetente CD-SP01 (inscrição estadual matriz Cajamar), "
                    "sendo bloqueadas emissões vinculadas ao código CD-SP00."
                ),
            ]
        ),
    }
    written: list[Path] = []
    for name, content in docs.items():
        p = out_dir / name
        p.write_text(content.strip() + "\n", encoding="utf-8")
        written.append(p)
    return written


def generate_all(output_dir: Path = Path("data/corpus")) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    pdfs = [
        _build_01_trocas_pdf(output_dir),
        _build_02_logistica_pdf(output_dir),
        _build_03_contrato_transp_pdf(output_dir),
        _build_04_lojas_pdv_pdf(output_dir),
        _build_05_credito_pix_pdf(output_dir),
        _build_06_garantia_pdf(output_dir),
        _build_07_prevencao_perdas_pdf(output_dir),
        _build_08_marketplace_pdf(output_dir),
        _build_09_rh_comissoes_pdf(output_dir),
        _build_10_ti_erp_wms_pdf(output_dir),
    ]
    non_pdfs = _write_non_pdf_retail_docs(output_dir)
    return [*pdfs, *non_pdfs]


if __name__ == "__main__":
    generated = generate_all()
    for f in generated:
        print(f"Generated {f} ({f.stat().st_size:,} bytes)")
