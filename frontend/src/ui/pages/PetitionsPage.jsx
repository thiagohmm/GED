import { folderTree, generatePetition, listProjects } from "../../api/ged";
import { apiErrorMessage } from "../../api/client";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AiChat } from "../components/AiChat";
import { PetitionCaseForm } from "./PetitionCaseForm";

const PROVIDERS = [
  { value: "deepseek", label: "DeepSeek (deepseek-chat)" },
  { value: "openai", label: "ChatGPT / OpenAI (gpt-4o-mini)" },
  { value: "gemini", label: "Google Gemini (gemini-2.0-flash)" },
  { value: "claude", label: "Claude / Anthropic (claude-sonnet)" }
];

/** Localiza a pasta raiz "Documentos" de um cliente (projeto) na árvore de pastas. */
function pastaDocumentosDoCliente(tree, projectId) {
  for (const root of tree ?? []) {
    if (root.projectId === projectId) {
      return root;
    }
  }
  return null;
}

export function PetitionsPage() {
  const [clients, setClients] = useState([]);
  const [tree, setTree] = useState([]);
  const [clientId, setClientId] = useState("");
  const [name, setName] = useState("");
  const [provider, setProvider] = useState("deepseek");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [generating, setGenerating] = useState(false);
  const caseFormRef = useRef(null);

  // chat de correção (após gerar)
  const [document, setDocument] = useState(null);

  useEffect(() => {
    Promise.all([folderTree(), listProjects()])
      .then(([folderTreeData, projects]) => {
        setTree(folderTreeData);
        setClients(projects);
      })
      .catch((loadError) => setError(apiErrorMessage(loadError)));
  }, []);

  const pastaDestino = clientId ? pastaDocumentosDoCliente(tree, Number(clientId)) : null;

  function handleClientChange(value) {
    setClientId(value);
    const client = clients.find((item) => item.id === Number(value));
    if (client) {
      setName(client.name);
    }
  }

  async function handleGenerate(event) {
    event.preventDefault();
    setError("");
    setNotice("");
    const erros = caseFormRef.current.validar();
    if (erros.length > 0) {
      setError("Corrija os campos destacados no formulário antes de gerar.");
      return;
    }
    if (!clientId) {
      setError("Selecione o cliente.");
      return;
    }
    if (!pastaDestino) {
      setError("Este cliente ainda não tem a pasta \"Documentos\". Reabra a página ou cadastre o cliente novamente.");
      return;
    }
    const caseData = caseFormRef.current.buildCase();
    setGenerating(true);
    try {
      const created = await generatePetition({
        folderId: pastaDestino.id,
        name: (name.trim() || "Inicial") + ".docx",
        provider,
        caseData
      });
      setDocument(created);
      setNotice(`Documento "${created.name}" criado em Iniciais › ${pastaDestino.name}. Use o chat abaixo para corrigir o arquivo.`);
    } catch (generateError) {
      setError(apiErrorMessage(generateError));
    } finally {
      setGenerating(false);
    }
  }

  return (
    <section className="main-panel wide">
      <h1>Iniciais com IA</h1>
      <p className="muted small">
        Escolha o cliente — a petição inicial é gerada na pasta <strong>Documentos</strong> dele,
        com o nome do cliente (você pode renomear). Depois, use o chat para corrigir o arquivo
        (cada correção gera uma nova versão).
      </p>

      {error && <div className="error-banner" role="alert">{error}</div>}
      {notice && <div className="notice-banner">{notice}</div>}

      {!document ? (
        <form onSubmit={handleGenerate}>
          <div className="panel-card">
            <h2>Destino e modelo</h2>
            <div className="case-grid">
              <label>
                Cliente
                <select value={clientId} onChange={(event) => handleClientChange(event.target.value)} required>
                  <option value="">Selecione o cliente…</option>
                  {clients.map((client) => (
                    <option key={client.id} value={client.id}>{client.name}</option>
                  ))}
                </select>
              </label>
              <label>
                Nome do documento
                <input
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  placeholder="Ex.: JOAO CARLOS.docx"
                />
              </label>
              <label>
                Modelo de IA
                <select value={provider} onChange={(event) => setProvider(event.target.value)}>
                  {PROVIDERS.map((item) => (
                    <option key={item.value} value={item.value}>{item.label}</option>
                  ))}
                </select>
              </label>
            </div>
            {clientId && !pastaDestino && (
              <p className="muted small" style={{ marginTop: 8 }}>
                ⚠ Este cliente ainda não tem a pasta "Documentos" (clientes cadastrados antes da
                automação). Cadastre o cliente novamente no acervo para criá-la.
              </p>
            )}
            {clientId && pastaDestino && (
              <p className="muted small" style={{ marginTop: 8 }}>
                📁 Destino: <strong>Cliente › Documentos › Iniciais</strong> (subpasta criada automaticamente,
                separada dos demais documentos do cliente)
              </p>
            )}
          </div>

          <PetitionCaseForm ref={caseFormRef} />

          <div className="panel-card" style={{ display: "flex", justifyContent: "flex-end" }}>
            <button type="submit" className="btn btn-primary" disabled={generating}>
              {generating ? "Gerando… (pode levar de 1 a 3 minutos)" : "Gerar inicial"}
            </button>
          </div>
        </form>
      ) : (
        <div className="panel-card">
          <h2>
            {document.name} — versão {document.currentVersion}
          </h2>
          <p className="muted small">
            <Link to={`/documents/${document.id}`}>Abrir no editor / fluxo do GED</Link>
          </p>
          <AiChat
            documentId={document.id}
            provider={provider}
            onDocumentUpdated={setDocument}
            emptyHint="A inicial foi gerada. Peça as correções que quiser (valores, teses, textos) e a IA aplica direto no arquivo."
            quickSuggestions={[
              "Revise a ortografia e a gramática do documento inteiro",
              "Formalize o tom da peça com linguagem jurídica mais técnica",
              "Deixe o texto mais objetivo, eliminando repetições"
            ]}
          />
        </div>
      )}
    </section>
  );
}
