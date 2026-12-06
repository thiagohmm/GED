package br.com.ged.application.port.out;

import br.com.ged.domain.document.DocumentStatusChange;

import java.util.List;

/** Porta de persistencia do historico de status de documentos. Implementada pelo adapter JPA. */
public interface DocumentStatusChangePort {

    DocumentStatusChange save(DocumentStatusChange change);

    List<DocumentStatusChange> findByDocumentIdOrderByChangedAtDesc(Long documentId);
}