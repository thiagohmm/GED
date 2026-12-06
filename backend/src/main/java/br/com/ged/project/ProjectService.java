package br.com.ged.project;

import br.com.ged.audit.AuditEventService;
import br.com.ged.exception.BusinessException;
import br.com.ged.exception.ConflictException;
import br.com.ged.exception.NotFoundException;
import br.com.ged.folder.Folder;
import br.com.ged.folder.FolderRepository;
import br.com.ged.office.Office;
import br.com.ged.office.OfficeRepository;
import br.com.ged.tenant.TenantScope;
import br.com.ged.user.Role;
import br.com.ged.user.User;
import br.com.ged.user.UserRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;

@Service
@RequiredArgsConstructor
public class ProjectService {

    public static final String CLIENT_ROOT_FOLDER_NAME = "Documentos";

    private final ProjectRepository projectRepository;
    private final OfficeRepository officeRepository;
    private final FolderRepository folderRepository;
    private final UserRepository userRepository;
    private final TenantScope tenantScope;
    private final AuditEventService auditEventService;

    @Transactional(readOnly = true)
    public List<ProjectResponse> list() {
        Optional<Long> office = tenantScope.currentOffice();
        List<Project> projects = office
                .<List<Project>>map(projectRepository::findByOfficeIdOrderByNameAsc)
                .orElseGet(projectRepository::findAllByOrderByNameAsc);
        return projects.stream().map(ProjectResponse::from).toList();
    }

    /**
     * Cadastra o cliente (projeto) e ja cria a pasta raiz "Documentos" atrelada
     * a ele, opcionalmente distribuida a um advogado responsavel.
     */
    @Transactional
    public ProjectResponse create(ProjectRequest request) {
        String name = request.name().strip();
        Long officeId = resolveOffice(request.officeId());
        if (projectRepository.findByOfficeIdAndNameIgnoreCase(officeId, name).isPresent()) {
            throw new ConflictException("Ja existe um projeto com este nome neste escritorio.");
        }
        Project project = projectRepository.save(new Project(name, officeId));
        User attorney = resolveAttorney(request.assignedAttorneyId(), officeId);
        Folder root = new Folder(CLIENT_ROOT_FOLDER_NAME, null, null);
        root.setProject(project);
        root.setAssignedAttorney(attorney);
        Folder savedRoot = folderRepository.save(root);
        auditEventService.record("CLIENT_CREATE", "PROJECT", String.valueOf(project.getId()),
                AuditEventService.details("name", name, "rootFolderId", savedRoot.getId(),
                        "attorneyId", attorney == null ? null : attorney.getId()));
        return ProjectResponse.from(project);
    }

    private User resolveAttorney(Long attorneyId, Long officeId) {
        if (attorneyId == null) {
            return null;
        }
        User attorney = userRepository.findById(attorneyId)
                .orElseThrow(() -> new NotFoundException("Advogado nao encontrado."));
        if (attorney.getRole() != Role.ADVOGADO || !attorney.isEnabled()) {
            throw new BusinessException("Selecione um advogado ativo.");
        }
        if (!officeId.equals(attorney.getOfficeId())) {
            throw new BusinessException("O advogado precisa pertencer ao mesmo escritorio do cliente.");
        }
        return attorney;
    }

    private Long resolveOffice(Long requestedOfficeId) {
        Optional<Long> current = tenantScope.currentOffice();
        if (current.isPresent()) {
            if (requestedOfficeId != null && !requestedOfficeId.equals(current.get())) {
                throw new ConflictException("Projetos so podem ser criados no proprio escritorio.");
            }
            requireActiveOffice(current.get());
            return current.get();
        }
        if (requestedOfficeId == null) {
            throw new BusinessException("Informe o escritorio do projeto.");
        }
        requireActiveOffice(requestedOfficeId);
        return requestedOfficeId;
    }

    private void requireActiveOffice(Long officeId) {
        Office office = officeRepository.findById(officeId)
                .orElseThrow(() -> new NotFoundException("Escritorio nao encontrado."));
        if (!office.isEnabled()) {
            throw new BusinessException("Escritorio desativado nao permite novas operacoes.");
        }
    }
}
