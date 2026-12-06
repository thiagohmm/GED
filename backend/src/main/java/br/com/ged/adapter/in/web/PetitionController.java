package br.com.ged.adapter.in.web;


import br.com.ged.application.service.petition.PetitionRequests;
import br.com.ged.application.service.petition.PetitionService;

import br.com.ged.infrastructure.security.AuthenticatedUser;
import jakarta.validation.Valid;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import br.com.ged.application.service.document.DocumentResponse;

@RestController
@RequestMapping("/api/petitions")
public class PetitionController {

    private final PetitionService petitionService;

    public PetitionController(PetitionService petitionService) {
        this.petitionService = petitionService;
    }

    @PostMapping("/generate")
    @PreAuthorize("hasAnyRole('ADMIN','PROTOCOLADOR','ADVOGADO','SUPER_ADMIN')")
    public DocumentResponse generate(@Valid @RequestBody PetitionRequests.GenerateRequest request,
                                     @AuthenticationPrincipal AuthenticatedUser actor) {
        return petitionService.generate(request, actor.username());
    }

    @PostMapping("/documents/{id}/chat")
    @PreAuthorize("hasAnyRole('ADMIN','PROTOCOLADOR','ADVOGADO','SUPER_ADMIN')")
    public PetitionService.ChatResponse chat(@PathVariable Long id,
                                             @Valid @RequestBody PetitionRequests.ChatRequest request,
                                             @AuthenticationPrincipal AuthenticatedUser actor) {
        return petitionService.chat(id, request, actor.username());
    }
}
