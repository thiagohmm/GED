package br.com.ged.adapter.out.petition;


import br.com.ged.application.port.out.PetitionAgentPort;
import br.com.ged.application.service.petition.ChatMessageDto;
import br.com.ged.application.service.petition.ChatResult;
import br.com.ged.application.service.petition.GenerateResult;
import br.com.ged.infrastructure.config.PetitionProperties;

import br.com.ged.domain.exception.BusinessException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Cliente HTTP do serviço agente (Python/FastAPI — agent/agent/server.py).
 * Envia o caso/chat e recebe o texto + docx em base64.
 */
@Component
@Slf4j
public class PetitionAgentClient implements PetitionAgentPort {

    private static final List<String> PROVEDORES_PERMITIDOS = List.of("openai", "deepseek", "gemini", "claude");

    private final RestClient restClient;
    private final PetitionProperties properties;

    public PetitionAgentClient(PetitionProperties properties) {
        this.properties = properties;
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(10));
        factory.setReadTimeout(Duration.ofSeconds(properties.timeoutSeconds()));
        this.restClient = RestClient.builder()
                .baseUrl(properties.agentUrl())
                .requestFactory(factory)
                .build();
    }

    @Override
    public GenerateResult generate(String provider, String model, Map<String, Object> caseData, Long officeId) {
        validateProvider(provider);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("case", caseData);
        body.put("provider", provider);
        body.put("model", model == null ? "" : model);
        if (officeId != null) {
            body.put("office_id", officeId);
        }
        return post("/generate", body, GenerateResult.class);
    }

    @Override
    public ChatResult chat(String provider, String model, String currentText,
                           String instruction, List<ChatMessageDto> history, Long officeId) {
        validateProvider(provider);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("current_text", currentText);
        body.put("instruction", instruction);
        body.put("history", history == null ? List.of() : history);
        body.put("provider", provider);
        body.put("model", model == null ? "" : model);
        if (officeId != null) {
            body.put("office_id", officeId);
        }
        return post("/chat", body, ChatResult.class);
    }

    @Override
    public void indexDocumentVersion(Long officeId, Long documentId, Long versionId,
                                     String documentName, String extractedText) {
        if (!properties.enabled() || officeId == null || documentId == null || versionId == null
                || extractedText == null || extractedText.isBlank()) {
            return;
        }
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("office_id", officeId);
        body.put("document_id", documentId);
        body.put("document_version_id", versionId);
        body.put("document_name", documentName == null ? "" : documentName);
        body.put("extracted_text", extractedText);
        runAfterCommit(() -> {
            try {
                RestClient.RequestBodySpec request = restClient.post()
                        .uri("/rag/index")
                        .contentType(MediaType.APPLICATION_JSON);
                if (!properties.sharedSecret().isBlank()) {
                    request.header("X-Agent-Token", properties.sharedSecret());
                }
                request.body(body).retrieve().toBodilessEntity();
            } catch (RestClientException exception) {
                log.warn("Falha ao indexar versao {} do documento {} no pgvector: {}",
                        versionId, documentId, exception.getMessage());
            }
        });
    }

    @Override
    public void deleteDocumentChunks(Long documentId) {
        if (!properties.enabled() || documentId == null) {
            return;
        }
        runAfterCommit(() -> {
            try {
                RestClient.RequestHeadersSpec<?> request = restClient.delete()
                        .uri("/rag/documents/{id}", documentId);
                if (!properties.sharedSecret().isBlank()) {
                    request.header("X-Agent-Token", properties.sharedSecret());
                }
                request.retrieve().toBodilessEntity();
            } catch (RestClientException exception) {
                log.warn("Falha ao remover chunks vetoriais do documento {}: {}",
                        documentId, exception.getMessage());
            }
        });
    }

    private void runAfterCommit(Runnable action) {
        if (org.springframework.transaction.support.TransactionSynchronizationManager.isSynchronizationActive()) {
            org.springframework.transaction.support.TransactionSynchronizationManager.registerSynchronization(
                    new org.springframework.transaction.support.TransactionSynchronization() {
                        @Override
                        public void afterCommit() {
                            action.run();
                        }
                    });
        } else {
            action.run();
        }
    }

    private void validateProvider(String provider) {
        if (provider == null || !PROVEDORES_PERMITIDOS.contains(provider.toLowerCase())) {
            throw new BusinessException("Provedor de IA invalido. Use: " + String.join(", ", PROVEDORES_PERMITIDOS) + ".");
        }
    }

    private <T> T post(String path, Object body, Class<T> responseType) {
        if (!properties.enabled()) {
            throw new BusinessException("Geracao de inicial por IA esta desativada (ged.petition.enabled=false).");
        }
        try {
            RestClient.RequestBodySpec request = restClient.post()
                    .uri(path)
                    .contentType(MediaType.APPLICATION_JSON);
            if (!properties.sharedSecret().isBlank()) {
                request.header("X-Agent-Token", properties.sharedSecret());
            }
            return request.body(body).retrieve().body(responseType);
        } catch (RestClientResponseException exception) {
            String detail = extractDetail(exception.getResponseBodyAsString());
            log.warn("Agente de peticoes respondeu {} em {}: {}",
                    exception.getStatusCode(), properties.agentUrl(), detail);
            throw new BusinessException(detail.isBlank()
                    ? "O agente de IA retornou um erro (" + exception.getStatusCode() + ")."
                    : detail);
        } catch (RestClientException exception) {
            log.warn("Falha ao chamar o agente de peticoes em {}: {}", properties.agentUrl(), exception.getMessage());
            throw new BusinessException("Falha de comunicacao com o agente de IA (" + properties.agentUrl() + "). "
                    + "Verifique se o servico esta no ar e as chaves de API configuradas.");
        }
    }

    private String extractDetail(String responseBody) {
        if (responseBody == null || responseBody.isBlank()) {
            return "";
        }
        try {
            com.fasterxml.jackson.databind.ObjectMapper mapper = new com.fasterxml.jackson.databind.ObjectMapper();
            var node = mapper.readTree(responseBody);
            if (node.has("detail") && node.get("detail").isTextual()) {
                return node.get("detail").asText();
            }
            if (node.has("message") && node.get("message").isTextual()) {
                return node.get("message").asText();
            }
        } catch (com.fasterxml.jackson.core.JsonProcessingException ignored) {
            // corpo nao-JSON: devolve bruto
        }
        return responseBody.length() > 500 ? responseBody.substring(0, 500) : responseBody;
    }
}
