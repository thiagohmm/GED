package br.com.ged.application.service.office;



import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CreateOfficeRequest(@NotBlank @Size(max = 120) String name) {
}
