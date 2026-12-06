package br.com.ged.application.port.out;

import br.com.ged.domain.document.Document;
import br.com.ged.domain.document.DocumentVersion;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de versoes de documento. Implementada pelo adapter JPA. */
public interface DocumentVersionPort {

    DocumentVersion save(DocumentVersion version);

    Optional<DocumentVersion> findById(Long id);

    List<DocumentVersion> findAll();

    List<DocumentVersion> findByDocumentOrderByVersionNumberDesc(Document document);

    Optional<DocumentVersion> findTopByDocumentOrderByVersionNumberDesc(Document document);

    Optional<DocumentVersion> findByDocumentAndVersionNumber(Document document, int versionNumber);
}