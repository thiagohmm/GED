package br.com.ged.application.service.document;



import jakarta.validation.constraints.NotNull;

public record MoveDocumentRequest(@NotNull Long targetFolderId) {
}
