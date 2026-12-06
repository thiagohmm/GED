package br.com.ged.application.service.petition;



import jakarta.validation.constraints.NotBlank;

public record ChatMessageDto(@NotBlank String role, @NotBlank String content) {
}
