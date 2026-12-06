import { apiErrorMessage } from "../../api/client";
import { petitionChat } from "../../api/ged";
import { useEffect, useRef, useState } from "react";

const PROVIDERS = [
  { value: "deepseek", label: "DeepSeek" },
  { value: "openai", label: "ChatGPT" },
  { value: "gemini", label: "Gemini" },
  { value: "claude", label: "Claude" }
];

/**
 * Chat de correção de documento no estilo ChatGPT.
 * Cada instrução enviada gera uma nova versão do documento no GED.
 */
export function AiChat({
  documentId,
  provider,
  onProviderChange,
  showProviderSelect = false,
  onDocumentUpdated,
  emptyHint = "Peça uma correção e a IA aplica diretamente no arquivo.",
  quickSuggestions = []
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);
  const textareaRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, busy]);

  useEffect(() => {
    const node = textareaRef.current;
    if (!node) return;
    node.style.height = "auto";
    node.style.height = `${Math.min(node.scrollHeight, 160)}px`;
  }, [input]);

  async function send(text) {
    const instruction = (text ?? input).trim();
    if (!instruction || busy) return;
    setInput("");
    setError("");
    const history = messages.slice(-6).map((m) => ({ role: m.role, content: m.content }));
    setMessages((current) => [...current, { role: "user", content: instruction }]);
    setBusy(true);
    try {
      const result = await petitionChat(documentId, { provider, instruction, history });
      onDocumentUpdated?.(result.document);
      setMessages((current) => [
        ...current,
        { role: "assistant", content: result.reply, version: result.document?.currentVersion }
      ]);
    } catch (chatError) {
      setError(apiErrorMessage(chatError));
      setMessages((current) => [
        ...current,
        { role: "assistant", content: `⚠ ${apiErrorMessage(chatError)}`, failed: true }
      ]);
    } finally {
      setBusy(false);
    }
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="ai-chat">
      <div className="ai-chat-header">
        <div className="ai-chat-title">
          <span className="ai-avatar ai-avatar-sm">✦</span>
          <div>
            <strong>Assistente IA</strong>
            <p className="muted small">Correções são salvas como nova versão do documento</p>
          </div>
        </div>
        {showProviderSelect ? (
          <select
            aria-label="Modelo de IA"
            className="ai-provider-select"
            value={provider}
            onChange={(event) => onProviderChange?.(event.target.value)}
          >
            {PROVIDERS.map((item) => (
              <option key={item.value} value={item.value}>{item.label}</option>
            ))}
          </select>
        ) : (
          <span className="badge badge-word">{provider}</span>
        )}
      </div>

      <div className="ai-chat-messages" ref={scrollRef}>
        {messages.length === 0 && (
          <div className="ai-chat-empty">
            <span className="ai-avatar">✦</span>
            <p>{emptyHint}</p>
            {quickSuggestions.length > 0 && (
              <div className="ai-quick">
                {quickSuggestions.map((suggestion) => (
                  <button key={suggestion} type="button" className="ai-quick-chip" disabled={busy} onClick={() => send(suggestion)}>
                    {suggestion}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {messages.map((message, index) => (
          <div key={index} className={`ai-msg ai-msg-${message.role}${message.failed ? " ai-msg-failed" : ""}`}>
            {message.role === "assistant" && <span className="ai-avatar ai-avatar-sm">✦</span>}
            <div className="ai-bubble">
              <p>{message.content}</p>
              {message.version && (
                <span className="ai-version-tag">✓ versão {message.version} salva</span>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="ai-msg ai-msg-assistant">
            <span className="ai-avatar ai-avatar-sm">✦</span>
            <div className="ai-typing"><span /><span /><span /></div>
          </div>
        )}
      </div>

      {error && <div className="ai-chat-error">{error}</div>}

      <form
        className="ai-composer"
        onSubmit={(event) => { event.preventDefault(); send(); }}
      >
        <textarea
          ref={textareaRef}
          rows={1}
          placeholder="Peça uma correção… (Enter envia, Shift+Enter quebra linha)"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={busy}
        />
        <button
          type="submit"
          className="ai-send"
          disabled={busy || !input.trim()}
          aria-label="Enviar"
        >
          ↑
        </button>
      </form>
    </div>
  );
}
