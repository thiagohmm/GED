package br.com.ged.application.port.out;

import br.com.ged.application.service.petition.ChatMessageDto;
import br.com.ged.application.service.petition.ChatResult;
import br.com.ged.application.service.petition.GenerateResult;

import java.util.List;
import java.util.Map;

/** Porta do agente de peticoes (servico Python/FastAPI). Implementada pelo adapter HTTP. */
public interface PetitionAgentPort {

    GenerateResult generate(String provider, String model, Map<String, Object> caseData, Long officeId);

    ChatResult chat(String provider, String model, String currentText,
                    String instruction, List<ChatMessageDto> history, Long officeId);

    /**
     * Indexa o texto extraido de uma versao no pgvector (best-effort, nao falha o upload).
     */
    default void indexDocumentVersion(Long officeId, Long documentId, Long versionId,
                                      String documentName, String extractedText) {
    }

    /**
     * Remove os chunks vetoriais de um documento no pgvector (best-effort).
     */
    default void deleteDocumentChunks(Long documentId) {
    }
}
