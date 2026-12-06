import { useEffect, useRef, useState } from "react";

/**
 * Diálogo modal no padrão visual do GED, no lugar dos window.confirm/prompt.
 *
 * Uso:
 *   const ok = await confirmDialog({ title, message, danger: true });
 *   const value = await promptDialog({ title, message, initialValue });
 *
 * confirmDialog resolve true/false; promptDialog resolve o texto ou null
 * quando cancelado. O componente <DialogHost/> precisa estar montado uma
 * única vez na árvore (App).
 */

let notify = null;

function openDialog(config) {
  return new Promise((resolve) => {
    if (!notify) {
      resolve(null);
      return;
    }
    notify({ ...config, resolve });
  });
}

export function confirmDialog({ title, message, confirmLabel = "Confirmar", danger = false }) {
  return openDialog({ title, message, confirmLabel, danger }).then((result) => result === true);
}

export function promptDialog({ title, message, initialValue = "", placeholder = "", confirmLabel = "Salvar" }) {
  return openDialog({ title, message, initialValue, placeholder, confirmLabel, withInput: true });
}

export function DialogHost() {
  const [dialog, setDialog] = useState(null);
  const [value, setValue] = useState("");
  const inputRef = useRef(null);
  const confirmRef = useRef(null);

  useEffect(() => {
    notify = (config) => {
      setValue(config.initialValue ?? "");
      setDialog(config);
    };
    return () => { notify = null; };
  }, []);

  useEffect(() => {
    if (!dialog) return undefined;
    const target = dialog.withInput ? inputRef.current : confirmRef.current;
    target?.focus();
    if (dialog.withInput) {
      inputRef.current?.select();
    }
    function onKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        close(dialog.withInput ? null : false);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dialog]);

  function close(result) {
    dialog?.resolve(result);
    setDialog(null);
  }

  if (!dialog) return null;

  return (
    <div
      className="ged-dialog-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          close(dialog.withInput ? null : false);
        }
      }}
    >
      <div className={`ged-dialog${dialog.danger ? " ged-dialog-danger" : ""}`} role="dialog" aria-modal="true">
        <h2 className="ged-dialog-title">{dialog.title}</h2>
        {dialog.message && <p className="ged-dialog-message">{dialog.message}</p>}
        {dialog.withInput && (
          <input
            ref={inputRef}
            className="ged-dialog-input"
            value={value}
            placeholder={dialog.placeholder}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                close(value);
              }
            }}
          />
        )}
        <div className="ged-dialog-actions">
          <button type="button" className="btn btn-ghost" onClick={() => close(dialog.withInput ? null : false)}>
            Cancelar
          </button>
          <button
            ref={confirmRef}
            type="button"
            className={`btn ${dialog.danger ? "btn-danger" : "btn-primary"}`}
            onClick={() => close(dialog.withInput ? value : true)}
          >
            {dialog.confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
