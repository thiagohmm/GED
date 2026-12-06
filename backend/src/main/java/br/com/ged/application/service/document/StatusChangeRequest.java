package br.com.ged.application.service.document;


import br.com.ged.domain.document.DocumentStatus;

import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record StatusChangeRequest(@NotNull DocumentStatus to, @Size(max = 500) String note) {
}
