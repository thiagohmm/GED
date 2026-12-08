package br.com.ged.application.service.petition;


import br.com.ged.application.port.out.PetitionAgentPort;
import br.com.ged.application.service.petition.ChatResult;
import br.com.ged.application.service.petition.GenerateResult;
import br.com.ged.infrastructure.config.PetitionProperties;

import br.com.ged.application.service.audit.AuditEventService;
import br.com.ged.application.service.document.DocumentResponse;
import br.com.ged.application.service.document.DocumentService;
import br.com.ged.domain.exception.BusinessException;
import br.com.ged.domain.exception.NoChangesDetectedException;
import br.com.ged.domain.exception.NotFoundException;
import br.com.ged.domain.folder.Folder;
import br.com.ged.application.port.out.FolderPort;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

import java.util.Base64;
import java.util.List;

/**
 * Orquestra geracao e chat de correcao de peticoes iniciais via o agente Python.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class PetitionService {

    private final PetitionProperties properties;
    private final PetitionAgentPort agentClient;
    private final DocumentService documentService;
    private final FolderPort folderRepository;
    private final AuditEventService auditEventService;

    public static final String INICIAIS_FOLDER_NAME = "Iniciais";

    public DocumentResponse generate(PetitionRequests.GenerateRequest request, String username) {
        ensureEnabled();
        Long officeId = resolveOfficeIdForFolder(request.folderId());
        GenerateResult result =
                agentClient.generate(request.provider(), request.model(), request.caseData(), officeId);
        byte[] docx = decodeDocx(result.docxBase64());
        String documentName = ensureDocxExtension(request.name().strip());
        Long targetFolderId = resolveIniciaisFolder(request.folderId(), username);
        DocumentResponse document = documentService.createGeneratedDocument(
                targetFolderId, documentName, docx,
                "Gerada pelo agente de IA (" + result.provider() + "/" + result.model() + ")",
                username);
        auditEventService.record("PETITION_GENERATE", "DOCUMENT", String.valueOf(document.id()),
                AuditEventService.details("name", document.name(), "folderId", request.folderId(),
                        "provider", result.provider(), "model", result.model()));
        return document;
    }

    public ChatResponse chat(Long documentId, PetitionRequests.ChatRequest request, String username) {
        ensureEnabled();
        String currentText = documentService.currentText(documentId);
        Long officeId = documentService.officeIdOf(documentId);
        ChatResult result = agentClient.chat(
                request.provider(), request.model(), currentText, request.instruction(),
                request.history() == null ? List.of() : request.history()
                        .stream().map(m -> new ChatMessageDto(m.role(), m.content())).toList(),
                officeId);
        byte[] docx = decodeDocx(result.docxBase64());

        DocumentResponse document;
        String reply = result.reply();
        try {
            document = documentService.saveEditedVersion(documentId, docx, username,
                    "Corrigido pelo assistente de IA");
        } catch (NoChangesDetectedException exception) {
            reply = "Nenhuma alteracao foi aplicada ao documento. " + reply;
            document = documentService.detail(documentId);
        }
        auditEventService.record("PETITION_CHAT", "DOCUMENT", String.valueOf(documentId),
                AuditEventService.details("version", document.currentVersion(),
                        "provider", result.provider(), "reply", reply));
        return new ChatResponse(reply, document, result.provider());
    }

    /**
     * A inicial fica separada dos demais documentos do cliente: usa a subpasta
     * "Iniciais" dentro da pasta informada, criando-a na primeira geração.
     */
    private Long resolveIniciaisFolder(Long folderId, String username) {
        Folder parent = folderRepository.findById(folderId)
                .orElseThrow(() -> new NotFoundException("Pasta de destino nao encontrada."));
        return folderRepository.findByParentAndNameIgnoreCase(parent, INICIAIS_FOLDER_NAME)
                .map(Folder::getId)
                .orElseGet(() -> {
                    Folder iniciais = new Folder(INICIAIS_FOLDER_NAME, parent, username);
                    Folder saved = folderRepository.save(iniciais);
                    auditEventService.record("FOLDER_CREATE", "FOLDER", String.valueOf(saved.getId()),
                            AuditEventService.details("name", INICIAIS_FOLDER_NAME, "parentId",
                                    parent.getId(), "auto", true));
                    return saved.getId();
                });
    }

    private Long resolveOfficeIdForFolder(Long folderId) {
        if (folderId == null) {
            return null;
        }
        return folderRepository.findById(folderId)
                .map(folder -> {
                    Folder root = folder;
                    while (root.getParent() != null) {
                        root = root.getParent();
                    }
                    return root.getProject() == null ? null : root.getProject().getOfficeId();
                })
                .orElse(null);
    }

    private void ensureEnabled() {
        if (!properties.enabled()) {
            throw new BusinessException("Geracao de inicial por IA esta desativada (ged.petition.enabled=false).");
        }
    }

    private byte[] decodeDocx(String base64) {
        try {
            return Base64.getDecoder().decode(base64);
        } catch (IllegalArgumentException exception) {
            throw new BusinessException("O agente de IA retornou um arquivo invalido.");
        }
    }

    private String ensureDocxExtension(String name) {
        return name.toLowerCase().endsWith(".docx") ? name : name + ".docx";
    }

    public record ChatResponse(String reply, DocumentResponse document, String provider) {
    }
}
