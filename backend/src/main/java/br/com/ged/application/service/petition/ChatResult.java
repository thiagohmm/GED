package br.com.ged.application.service.petition;

import com.fasterxml.jackson.annotation.JsonProperty;

public record ChatResult(String reply, String text, @JsonProperty("docx_base64") String docxBase64,
                         String provider, String model) {
}