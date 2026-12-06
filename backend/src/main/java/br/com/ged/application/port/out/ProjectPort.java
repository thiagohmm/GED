package br.com.ged.application.port.out;

import br.com.ged.domain.project.Project;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de projetos. Implementada pelo adapter JPA. */
public interface ProjectPort {

    Project save(Project project);

    Optional<Project> findById(Long id);

    Optional<Project> findByOfficeIdAndNameIgnoreCase(Long officeId, String name);

    List<Project> findAllByOrderByNameAsc();

    List<Project> findByOfficeIdOrderByNameAsc(Long officeId);

    long countByOfficeId(Long officeId);
}