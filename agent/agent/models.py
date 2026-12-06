"""Modelos de dados do caso — tudo que o agente precisa receber para montar a inicial.

Os campos espelham a estrutura do modelo `inicial.docx`:

1. Endereçamento (vara, cidade/UF)
2. Qualificação do reclamante (nome, nacionalidade, estado civil, RG, CPF, endereço)
3. Qualificação do advogado (nome, OAB/UF, e-mail, telefone)
4. Qualificação da reclamada (razão social, CNPJ, endereço, CEP)
5. Rito (sumaríssimo/ordinário) e opção "Juízo 100% Digital"
6. Dados do contrato de trabalho (admissão, função, salário, jornada, atividades)
7. Teses de mérito (rescisão indireta, multas 477/467, estabilidade gestante,
   horas extras, intervalo intrajornada, dano moral, IRRF, outras) — cada uma com
   narrativa fática, fundamentos legais e valor
8. Pedidos com valores (itens a/b/c... do modelo)
9. Gratuidade de justiça, ofícios, documentos colacionados
10. Valor da causa, local e data
"""

from __future__ import annotations

import datetime as dt
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class Rito(str, Enum):
    SUMARISSIMO = "sumarissimo"
    ORDINARIO = "ordinario"


class TeseTipo(str, Enum):
    RESCISAO_INDIRETA = "rescisao_indireta"
    MULTA_ART_477 = "multa_art_477"
    MULTA_ART_467 = "multa_art_467"
    ESTABILIDADE_GESTANTE = "estabilidade_gestante"
    HORAS_EXTRAS = "horas_extras"
    INTERVALO_INTRAJORNADA = "intervalo_intrajornada"
    DANOS_MORAIS = "danos_morais"
    IRRF = "irrf_mes_a_mes"
    OUTRO = "outro"


class Endereco(BaseModel):
    logradouro: str = Field(..., description="Ex.: Avenida irerê, nº 1892, Planalto Paulista")
    cidade: str = Field(..., description="Ex.: São Paulo")
    uf: str = Field(..., max_length=2, description="Ex.: SP")
    cep: Optional[str] = Field(None, description="Ex.: 04064-004")


class Reclamante(BaseModel):
    nome: str
    nacionalidade: str = "brasileira"
    estado_civil: str = Field(..., description="Ex.: solteira, casada, dividida")
    rg: str
    cpf: str
    endereco: Endereco
    email: Optional[str] = Field(None, description="Usado na seção Juízo 100% Digital")
    telefone: Optional[str] = Field(None, description="Usado na seção Juízo 100% Digital")


class Advogado(BaseModel):
    nome: str
    oab: str = Field(..., description="Número da OAB, Ex.: 298.329")
    oab_uf: str = Field(..., max_length=2, description="UF da OAB, Ex.: SP")
    email: Optional[str] = None
    telefone: Optional[str] = None


class Reclamada(BaseModel):
    razao_social: str
    cnpj: str
    endereco: Endereco


class Emprego(BaseModel):
    admissao: dt.date
    demissao: Optional[dt.date] = Field(
        None, description="Nulo se contrato em aberto (dispensa/termo rescisório não assinado)"
    )
    contrato_em_aberto: bool = Field(
        True, description="True quando o vínculo permanece formalmente em aberto"
    )
    funcao: str = Field(..., description="Ex.: Auxiliar de Limpeza")
    atividades: str = Field(..., description="Descrição das atividades desempenhadas")
    ultimo_salario: float = Field(..., gt=0, description="Ex.: 1717.20")
    jornada_contratual: Optional[str] = Field(
        None, description="Ex.: 7 horas diárias e 42 horas semanais"
    )
    escala: Optional[str] = Field(
        None, description="Ex.: escala 6x1, das 07h00 às 15h00..."
    )
    intervalo_concedido: Optional[str] = Field(
        None, description="Intervalo intrajornada efetivamente concedido. Ex.: 20 minutos"
    )


class Fundamento(BaseModel):
    descricao: str = Field(
        ..., description="Ex.: Artigo 483 da CLT, alíneas b, c, d e e"
    )
    citacao: Optional[str] = Field(
        None, description="Texto da norma/súmula/decisão a ser transcrito, se aplicável"
    )
    referencia: Optional[str] = Field(
        None, description="Ex.: Processo RAg-0000367-98.2023.5.17.0008 (TST)"
    )


class Tese(BaseModel):
    tipo: TeseTipo
    titulo: str = Field(..., description="Título da seção. Ex.: DO PEDIDO DE RESCISÃO INDIRETA")
    narrativa: str = Field(
        ..., description="Fatos do caso que fundamentam a tese (o LLM redige o direito)"
    )
    fundamentos: list[Fundamento] = Field(default_factory=list)
    valores_parcela: Optional[dict[str, float]] = Field(
        None, description="Parcelas que compõem o pedido, Ex.: {'saldo de salário': 1717.20}"
    )
    valor_total: Optional[float] = Field(
        None, description="Valor total da tese (soma se não informado)"
    )


class Pedido(BaseModel):
    valor: float = Field(..., gt=0)
    descricao: str = Field(..., description="Descrição do pedido. Ex.: Multa do artigo 477 da CLT")


class Caso(BaseModel):
    """Caso completo para geração da petição inicial."""

    # Endereçamento
    vara: int = Field(..., description="Número da Vara do Trabalho. Ex.: 100")
    cidade_comarca: str = Field(..., description="Ex.: São Paulo - SP")

    # Partes
    reclamante: Reclamante
    advogado: Advogado
    reclamada: Reclamada

    # Tramitação
    rito: Rito = Rito.SUMARISSIMO
    juizo_100_digital: bool = True
    gratuidade_justica: bool = True
    expedicao_oficios: list[str] = Field(
        default_factory=lambda: ["DRT", "INSS", "SRF", "CEF"],
        description="Órgãos para os quais requer expedição de ofícios",
    )

    # Vínculo
    emprego: Emprego

    # Mérito
    teses: list[Tese] = Field(..., min_length=1)

    # Pedidos (itens a), b), c)... do modelo; incl. juros/correção se desejado)
    pedidos: list[Pedido] = Field(..., min_length=1)

    # Extras
    valor_causa: Optional[float] = Field(
        None, description="Se nulo, o agente soma os pedidos automaticamente"
    )
    local_assinatura: str = Field(..., description="Ex.: São Paulo")
    data: Optional[dt.date] = Field(None, description="Se nulo, usa a data atual")
    documentos_colacionados: list[str] = Field(
        default_factory=list, description="Nomes dos documentos anexados (CTPS, laudos, cartões...)"
    )
    observacoes: Optional[str] = Field(
        None, description="Instruções extras ao redator (tom, pedidos especiais, etc.)"
    )

    @model_validator(mode="after")
    def _calcular_valor_causa(self) -> "Caso":
        if self.valor_causa is None:
            self.valor_causa = round(sum(p.valor for p in self.pedidos), 2)
        return self

    def valor_causa_final(self) -> float:
        return self.valor_causa or round(sum(p.valor for p in self.pedidos), 2)
