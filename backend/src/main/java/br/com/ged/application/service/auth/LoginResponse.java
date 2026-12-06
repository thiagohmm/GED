package br.com.ged.application.service.auth;



import br.com.ged.domain.user.Role;

public record LoginResponse(String token, String username, Role role, Long userId, Long officeId) {
}
