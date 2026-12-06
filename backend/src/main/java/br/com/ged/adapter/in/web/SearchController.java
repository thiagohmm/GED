package br.com.ged.adapter.in.web;


import br.com.ged.application.port.out.SearchPort;
import br.com.ged.application.service.search.SearchFilterOptions;
import br.com.ged.application.service.search.SearchFilterService;
import br.com.ged.application.service.search.SearchResultItem;

import br.com.ged.domain.document.DocumentStatus;
import br.com.ged.application.service.tenant.TenantScope;
import br.com.ged.domain.user.Role;
import br.com.ged.application.port.out.UserPort;
import br.com.ged.application.service.user.UserResponse;
import jakarta.validation.constraints.NotBlank;
import lombok.RequiredArgsConstructor;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.time.LocalDate;

@RestController
@RequiredArgsConstructor
@Validated
public class SearchController {

    private final SearchPort searchGateway;
    private final SearchFilterService searchFilterService;
    private final UserPort userRepository;
    private final TenantScope tenantScope;

    @GetMapping("/api/search")
    public List<SearchResultItem> search(@RequestParam @NotBlank String q,
                                         @RequestParam(required = false) DocumentStatus status,
                                         @RequestParam(required = false) LocalDate createdFrom,
                                         @RequestParam(required = false) LocalDate createdTo,
                                         @RequestParam(required = false) Long attorneyId,
                                         @RequestParam(required = false) Long reviewerId,
                                         @RequestParam(required = false) String tag) {
        List<SearchResultItem> results = searchGateway.search(q.strip(), status);
        return searchFilterService.filter(results, createdFrom, createdTo, attorneyId, reviewerId, tag);
    }

    @GetMapping("/api/search/filters")
    public SearchFilterOptions filterOptions() {
        List<UserResponse> attorneys = attorneys();
        List<UserResponse> reviewers = reviewers();
        return new SearchFilterOptions(attorneys, reviewers);
    }

    private List<UserResponse> attorneys() {
        return tenantScope.currentOffice()
                .map(officeId -> userRepository.findByOfficeIdAndRoleAndEnabledTrueOrderByUsernameAsc(officeId, Role.ADVOGADO))
                .orElseGet(() -> userRepository.findByRoleAndEnabledTrueOrderByUsernameAsc(Role.ADVOGADO))
                .stream().map(UserResponse::from).toList();
    }

    private List<UserResponse> reviewers() {
        return tenantScope.currentOffice()
                .map(officeId -> userRepository.findByOfficeIdAndRoleAndEnabledTrueOrderByUsernameAsc(officeId, Role.REVISOR))
                .orElseGet(() -> userRepository.findByRoleAndEnabledTrueOrderByUsernameAsc(Role.REVISOR))
                .stream().map(UserResponse::from).toList();
    }
}
