import { forwardRef, useImperativeHandle, useState } from "react";

export const TESE_TIPOS = [
  { value: "rescisao_indireta", label: "Rescisão indireta", titulo: "DO PEDIDO DE RESCISÃO INDIRETA", fundamentos: ["Artigo 483 da CLT"] },
  { value: "multa_art_477", label: "Multa do art. 477", titulo: "DA MULTA DO ARTIGO 477 DA CLT", fundamentos: ["Artigo 477, § 8º da CLT"] },
  { value: "multa_art_467", label: "Multa do art. 467", titulo: "DA MULTA DO ARTIGO 467 DA CLT", fundamentos: ["Artigo 467 da CLT"] },
  { value: "estabilidade_gestante", label: "Estabilidade da gestante", titulo: "DA ESTABILIDADE GESTANTE", fundamentos: ["Artigo 391-A da CLT"] },
  { value: "horas_extras", label: "Horas extras", titulo: "DO PAGAMENTO DE HORAS EXTRAS", fundamentos: ["Artigo 7º, XIII da Constituição Federal", "Artigos 59 e seguintes da CLT"] },
  { value: "intervalo_intrajornada", label: "Intervalo intrajornada", titulo: "DO INTERVALO INTRAJORNADA", fundamentos: ["Artigo 71 da CLT", "Súmula 437 do TST"] },
  { value: "danos_morais", label: "Danos morais", titulo: "DOS DANOS MORAIS", fundamentos: ["Artigo 5º, X e XXII da Constituição Federal", "Artigos 223-A e seguintes da CLT"] },
  { value: "irrf_mes_a_mes", label: "IRRF mês a mês", titulo: "DA INCIDÊNCIA DE IRRF MÊS A MÊS", fundamentos: ["Artigo 12 da Lei nº 7.713/1988"] },
  { value: "outro", label: "Outro (digite o título)", titulo: "", fundamentos: [] }
];

const UFS = ["AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO"];

function novaTese() {
  const preset = TESE_TIPOS[0];
  return {
    tipo: preset.value,
    titulo: preset.titulo,
    narrativa: "",
    fundamentos: [{ descricao: preset.fundamentos[0] }],
    valor_total: ""
  };
}

function vazio() {
  return {
    vara: "",
    cidade_comarca: "",
    rito: "sumarissimo",
    juizo_100_digital: true,
    gratuidade_justica: true,
    local_assinatura: "",
    reclamante: { nome: "", nacionalidade: "brasileira", estado_civil: "", rg: "", cpf: "", email: "", telefone: "",
      endereco: { logradouro: "", cidade: "", uf: "", cep: "" } },
    advogado: { nome: "", oab: "", oab_uf: "SP", email: "", telefone: "" },
    reclamada: { razao_social: "", cnpj: "", endereco: { logradouro: "", cidade: "", uf: "", cep: "" } },
    emprego: { admissao: "", demissao: "", contrato_em_aberto: true, funcao: "", atividades: "",
      ultimo_salario: "", jornada_contratual: "", escala: "", intervalo_concedido: "" },
    teses: [novaTese()],
    pedidos: [{ valor: "", descricao: "" }],
    documentos_colacionados: "",
    observacoes: ""
  };
}

function limpar(valor) {
  if (valor === null || valor === undefined) return undefined;
  if (typeof valor === "string") {
    const cortado = valor.trim();
    return cortado === "" ? undefined : cortado;
  }
  return valor;
}

/** Converte o estado do formulário no JSON do Caso esperado pelo agente. */
export function buildCase(form) {
  const caso = {
    vara: form.vara === "" ? undefined : Number(form.vara),
    cidade_comarca: limpar(form.cidade_comarca),
    rito: form.rito,
    juizo_100_digital: form.juizo_100_digital,
    gratuidade_justica: form.gratuidade_justica,
    local_assinatura: limpar(form.local_assinatura),
    reclamante: {
      nome: limpar(form.reclamante.nome),
      nacionalidade: limpar(form.reclamante.nacionalidade),
      estado_civil: limpar(form.reclamante.estado_civil),
      rg: limpar(form.reclamante.rg),
      cpf: limpar(form.reclamante.cpf),
      email: limpar(form.reclamante.email),
      telefone: limpar(form.reclamante.telefone),
      endereco: {
        logradouro: limpar(form.reclamante.endereco.logradouro),
        cidade: limpar(form.reclamante.endereco.cidade),
        uf: limpar(form.reclamante.endereco.uf),
        cep: limpar(form.reclamante.endereco.cep)
      }
    },
    advogado: {
      nome: limpar(form.advogado.nome),
      oab: limpar(form.advogado.oab),
      oab_uf: limpar(form.advogado.oab_uf),
      email: limpar(form.advogado.email),
      telefone: limpar(form.advogado.telefone)
    },
    reclamada: {
      razao_social: limpar(form.reclamada.razao_social),
      cnpj: limpar(form.reclamada.cnpj),
      endereco: {
        logradouro: limpar(form.reclamada.endereco.logradouro),
        cidade: limpar(form.reclamada.endereco.cidade),
        uf: limpar(form.reclamada.endereco.uf),
        cep: limpar(form.reclamada.endereco.cep)
      }
    },
    emprego: {
      admissao: limpar(form.emprego.admissao),
      demissao: limpar(form.emprego.demissao),
      contrato_em_aberto: form.emprego.contrato_em_aberto,
      funcao: limpar(form.emprego.funcao),
      atividades: limpar(form.emprego.atividades),
      ultimo_salario: form.emprego.ultimo_salario === "" ? undefined : Number(form.emprego.ultimo_salario),
      jornada_contratual: limpar(form.emprego.jornada_contratual),
      escala: limpar(form.emprego.escala),
      intervalo_concedido: limpar(form.emprego.intervalo_concedido)
    },
    teses: form.teses
      .filter((tese) => limpar(tese.narrativa) !== undefined)
      .map((tese) => {
        const preset = TESE_TIPOS.find((item) => item.value === tese.tipo);
        return {
          tipo: tese.tipo,
          titulo: limpar(tese.titulo) || preset?.titulo || "DA TESE",
          narrativa: limpar(tese.narrativa),
          fundamentos: (tese.fundamentos ?? [])
            .filter((f) => limpar(f.descricao) !== undefined)
            .map((f) => ({ descricao: limpar(f.descricao) })),
          valor_total: tese.valor_total === "" ? undefined : Number(tese.valor_total)
        };
      }),
    pedidos: form.pedidos
      .filter((pedido) => limpar(pedido.descricao) !== undefined && pedido.valor !== "")
      .map((pedido) => ({ valor: Number(pedido.valor), descricao: limpar(pedido.descricao) })),
    documentos_colacionados: form.documentos_colacionados
      .split(",").map((doc) => doc.trim()).filter(Boolean),
    observacoes: limpar(form.observacoes)
  };
  // remove chaves com undefined para não enviar lixo ao agente
  return JSON.parse(JSON.stringify(caso));
}

export function validarCaso(form) {
  const erros = [];
  if (!form.cidade_comarca.trim()) erros.push("Informe a cidade/comarca.");
  if (!form.reclamante.nome.trim()) erros.push("Informe o nome do reclamante.");
  if (!form.reclamante.cpf.trim()) erros.push("Informe o CPF do reclamante.");
  if (!form.advogado.nome.trim()) erros.push("Informe o nome do advogado.");
  if (!form.advogado.oab.trim()) erros.push("Informe a OAB do advogado.");
  if (!form.reclamada.razao_social.trim()) erros.push("Informe a razão social da reclamada.");
  if (!form.reclamada.cnpj.trim()) erros.push("Informe o CNPJ da reclamada.");
  if (!form.emprego.admissao) erros.push("Informe a data de admissão.");
  if (!form.emprego.funcao.trim()) erros.push("Informe a função do reclamante.");
  if (form.emprego.ultimo_salario === "" || Number(form.emprego.ultimo_salario) <= 0) erros.push("Informe o último salário.");
  if (!form.teses.some((tese) => tese.narrativa.trim())) erros.push("Descreva a narrativa de pelo menos uma tese.");
  if (!form.pedidos.some((pedido) => pedido.descricao.trim() && pedido.valor !== "")) erros.push("Inclua pelo menos um pedido com valor.");
  if (!form.local_assinatura.trim()) erros.push("Informe a local de assinatura (ex.: São Paulo).");
  return erros;
}

function Field({ label, wide, children }) {
  return (
    <label className={wide ? "field-wide" : undefined}>
      {label}
      {children}
    </label>
  );
}

export const PetitionCaseForm = forwardRef(function PetitionCaseForm({ value }, ref) {
  const [form, setForm] = useState(value ?? vazio());
  const [erros, setErros] = useState([]);
  const [mostrarJson, setMostrarJson] = useState(false);

  useImperativeHandle(ref, () => ({
    buildCase: () => buildCase(form),
    validar: () => {
      const errosLocais = validarCaso(form);
      setErros(errosLocais);
      return errosLocais;
    }
  }), [form]);

  function set(caminho, valor) {
    setForm((atual) => {
      const proximo = JSON.parse(JSON.stringify(atual));
      let no = proximo;
      const partes = caminho.split(".");
      for (let i = 0; i < partes.length - 1; i += 1) {
        no = no[partes[i]];
      }
      no[partes[partes.length - 1]] = valor;
      return proximo;
    });
  }

  function atualizarTese(indice, campo, valor) {
    setForm((atual) => {
      const proximo = JSON.parse(JSON.stringify(atual));
      if (campo === "tipo") {
        const preset = TESE_TIPOS.find((item) => item.value === valor);
        proximo.teses[indice].tipo = valor;
        if (preset && preset.titulo) {
          proximo.teses[indice].titulo = preset.titulo;
          proximo.teses[indice].fundamentos = preset.fundamentos.map((f) => ({ descricao: f }));
        }
      } else {
        proximo.teses[indice][campo] = valor;
      }
      return proximo;
    });
  }

  const totalPedidos = form.pedidos.reduce((soma, pedido) => soma + (Number(pedido.valor) || 0), 0);

  return (
    <div className="case-form">
      {erros.length > 0 && (
        <div className="error-banner" role="alert">
          <ul style={{ margin: 0, paddingLeft: 18 }}>
            {erros.map((erro) => <li key={erro}>{erro}</li>)}
          </ul>
        </div>
      )}

      <fieldset>
        <legend>Dados gerais</legend>
        <div className="case-grid">
          <Field label="Vara do Trabalho">
            <input type="number" min={1} value={form.vara} onChange={(e) => set("vara", e.target.value)} placeholder="Ex.: 100" />
          </Field>
          <Field label="Cidade/comarca *">
            <input value={form.cidade_comarca} onChange={(e) => set("cidade_comarca", e.target.value)} placeholder="Ex.: São Paulo - SP" />
          </Field>
          <Field label="Rito">
            <select value={form.rito} onChange={(e) => set("rito", e.target.value)}>
              <option value="sumarissimo">Sumaríssimo</option>
              <option value="ordinario">Ordinário</option>
            </select>
          </Field>
          <Field label="Local de assinatura *">
            <input value={form.local_assinatura} onChange={(e) => set("local_assinatura", e.target.value)} placeholder="Ex.: São Paulo" />
          </Field>
          <div className="checkbox-row">
            <input id="juizo100" type="checkbox" checked={form.juizo_100_digital} onChange={(e) => set("juizo_100_digital", e.target.checked)} />
            <label htmlFor="juizo100">Juízo 100% Digital</label>
          </div>
          <div className="checkbox-row">
            <input id="gratuidade" type="checkbox" checked={form.gratuidade_justica} onChange={(e) => set("gratuidade_justica", e.target.checked)} />
            <label htmlFor="gratuidade">Justiça gratuita</label>
          </div>
        </div>
      </fieldset>

      <fieldset>
        <legend>Reclamante</legend>
        <div className="case-grid">
          <Field label="Nome completo *" wide><input value={form.reclamante.nome} onChange={(e) => set("reclamante.nome", e.target.value)} /></Field>
          <Field label="Nacionalidade"><input value={form.reclamante.nacionalidade} onChange={(e) => set("reclamante.nacionalidade", e.target.value)} /></Field>
          <Field label="Estado civil *"><input value={form.reclamante.estado_civil} onChange={(e) => set("reclamante.estado_civil", e.target.value)} placeholder="Ex.: solteira" /></Field>
          <Field label="RG *"><input value={form.reclamante.rg} onChange={(e) => set("reclamante.rg", e.target.value)} /></Field>
          <Field label="CPF *"><input value={form.reclamante.cpf} onChange={(e) => set("reclamante.cpf", e.target.value)} placeholder="000.000.000-00" /></Field>
          <Field label="Logradouro" wide><input value={form.reclamante.endereco.logradouro} onChange={(e) => set("reclamante.endereco.logradouro", e.target.value)} placeholder="Rua, nº, bairro" /></Field>
          <Field label="Cidade"><input value={form.reclamante.endereco.cidade} onChange={(e) => set("reclamante.endereco.cidade", e.target.value)} /></Field>
          <Field label="UF">
            <select value={form.reclamante.endereco.uf} onChange={(e) => set("reclamante.endereco.uf", e.target.value)}>
              <option value="">--</option>
              {UFS.map((uf) => <option key={uf} value={uf}>{uf}</option>)}
            </select>
          </Field>
          <Field label="CEP"><input value={form.reclamante.endereco.cep} onChange={(e) => set("reclamante.endereco.cep", e.target.value)} /></Field>
          <Field label="E-mail"><input type="email" value={form.reclamante.email} onChange={(e) => set("reclamante.email", e.target.value)} /></Field>
          <Field label="Telefone"><input value={form.reclamante.telefone} onChange={(e) => set("reclamante.telefone", e.target.value)} /></Field>
        </div>
      </fieldset>

      <fieldset>
        <legend>Advogado</legend>
        <div className="case-grid">
          <Field label="Nome *" wide><input value={form.advogado.nome} onChange={(e) => set("advogado.nome", e.target.value)} /></Field>
          <Field label="OAB *"><input value={form.advogado.oab} onChange={(e) => set("advogado.oab", e.target.value)} placeholder="Ex.: 298.329" /></Field>
          <Field label="UF da OAB">
            <select value={form.advogado.oab_uf} onChange={(e) => set("advogado.oab_uf", e.target.value)}>
              {UFS.map((uf) => <option key={uf} value={uf}>{uf}</option>)}
            </select>
          </Field>
          <Field label="E-mail"><input type="email" value={form.advogado.email} onChange={(e) => set("advogado.email", e.target.value)} /></Field>
          <Field label="Telefone"><input value={form.advogado.telefone} onChange={(e) => set("advogado.telefone", e.target.value)} /></Field>
        </div>
      </fieldset>

      <fieldset>
        <legend>Reclamada (empresa)</legend>
        <div className="case-grid">
          <Field label="Razão social *" wide><input value={form.reclamada.razao_social} onChange={(e) => set("reclamada.razao_social", e.target.value)} /></Field>
          <Field label="CNPJ *"><input value={form.reclamada.cnpj} onChange={(e) => set("reclamada.cnpj", e.target.value)} placeholder="00.000.000/0000-00" /></Field>
          <Field label="Logradouro" wide><input value={form.reclamada.endereco.logradouro} onChange={(e) => set("reclamada.endereco.logradouro", e.target.value)} /></Field>
          <Field label="Cidade"><input value={form.reclamada.endereco.cidade} onChange={(e) => set("reclamada.endereco.cidade", e.target.value)} /></Field>
          <Field label="UF">
            <select value={form.reclamada.endereco.uf} onChange={(e) => set("reclamada.endereco.uf", e.target.value)}>
              <option value="">--</option>
              {UFS.map((uf) => <option key={uf} value={uf}>{uf}</option>)}
            </select>
          </Field>
          <Field label="CEP"><input value={form.reclamada.endereco.cep} onChange={(e) => set("reclamada.endereco.cep", e.target.value)} /></Field>
        </div>
      </fieldset>

      <fieldset>
        <legend>Vínculo de emprego</legend>
        <div className="case-grid">
          <Field label="Admissão *"><input type="date" value={form.emprego.admissao} onChange={(e) => set("emprego.admissao", e.target.value)} /></Field>
          <Field label="Demissão"><input type="date" value={form.emprego.demissao} onChange={(e) => set("emprego.demissao", e.target.value)} /></Field>
          <div className="checkbox-row">
            <input id="contratoAberto" type="checkbox" checked={form.emprego.contrato_em_aberto} onChange={(e) => set("emprego.contrato_em_aberto", e.target.checked)} />
            <label htmlFor="contratoAberto">Contrato em aberto (sem demissão)</label>
          </div>
          <Field label="Função *"><input value={form.emprego.funcao} onChange={(e) => set("emprego.funcao", e.target.value)} /></Field>
          <Field label="Atividades descritas *" wide><textarea rows={2} value={form.emprego.atividades} onChange={(e) => set("emprego.atividades", e.target.value)} /></Field>
          <Field label="Último salário (R$) *"><input type="number" min={0} step="0.01" value={form.emprego.ultimo_salario} onChange={(e) => set("emprego.ultimo_salario", e.target.value)} /></Field>
          <Field label="Jornada contratual"><input value={form.emprego.jornada_contratual} onChange={(e) => set("emprego.jornada_contratual", e.target.value)} placeholder="Ex.: 7 horas diárias e 42 semanais" /></Field>
          <Field label="Escala"><input value={form.emprego.escala} onChange={(e) => set("emprego.escala", e.target.value)} placeholder="Ex.: escala 6x1, 07h às 15h" /></Field>
          <Field label="Intervalo concedido"><input value={form.emprego.intervalo_concedido} onChange={(e) => set("emprego.intervalo_concedido", e.target.value)} placeholder="Ex.: 20 minutos" /></Field>
        </div>
      </fieldset>

      <fieldset>
        <legend>Teses / fundamentos de mérito</legend>
        {form.teses.map((tese, indice) => (
          <div className="case-card" key={indice}>
            <div className="case-card-head">
              <strong>Tese {indice + 1}</strong>
              {form.teses.length > 1 && (
                <button type="button" className="btn btn-ghost btn-small"
                  onClick={() => setForm((atual) => ({ ...atual, teses: atual.teses.filter((_, i) => i !== indice) }))}>
                  Remover
                </button>
              )}
            </div>
            <div className="case-grid">
              <Field label="Tipo de tese">
                <select value={tese.tipo} onChange={(e) => atualizarTese(indice, "tipo", e.target.value)}>
                  {TESE_TIPOS.map((tipo) => <option key={tipo.value} value={tipo.value}>{tipo.label}</option>)}
                </select>
              </Field>
              <Field label="Valor do pedido (R$, opcional)">
                <input type="number" min={0} step="0.01" value={tese.valor_total ?? ""}
                  onChange={(e) => atualizarTese(indice, "valor_total", e.target.value)} />
              </Field>
              <Field label="Título da seção" wide>
                <input value={tese.titulo} onChange={(e) => atualizarTese(indice, "titulo", e.target.value)} placeholder="Ex.: DO PEDIDO DE RESCISÃO INDIRETA" />
              </Field>
              <Field label="Narrativa dos fatos (o que aconteceu) *" wide>
                <textarea rows={4} value={tese.narrativa} onChange={(e) => atualizarTese(indice, "narrativa", e.target.value)}
                  placeholder="Descreva os fatos: atrasos de salário, sobrecarga, assédio, atropelo de jornada etc." />
              </Field>
            </div>
            <div className="case-block">
              <span className="case-fund-label">Fundamentação jurídica</span>
              {(tese.fundamentos ?? []).map((fundamento, fIndex) => (
                <div className="case-fund-row" key={fIndex}>
                  <input value={fundamento.descricao}
                    onChange={(e) => {
                      const novos = tese.fundamentos.map((f, i) => (i === fIndex ? { ...f, descricao: e.target.value } : f));
                      atualizarTese(indice, "fundamentos", novos);
                    }}
                    placeholder="Ex.: Artigo 483 da CLT / Súmula 126 do TST" />
                  {tese.fundamentos.length > 1 && (
                    <button type="button" className="btn btn-ghost btn-small" aria-label="Remover fundamento"
                      onClick={() => atualizarTese(indice, "fundamentos", tese.fundamentos.filter((_, i) => i !== fIndex))}>
                      ×
                    </button>
                  )}
                </div>
              ))}
              <div>
                <button type="button" className="btn btn-ghost btn-small"
                  onClick={() => atualizarTese(indice, "fundamentos", [...(tese.fundamentos ?? []), { descricao: "" }])}>
                  + Adicionar fundamento
                </button>
              </div>
            </div>
          </div>
        ))}
        <button type="button" className="btn" onClick={() => setForm((atual) => ({ ...atual, teses: [...atual.teses, novaTese()] }))}>
          + Adicionar tese
        </button>
      </fieldset>

      <fieldset>
        <legend>Pedidos</legend>
        {form.pedidos.map((pedido, indice) => (
          <div className="case-pedido-row" key={indice}>
            <input type="number" min={0} step="0.01" aria-label={`Valor do pedido ${indice + 1} (R$)`} value={pedido.valor}
              placeholder="Valor (R$)"
              onChange={(e) => set(`pedidos.${indice}.valor`, e.target.value)} />
            <input type="text" aria-label={`Descrição do pedido ${indice + 1}`} value={pedido.descricao}
              placeholder={`Pedido ${indice + 1} — Ex.: Multa do artigo 477 da CLT`}
              onChange={(e) => set(`pedidos.${indice}.descricao`, e.target.value)} />
            {form.pedidos.length > 1 && (
              <button type="button" className="btn btn-ghost btn-small" aria-label="Remover pedido"
                onClick={() => setForm((atual) => ({ ...atual, pedidos: atual.pedidos.filter((_, i) => i !== indice) }))}>
                ×
              </button>
            )}
          </div>
        ))}
        <div className="case-add-row" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
          <button type="button" className="btn"
            onClick={() => setForm((atual) => ({ ...atual, pedidos: [...atual.pedidos, { valor: "", descricao: "" }] }))}>
            + Adicionar pedido
          </button>
          <div className="case-total">
            <span>Total (valor da causa)</span>
            <span>{totalPedidos.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</span>
          </div>
        </div>
      </fieldset>

      <fieldset>
        <legend>Complemento</legend>
        <div className="case-grid">
          <Field label="Documentos colacionados (separados por vírgula)" wide>
            <input value={form.documentos_colacionados} onChange={(e) => set("documentos_colacionados", e.target.value)}
              placeholder="Ex.: CTPS, Cartão de ponto, Contracheque" />
          </Field>
          <Field label="Observações gerais" wide>
            <textarea rows={3} value={form.observacoes} onChange={(e) => set("observacoes", e.target.value)}
              placeholder="Informações extras que a IA deve considerar (opcional)" />
          </Field>
        </div>
      </fieldset>

      <div style={{ marginTop: 4 }}>
        <button type="button" className="btn btn-ghost btn-small" onClick={() => setMostrarJson((atual) => !atual)}>
          {mostrarJson ? "Ocultar JSON gerado" : "Ver JSON gerado (avançado)"}
        </button>
        {mostrarJson && (
          <pre className="muted small" style={{ marginTop: 8, background: "#f4f4f4", padding: 12, borderRadius: 8, overflowX: "auto" }}>
            {JSON.stringify(buildCase(form), null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
});
