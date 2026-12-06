package br.com.ged.application.service.petition;

import com.fasterxml.jackson.annotation.JsonProperty;

public record GenerateResult(String text, @JsonProperty("docx_base64") String docxBase64,
                             String provider, String model) {
}