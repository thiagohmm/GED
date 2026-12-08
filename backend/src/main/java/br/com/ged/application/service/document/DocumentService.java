package br.com.ged.application.service.document;


import br.com.ged.application.port.out.DocumentPort;
import br.com.ged.application.port.out.DocumentStatusChangePort;
import br.com.ged.application.port.out.DocumentVersionPort;
import br.com.ged.application.port.out.PetitionAgentPort;
import br.com.ged.application.port.out.StoragePort;
import br.com.ged.domain.document.Document;
import br.com.ged.domain.document.DocumentKind;
import br.com.ged.domain.document.DocumentStatus;
import br.com.ged.domain.document.DocumentStatusChange;
import br.com.ged.domain.document.DocumentVersion;
import br.com.ged.domain.document.StoredFile;

import br.com.ged.application.service.audit.AuditEventService;
import br.com.ged.domain.diff.DiffCalculator;
import br.com.ged.domain.diff.DiffLine;
import br.com.ged.application.port.out.TextExtractorPort;
import br.com.ged.domain.exception.BusinessException;
import br.com.ged.domain.exception.ConflictException;
import br.com.ged.domain.exception.InvalidFileTypeException;
import br.com.ged.domain.exception.NoChangesDetectedException;
import br.com.ged.domain.exception.NotFoundException;
import br.com.ged.domain.folder.Folder;
import br.com.ged.application.service.folder.FolderService;
import br.com.ged.domain.review.Review;
import br.com.ged.application.port.out.ReviewPort;
import br.com.ged.domain.review.ReviewVerdict;
import br.com.ged.application.port.out.SearchPort;
import br.com.ged.application.service.tenant.TenantScope;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.regex.Pattern;

@Service
@Slf4j
public class DocumentService {

    private static final String LINE_SEPARATOR = "\n";
    private static final TypeReference<List<DiffLine>> DIFF_LINES_TYPE = new TypeReference<>() {};
    private static final int MAX_FILE_NAME_LENGTH = 180;
    private static final Pattern ILLEGAL_CHARACTERS = Pattern.compile("[^a-zA-Z0-9._ -]");
    private static final Pattern PATH_CLIMBING = Pattern.compile("\\.{2,}");

    private final DocumentPort documentRepository;
    private final DocumentVersionPort versionRepository;
    private final FolderService folderService;
    private final StoragePort storageService;
    private final List<TextExtractorPort> textExtractors;
    private final DiffCalculator diffCalculator;
    private final ObjectMapper objectMapper;
    private final SearchPort searchGateway;
    private final ReviewPort reviewRepository;
    private final DocumentStatusChangePort statusChangeRepository;
    private final TenantScope tenantScope;
    private final AuditEventService auditEventService;
    private final PetitionAgentPort petitionAgentPort;

    public DocumentService(DocumentPort documentRepository,
                           DocumentVersionPort versionRepository,
                           FolderService folderService,
                           StoragePort storageService,
                           List<TextExtractorPort> textExtractors,
                           DiffCalculator diffCalculator,
                           ObjectMapper objectMapper,
                           SearchPort searchGateway,
                           ReviewPort reviewRepository,
                           DocumentStatusChangePort statusChangeRepository,
                           TenantScope tenantScope,
                           AuditEventService auditEventService) {
        this(documentRepository, versionRepository, folderService, storageService, textExtractors,
                diffCalculator, objectMapper, searchGateway, reviewRepository, statusChangeRepository,
                tenantScope, auditEventService, null);
    }

    @org.springframework.beans.factory.annotation.Autowired
    public DocumentService(DocumentPort documentRepository,
                           DocumentVersionPort versionRepository,
                           FolderService folderService,
                           StoragePort storageService,
                           List<TextExtractorPort> textExtractors,
                           DiffCalculator diffCalculator,
                           ObjectMapper objectMapper,
                           SearchPort searchGateway,
                           ReviewPort reviewRepository,
                           DocumentStatusChangePort statusChangeRepository,
                           TenantScope tenantScope,
                           AuditEventService auditEventService,
                           PetitionAgentPort petitionAgentPort) {
        this.documentRepository = documentRepository;
        this.versionRepository = versionRepository;
        this.folderService = folderService;
        this.storageService = storageService;
        this.textExtractors = textExtractors;
        this.diffCalculator = diffCalculator;
        this.objectMapper = objectMapper;
        this.searchGateway = searchGateway;
        this.reviewRepository = reviewRepository;
        this.statusChangeRepository = statusChangeRepository;
        this.tenantScope = tenantScope;
        this.auditEventService = auditEventService;
        this.petitionAgentPort = petitionAgentPort;
    }

    @Transactional
    public DocumentResponse upload(Long folderId, MultipartFile file, String changeDescription, String username) {
        Folder folder = folderService.findById(folderId);
        tenantScope.requireAccessToFolder(folder);
        String documentName = sanitizeFileName(file.getOriginalFilename());
        DocumentKind kind = DocumentKind.fromFileName(documentName)
                .orElseThrow(() -> new InvalidFileTypeException(documentName));

        Optional<Document> existing = documentRepository.findByFolderIdAndNameIgnoreCaseForUpdate(folderId, documentName)
                .or(() -> documentRepository.findByFolderIdAndNameIgnoreCase(folderId, documentName));
        DocumentResponse response = existing
                .map(document -> addVersionTo(document, kind, file, changeDescription, username))
                .orElseGet(() -> createDocument(folder, documentName, kind, file, changeDescription, username));
        auditEventService.record("DOCUMENT_UPLOAD", "DOCUMENT", String.valueOf(response.id()),
                AuditEventService.details("name", response.name(), "folderId", folderId,
                        "version", response.currentVersion()));
        return response;
    }

    @Transactional(readOnly = true)
    public List<DocumentResponse> listInFolder(Long folderId) {
        Folder folder = folderService.findById(folderId);
        tenantScope.requireAccessToFolder(folder);
        return documentRepository.findByFolderIdSortedByName(folderId).stream()
                .map(DocumentResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public DocumentResponse detail(Long documentId) {
        Document document = findById(documentId);
        tenantScope.requireAccessToDocument(document);
        return DocumentResponse.from(document);
    }

    @Transactional
    public DocumentResponse updateTags(Long documentId, List<String> requestedTags) {
        Document document = findByIdForUpdate(documentId);
        tenantScope.requireAccessToDocument(document);
        List<String> tags = requestedTags == null ? List.of() : requestedTags.stream()
                .map(String::strip)
                .filter(tag -> !tag.isEmpty())
                .distinct()
                .toList();
        if (tags.size() > 20 || tags.stream().anyMatch(tag -> tag.length() > 40)) {
            throw new BusinessException("Use ate 20 tags com no maximo 40 caracteres cada.");
        }
        document.setTags(tags);
        Document saved = documentRepository.save(document);
        auditEventService.record("DOCUMENT_TAGS_UPDATE", "DOCUMENT", String.valueOf(saved.getId()),
                AuditEventService.details("tags", tags));
        return DocumentResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public List<DocumentVersionResponse> versions(Long documentId) {
        Document document = findById(documentId);
        tenantScope.requireAccessToDocument(document);
        return versionRepository.findByDocumentOrderByVersionNumberDesc(document).stream()
                .map(DocumentVersionResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public DiffResponse diff(Long documentId, Integer requestedFrom, Integer requestedTo) {
        Document document = findById(documentId);
        tenantScope.requireAccessToDocument(document);
        rejectDiffForNonVersionable(document);

        int to = requestedTo == null ? document.getCurrentVersion() : requestedTo;
        int from = requestedFrom == null ? Math.max(1, to - 1) : requestedFrom;
        if (from == to) {
            throw new BusinessException("Selecione duas versoes diferentes para comparar.");
        }
        DocumentVersion fromVersion = loadVersion(document, from);
        DocumentVersion toVersion = loadVersion(document, to);
        return new DiffResponse(from, to, diffLines(document, fromVersion, toVersion));
    }

    @Transactional(readOnly = true)
    public VersionDownload downloadVersion(Long versionId) {
        DocumentVersion version = versionRepository.findById(versionId)
                .orElseThrow(() -> new NotFoundException("Versao nao encontrada."));
        tenantScope.requireAccessToDocument(version.getDocument());
        return readStoredVersion(version);
    }

    public VersionDownload downloadVersionForEditor(DocumentVersion version) {
        return readStoredVersion(version);
    }

    private VersionDownload readStoredVersion(DocumentVersion version) {
        Path stored = storageService.resolveStored(version.getFilePath());
        try {
            return new VersionDownload(version.getDocument().getName(), Files.readAllBytes(stored));
        } catch (IOException exception) {
            throw new UncheckedIOException("Falha ao abrir o arquivo armazenado.", exception);
        }
    }

    @Transactional
    public void delete(Long documentId) {
        Document document = findByIdForUpdate(documentId);
        tenantScope.requireAccessToDocument(document);
        if (document.getStatus() == DocumentStatus.PROTOCOLADO) {
            throw new ConflictException("Documentos protocolados nao podem ser excluidos.");
        }
        String documentName = document.getName();
        List<Review> reviews = reviewRepository.findByDocumentOrderByRoundAsc(document);
        if (!reviews.isEmpty()) {
            reviewRepository.deleteAll(reviews);
        }
        documentRepository.delete(document);
        documentRepository.flush();

        searchGateway.deleteVersions(documentId);
        if (petitionAgentPort != null) {
            petitionAgentPort.deleteDocumentChunks(documentId);
        }
        runAfterCommit(() -> {
            storageService.deleteDocumentDirectory(documentId);
            auditEventService.record("DOCUMENT_DELETE", "DOCUMENT", String.valueOf(documentId),
                    AuditEventService.details("name", documentName));
        });
    }

    @Transactional
    public DocumentResponse updateStatus(Document document, DocumentStatus newStatus) {
        document.setStatus(newStatus);
        for (DocumentVersion version : document.getVersions()) {
            searchGateway.indexVersion(version, folderPathOf(document));
        }
        return DocumentResponse.from(document);
    }

    @Transactional
    public DocumentResponse move(Long documentId, Long targetFolderId) {
        Document document = findByIdForUpdate(documentId);
        tenantScope.requireAccessToDocument(document);
        Folder target = folderService.findById(targetFolderId);
        tenantScope.requireAccessToFolder(target);
        if (document.getFolder().getId().equals(target.getId())) {
            throw new BusinessException("O documento ja esta nessa pasta.");
        }
        documentRepository.findByFolderIdAndNameIgnoreCase(target.getId(), document.getName())
                .ifPresent(conflicting -> {
                    throw new ConflictException("Ja existe um documento com este nome na pasta destino.");
                });
        document.setFolder(target);
        updateStatus(document, document.getStatus());
        auditEventService.record("DOCUMENT_MOVE", "DOCUMENT", String.valueOf(document.getId()),
                AuditEventService.details("toFolderId", target.getId()));
        return DocumentResponse.from(document);
    }

    private DocumentResponse addVersionTo(Document document, DocumentKind kind, MultipartFile file,
                                          String changeDescription, String username) {
        if (document.getKind() != kind) {
            throw new ConflictException("Ja existe um documento com este nome na pasta em outro formato.");
        }
        if (!kind.isVersionable()) {
            throw new ConflictException("Imagens e PDF aceitam apenas um arquivo por nome. Renomeie o arquivo.");
        }
        Optional<DocumentVersion> previous = versionRepository.findTopByDocumentOrderByVersionNumberDesc(document);
        int versionNumber = document.getCurrentVersion() + 1;
        createVersion(document, versionNumber, file, changeDescription, username, previous);
        document.setCurrentVersion(versionNumber);
        supersedePendingReview(document, versionNumber, username);
        return DocumentResponse.from(document);
    }

    private void supersedePendingReview(Document document, int versionNumber, String username) {
        List<Review> pendings = reviewRepository.findByDocumentAndVerdict(document, ReviewVerdict.PENDENTE);
        String note = pendings.isEmpty()
                ? "Nova versao v" + versionNumber + " recebida - fluxo reaberto em edicao."
                : "Nova versao v" + versionNumber + " recebida - revisao pendente superada.";
        pendings.forEach(review -> {
            review.setVerdict(ReviewVerdict.SUPERADA);
            review.setDecidedBy(username);
            review.setDecidedAt(Instant.now());
            review.setSummary(note);
        });
        reviewRepository.saveAll(pendings);
        if (document.getStatus() != DocumentStatus.EDITANDO) {
            DocumentStatusChange change = statusChangeRepository.save(new DocumentStatusChange(
                    document, document.getStatus(), DocumentStatus.EDITANDO, note, username));
            document.getStatusChanges().add(change);
            updateStatus(document, DocumentStatus.EDITANDO);
        }
    }

    private DocumentResponse createDocument(Folder folder, String documentName, DocumentKind kind,
                                            MultipartFile file, String changeDescription, String username) {
        validateMultipartSignature(kind, documentName, file);
        Document document = documentRepository.saveAndFlush(new Document(folder, documentName, kind, username));
        createVersion(document, 1, file, changeDescription, username, Optional.empty());
        return DocumentResponse.from(document);
    }

    private void createVersion(Document document, int versionNumber, MultipartFile file,
                               String changeDescription, String username,
                               Optional<DocumentVersion> previousVersion) {
        validateMultipartSignature(document.getKind(), document.getName(), file);
        StoredFile stored = storageService.store(document.getId(), versionNumber, document.getName(), toBytes(file));
        if (previousVersion.map(version -> version.getSha256().equals(stored.sha256())).orElse(false)) {
            storageService.deleteStoredFile(stored.relativePath());
            throw new NoChangesDetectedException();
        }
        DocumentVersion version = new DocumentVersion(document, versionNumber, stored.relativePath(),
                stored.sizeBytes(), stored.sha256(), cleanChangeDescription(changeDescription), username);
        version.setStatus(document.getStatus());
        try {
            attachAnalysis(version, previousVersion);
            versionRepository.save(version);
        } catch (RuntimeException exception) {
            storageService.deleteStoredFile(stored.relativePath());
            throw exception;
        }
        document.getVersions().add(version);
        searchGateway.indexVersion(version, folderPathOf(document));
        indexForRag(document, version);
    }

    @Transactional
    public DocumentResponse saveEditedVersion(Long documentId, byte[] content, String username) {
        return saveEditedVersion(documentId, content, username, "Editado no GED");
    }

    @Transactional
    public DocumentResponse saveEditedVersion(Long documentId, byte[] content, String username, String changeDescription) {
        Document document = findByIdForUpdate(documentId);
        if (document.getKind() != DocumentKind.WORD && document.getKind() != DocumentKind.EXCEL
                && document.getKind() != DocumentKind.PDF) {
            throw new ConflictException("O editor integrado aceita Word, Excel e PDF.");
        }
        validateBytesSignature(document.getKind(), document.getName(), content);
        DocumentVersion previous = versionRepository.findTopByDocumentOrderByVersionNumberDesc(document)
                .orElseThrow(() -> new IllegalStateException("Documento sem versao registrada."));
        int versionNumber = document.getCurrentVersion() + 1;
        StoredFile stored = storageService.store(documentId, versionNumber, document.getName(), content);
        if (stored.sha256().equals(previous.getSha256())) {
            storageService.deleteStoredFile(stored.relativePath());
            return DocumentResponse.from(document);
        }
        DocumentVersion version = new DocumentVersion(document, versionNumber, stored.relativePath(),
                stored.sizeBytes(), stored.sha256(), changeDescription, username);
        version.setStatus(document.getStatus());
        try {
            attachAnalysis(version, Optional.of(previous));
            versionRepository.save(version);
        } catch (RuntimeException exception) {
            storageService.deleteStoredFile(stored.relativePath());
            throw exception;
        }
        document.getVersions().add(version);
        document.setCurrentVersion(versionNumber);
        supersedePendingReview(document, versionNumber, username);
        searchGateway.indexVersion(version, folderPathOf(document));
        indexForRag(document, version);
        return DocumentResponse.from(document);
    }

    @Transactional
    public DocumentResponse createGeneratedDocument(Long folderId, String documentName, byte[] content,
                                                    String changeDescription, String username) {
        Folder folder = folderService.findById(folderId);
        tenantScope.requireAccessToFolder(folder);
        String name = sanitizeFileName(documentName);
        DocumentKind kind = DocumentKind.fromFileName(name)
                .orElseThrow(() -> new InvalidFileTypeException(name));
        validateBytesSignature(kind, name, content);
        documentRepository.findByFolderIdAndNameIgnoreCase(folderId, name)
                .ifPresent(conflicting -> {
                    throw new ConflictException("Ja existe um documento com este nome na pasta destino.");
                });
        Document document = documentRepository.saveAndFlush(new Document(folder, name, kind, username));
        StoredFile stored = storageService.store(document.getId(), 1, name, content);
        DocumentVersion version = new DocumentVersion(document, 1, stored.relativePath(),
                stored.sizeBytes(), stored.sha256(), cleanChangeDescription(changeDescription), username);
        version.setStatus(document.getStatus());
        try {
            attachAnalysis(version, Optional.empty());
            versionRepository.save(version);
        } catch (RuntimeException exception) {
            storageService.deleteStoredFile(stored.relativePath());
            throw exception;
        }
        document.getVersions().add(version);
        document.setCurrentVersion(1);
        searchGateway.indexVersion(version, folderPathOf(document));
        indexForRag(document, version);
        return DocumentResponse.from(document);
    }

    @Transactional(readOnly = true)
    public Long officeIdOf(Long documentId) {
        Document document = findById(documentId);
        tenantScope.requireAccessToDocument(document);
        return officeIdOf(document);
    }

    private void indexForRag(Document document, DocumentVersion version) {
        if (petitionAgentPort == null || version.getExtractedText() == null || version.getExtractedText().isBlank()) {
            return;
        }
        petitionAgentPort.indexDocumentVersion(
                officeIdOf(document), document.getId(), version.getId(),
                document.getName(), version.getExtractedText());
    }

    private Long officeIdOf(Document document) {
        Folder folder = document.getFolder();
        if (folder == null) {
            return null;
        }
        Folder root = folder;
        while (root.getParent() != null) {
            root = root.getParent();
        }
        return root.getProject() == null ? null : root.getProject().getOfficeId();
    }

    @Transactional(readOnly = true)
    public String currentText(Long documentId) {
        Document document = findById(documentId);
        tenantScope.requireAccessToDocument(document);
        return versionRepository.findTopByDocumentOrderByVersionNumberDesc(document)
                .map(DocumentVersion::getExtractedText)
                .filter(text -> text != null && !text.isBlank())
                .orElseThrow(() -> new BusinessException(
                        "O documento nao possui texto extraido para edicao por IA."));
    }

    private static byte[] toBytes(MultipartFile file) {
        try {
            return file.getBytes();
        } catch (IOException exception) {
            throw new UncheckedIOException("Falha ao ler o arquivo enviado.", exception);
        }
    }

    private void validateMultipartSignature(DocumentKind kind, String documentName, MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new BusinessException("O arquivo enviado esta vazio.");
        }
        try (InputStream in = file.getInputStream()) {
            byte[] header = in.readNBytes(8);
            validateHeaderMagicBytes(kind, documentName, header);
        } catch (IOException exception) {
            throw new UncheckedIOException("Falha ao inspecionar o arquivo enviado.", exception);
        }
    }

    private void validateBytesSignature(DocumentKind kind, String documentName, byte[] content) {
        if (content == null || content.length == 0) {
            throw new BusinessException("O arquivo enviado esta vazio.");
        }
        int len = Math.min(content.length, 8);
        byte[] header = new byte[len];
        System.arraycopy(content, 0, header, 0, len);
        validateHeaderMagicBytes(kind, documentName, header);
    }

    static void validateHeaderMagicBytes(DocumentKind kind, String documentName, byte[] header) {
        boolean matches = switch (kind) {
            case WORD, EXCEL -> header.length >= 4
                    && header[0] == 0x50 && header[1] == 0x4B && header[2] == 0x03 && header[3] == 0x04;
            case PDF -> header.length >= 5
                    && header[0] == '%' && header[1] == 'P' && header[2] == 'D' && header[3] == 'F' && header[4] == '-';
            case IMAGE -> isPng(header) || isJpeg(header);
        };
        if (!matches) {
            throw new InvalidFileTypeException(documentName);
        }
    }

    private static boolean isPng(byte[] header) {
        return header.length >= 4
                && header[0] == (byte) 0x89 && header[1] == 0x50 && header[2] == 0x4E && header[3] == 0x47;
    }

    private static boolean isJpeg(byte[] header) {
        return header.length >= 3
                && header[0] == (byte) 0xFF && header[1] == (byte) 0xD8 && header[2] == (byte) 0xFF;
    }

    private void runAfterCommit(Runnable action) {
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    action.run();
                }
            });
        } else {
            action.run();
        }
    }

    private void attachAnalysis(DocumentVersion version, Optional<DocumentVersion> previousVersion) {
        List<String> newLines = extractLines(version);
        version.setExtractedText(String.join(LINE_SEPARATOR, newLines));
        if (!version.getDocument().getKind().isVersionable()) {
            return;
        }
        previousVersion
                .filter(hasExtractedText())
                .ifPresent(previous -> {
                    List<String> oldLines = normalizeLines(previous.getExtractedText());
                    if (oldLines.equals(normalizeLines(version.getExtractedText()))) {
                        throw new NoChangesDetectedException();
                    }
                    version.setDiffJson(toJson(diffCalculator.calculate(oldLines, newLines)));
                });
    }

    private Predicate<DocumentVersion> hasExtractedText() {
        return version -> version.getExtractedText() != null;
    }

    private String folderPathOf(Document document) {
        return folderService.pathOf(document.getFolder().getId());
    }

    private List<String> normalizeLines(String extractedText) {
        return extractedText.isEmpty() ? List.of() : List.of(extractedText.split(LINE_SEPARATOR, -1));
    }

    private List<String> extractLines(DocumentVersion version) {
        String extension = extensionOf(version.getDocument().getName());
        Optional<TextExtractorPort> extractor = textExtractors.stream()
                .filter(candidate -> candidate.extensions().contains(extension))
                .findFirst();
        if (extractor.isEmpty()) {
            if (!version.getDocument().getKind().isVersionable()) {
                return List.of();
            }
            throw new BusinessException("Nao ha extrator de texto para o formato do documento.");
        }
        boolean tolerateFailure = !version.getDocument().getKind().isVersionable();
        try {
            return extractor.get().extract(storageService.resolveStored(version.getFilePath()));
        } catch (BusinessException exception) {
            if (tolerateFailure) {
                log.warn("Texto do arquivo {} nao pode ser extraido para a busca: {}",
                        version.getDocument().getName(), exception.getMessage());
                return List.of();
            }
            throw exception;
        }
    }

    private List<DiffLine> diffLines(Document document, DocumentVersion from, DocumentVersion to) {
        boolean hasStoredDiff = to.getDiffJson() != null
                && to.getVersionNumber() == document.getCurrentVersion()
                && to.getVersionNumber() == from.getVersionNumber() + 1;
        if (hasStoredDiff) {
            return readJson(to.getDiffJson());
        }
        return diffCalculator.calculate(requireLines(from), requireLines(to));
    }

    private List<String> requireLines(DocumentVersion version) {
        String text = version.getExtractedText();
        if (text == null) {
            throw new BusinessException("O texto desta versao nao pode ser recuperado para comparacao.");
        }
        return normalizeLines(text);
    }

    private void rejectDiffForNonVersionable(Document document) {
        if (!document.getKind().isVersionable()) {
            throw new BusinessException(
                    "Comparacao de alteracoes disponivel apenas para documentos Word e Excel.");
        }
    }

    private DocumentVersion loadVersion(Document document, int versionNumber) {
        return versionRepository.findByDocumentAndVersionNumber(document, versionNumber)
                .orElseThrow(() -> new NotFoundException("Versao " + versionNumber + " nao encontrada."));
    }

    private Document findById(Long documentId) {
        return documentRepository.findById(documentId)
                .orElseThrow(() -> new NotFoundException("Documento nao encontrado."));
    }

    private Document findByIdForUpdate(Long documentId) {
        return documentRepository.findByIdForUpdate(documentId)
                .or(() -> documentRepository.findById(documentId))
                .orElseThrow(() -> new NotFoundException("Documento nao encontrado."));
    }

    private String cleanChangeDescription(String changeDescription) {
        if (changeDescription == null || changeDescription.isBlank()) {
            return null;
        }
        return changeDescription.strip();
    }

    private String extensionOf(String documentName) {
        int dotIndex = documentName.lastIndexOf('.');
        if (dotIndex == -1 || dotIndex == documentName.length() - 1) {
            return null;
        }
        return documentName.substring(dotIndex + 1).toLowerCase();
    }

    private String toJson(List<DiffLine> diffLines) {
        try {
            return objectMapper.writeValueAsString(diffLines);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Falha ao registrar as alteracoes.");
        }
    }

    private List<DiffLine> readJson(String diffJson) {
        try {
            return objectMapper.readValue(diffJson, DIFF_LINES_TYPE);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Falha ao ler as alteracoes registradas.");
        }
    }

    String sanitizeFileName(String rawFileName) {
        if (rawFileName == null || rawFileName.isBlank()) {
            throw new InvalidFileTypeException(null);
        }
        String name = rawFileName.replace('\\', '/');
        name = name.substring(name.lastIndexOf('/') + 1).strip();
        name = ILLEGAL_CHARACTERS.matcher(name).replaceAll("_");
        name = PATH_CLIMBING.matcher(name).replaceAll("_");
        name = name.replaceAll("^\\.+", "").strip();
        if (name.isBlank() || !name.contains(".")) {
            throw new InvalidFileTypeException(name.isBlank() ? null : name);
        }
        if (name.length() > MAX_FILE_NAME_LENGTH) {
            int dotIndex = name.lastIndexOf('.');
            String extension = name.substring(dotIndex);
            if (extension.length() >= MAX_FILE_NAME_LENGTH) {
                throw new InvalidFileTypeException(extension);
            }
            name = name.substring(0, MAX_FILE_NAME_LENGTH - extension.length()) + extension;
        }
        return name;
    }
}
