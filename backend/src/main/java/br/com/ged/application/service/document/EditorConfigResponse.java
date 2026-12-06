package br.com.ged.application.service.document;



import java.util.Map;

public record EditorConfigResponse(String documentServerUrl, Map<String, Object> config) {
}
