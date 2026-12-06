package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.UserPort;


import br.com.ged.domain.user.Role;
import br.com.ged.domain.user.User;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Optional;
import java.util.List;

public interface UserRepository extends UserPort, JpaRepository<User, Long> {

    Optional<User> findByUsernameIgnoreCase(String username);

    boolean existsByUsernameIgnoreCase(String username);

    List<User> findByRoleAndEnabledTrueOrderByUsernameAsc(Role role);

    List<User> findByOfficeIdOrderByUsernameAsc(Long officeId);

    List<User> findByOfficeIdAndRoleAndEnabledTrueOrderByUsernameAsc(Long officeId, Role role);

    boolean existsByRole(Role role);

    long countByOfficeId(Long officeId);
}
