package br.com.ged.adapter.in.web;


import br.com.ged.application.service.folder.AssignRootFolderRequest;
import br.com.ged.application.service.folder.CreateFolderRequest;
import br.com.ged.application.service.folder.FolderNode;
import br.com.ged.application.service.folder.FolderService;
import br.com.ged.application.service.folder.MoveFolderRequest;
import br.com.ged.application.service.folder.RenameFolderRequest;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import br.com.ged.infrastructure.security.AuthenticatedUser;

import java.util.List;

@RestController
@RequestMapping("/api/folders")
public class FolderController {

    private final FolderService folderService;

    public FolderController(FolderService folderService) {
        this.folderService = folderService;
    }

    @GetMapping("/tree")
    public List<FolderNode> tree() {
        return folderService.tree();
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public FolderNode create(@Valid @RequestBody CreateFolderRequest request,
                             @AuthenticationPrincipal AuthenticatedUser actor) {
        return folderService.create(request, actor.username());
    }

    @PatchMapping("/{id}/move")
    @PreAuthorize("hasAnyRole('ADMIN','PROTOCOLADOR','SUPER_ADMIN')")
    public FolderNode move(@PathVariable Long id, @Valid @RequestBody MoveFolderRequest request) {
        return folderService.moveFolder(id, request.targetFolderId());
    }

    @PatchMapping("/{id}")
    public FolderNode rename(@PathVariable Long id, @Valid @RequestBody RenameFolderRequest request) {
        return folderService.rename(id, request);
    }

    @PatchMapping("/{id}/assignment")
    @PreAuthorize("hasAnyRole('ADMIN','PROTOCOLADOR','SUPER_ADMIN')")
    public FolderNode assignRoot(@PathVariable Long id, @Valid @RequestBody AssignRootFolderRequest request) {
        return folderService.assignRoot(id, request);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    @PreAuthorize("hasAnyRole('ADMIN','PROTOCOLADOR','ADVOGADO','SUPER_ADMIN')")
    public void delete(@PathVariable Long id) {
        folderService.delete(id);
    }
}
