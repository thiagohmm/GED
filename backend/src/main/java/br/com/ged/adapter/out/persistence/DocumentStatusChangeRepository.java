package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.DocumentStatusChangePort;


import br.com.ged.domain.document.DocumentStatusChange;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface DocumentStatusChangeRepository extends DocumentStatusChangePort, JpaRepository<DocumentStatusChange, Long> {

    List<DocumentStatusChange> findByDocumentIdOrderByChangedAtDesc(Long documentId);
}
