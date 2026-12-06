package br.com.ged.application.service.search;



import br.com.ged.application.service.user.UserResponse;

import java.util.List;

public record SearchFilterOptions(List<UserResponse> attorneys, List<UserResponse> reviewers) {
}
