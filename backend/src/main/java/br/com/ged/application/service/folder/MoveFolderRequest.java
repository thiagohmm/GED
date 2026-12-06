package br.com.ged.application.service.folder;



import jakarta.validation.constraints.NotNull;

public record MoveFolderRequest(@NotNull Long targetFolderId) {
}
