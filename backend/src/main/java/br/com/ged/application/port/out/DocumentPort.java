package br.com.ged.application.port.out;

import br.com.ged.domain.document.Document;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de documentos. Implementada pelo adapter JPA. */
public interface DocumentPort {

    Document save(Document document);

    Document saveAndFlush(Document document);

    Optional<Document> findById(Long id);

    List<Document> findAll();

    List<Document> findAllById(Iterable<Long> ids);

    long count();

    void delete(Document document);

    void flush();

    Optional<Document> findByFolderIdAndNameIgnoreCase(Long folderId, String name);

    Optional<Document> findByFolderIdAndNameIgnoreCaseForUpdate(Long folderId, String name);

    Optional<Document> findByIdForUpdate(Long id);

    List<Document> findByFolderIdSortedByName(Long folderId);

    boolean existsByFolderId(Long folderId);
}