package br.com.ged.application.port.out;

import br.com.ged.application.service.petition.ChatMessageDto;
import br.com.ged.application.service.petition.ChatResult;
import br.com.ged.application.service.petition.GenerateResult;

import java.util.List;
import java.util.Map;

/** Porta do agente de peticoes (servico Python/FastAPI). Implementada pelo adapter HTTP. */
public interface PetitionAgentPort {

    GenerateResult generate(String provider, String model, Map<String, Object> caseData);

    ChatResult chat(String provider, String model, String currentText,
                    String instruction, List<ChatMessageDto> history);
}