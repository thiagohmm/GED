package br.com.ged.application.service.project;



import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ProjectRequest(
        @NotBlank @Size(max = 120) String name,
        Long officeId,
        Long assignedAttorneyId) {

    public ProjectRequest(String name, Long officeId) {
        this(name, officeId, null);
    }
}
