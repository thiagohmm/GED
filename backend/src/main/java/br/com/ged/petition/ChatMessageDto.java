package br.com.ged.petition;

import jakarta.validation.constraints.NotBlank;

public record ChatMessageDto(@NotBlank String role, @NotBlank String content) {
}
