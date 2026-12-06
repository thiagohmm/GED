package br.com.ged.application.service.folder;



import jakarta.validation.constraints.NotNull;

public record AssignRootFolderRequest(@NotNull Long projectId, @NotNull Long assignedAttorneyId) {
}
