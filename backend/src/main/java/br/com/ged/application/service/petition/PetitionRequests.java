package br.com.ged.application.service.petition;



import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

import java.util.List;
import java.util.Map;

public class PetitionRequests {

    public record GenerateRequest(
            @NotNull Long folderId,
            @NotBlank @Size(max = 180) String name,
            @NotBlank String provider,
            String model,
            @NotNull Map<String, Object> caseData) {
    }

    public record ChatRequest(
            @NotBlank String provider,
            String model,
            @NotBlank @Size(max = 4000) String instruction,
            @Size(max = 12) List<ChatMessageDto> history) {
    }
}
