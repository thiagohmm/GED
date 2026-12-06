package br.com.ged.application.service.search;



import br.com.ged.domain.document.DocumentKind;
import br.com.ged.domain.document.DocumentStatus;

import java.time.Instant;

public record SearchResultItem(Long documentId, int versionNumber, String documentName, DocumentKind kind,
                                DocumentStatus status, String folderPath, String snippet, Instant uploadedAt) {
}
