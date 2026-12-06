package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.DocumentVersionPort;


import br.com.ged.domain.document.Document;
import br.com.ged.domain.document.DocumentVersion;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface DocumentVersionRepository extends DocumentVersionPort, JpaRepository<DocumentVersion, Long> {

    List<DocumentVersion> findByDocumentOrderByVersionNumberDesc(Document document);

    Optional<DocumentVersion> findTopByDocumentOrderByVersionNumberDesc(Document document);

    Optional<DocumentVersion> findByDocumentAndVersionNumber(Document document, int versionNumber);
}
