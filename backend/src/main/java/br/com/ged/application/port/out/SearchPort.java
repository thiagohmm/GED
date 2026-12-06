package br.com.ged.application.port.out;


import br.com.ged.application.service.search.SearchResultItem;

import br.com.ged.domain.document.DocumentStatus;
import br.com.ged.domain.document.DocumentVersion;

import java.util.List;
import java.util.function.Function;

public interface SearchPort {

    /** true se a busca foi habilitada por configuracao (independente de disponibilidade em tempo real). */
    boolean isEnabled();

    boolean isAvailable();

    /**
     * true se o indice existe mas o mapeamento (analyzer) difere do atual, indicando
     * reindexacao para aplicar a nova estrutura.
     */
    boolean needsReindex();

    void ensureIndex();

    long countVersions();

    void indexAll(List<DocumentVersion> versions, Function<DocumentVersion, String> folderPathOf);

    void indexVersion(DocumentVersion version, String folderPath);

    void deleteVersions(Long documentId);

    /** Remove todos os documentos do indice (reindexacao completa). */
    void clearIndex();

    List<SearchResultItem> search(String query, DocumentStatus status);
}
