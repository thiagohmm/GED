package br.com.ged.application.port.out;

import br.com.ged.domain.user.Role;
import br.com.ged.domain.user.User;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de usuarios. Implementada pelo adapter JPA. */
public interface UserPort {

    User save(User user);

    Optional<User> findById(Long id);

    List<User> findAll();

    long count();

    Optional<User> findByUsernameIgnoreCase(String username);

    boolean existsByUsernameIgnoreCase(String username);

    List<User> findByRoleAndEnabledTrueOrderByUsernameAsc(Role role);

    List<User> findByOfficeIdOrderByUsernameAsc(Long officeId);

    List<User> findByOfficeIdAndRoleAndEnabledTrueOrderByUsernameAsc(Long officeId, Role role);

    boolean existsByRole(Role role);

    long countByOfficeId(Long officeId);
}