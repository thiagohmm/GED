package br.com.ged.adapter.out.search;


import br.com.ged.application.port.out.SearchPort;
import br.com.ged.application.service.search.SearchResultItem;

import br.com.ged.domain.document.DocumentStatus;
import br.com.ged.domain.document.DocumentVersion;
import br.com.ged.domain.exception.ServiceUnavailableException;

import java.util.List;
import java.util.function.Function;

public class NoopIndexingService implements SearchPort {

    @Override
    public boolean isEnabled() {
        return false;
    }

    @Override
    public boolean isAvailable() {
        return false;
    }

    @Override
    public boolean needsReindex() {
        return false;
    }

    @Override
    public void ensureIndex() {
    }

    @Override
    public long countVersions() {
        return 0;
    }

    @Override
    public void indexAll(List<DocumentVersion> versions, Function<DocumentVersion, String> folderPathOf) {
    }

    @Override
    public void indexVersion(DocumentVersion version, String folderPath) {
    }

    @Override
    public void deleteVersions(Long documentId) {
    }

    @Override
    public void clearIndex() {
    }

    @Override
    public List<SearchResultItem> search(String query, DocumentStatus status) {
        throw new ServiceUnavailableException("Busca indisponivel.");
    }
}
