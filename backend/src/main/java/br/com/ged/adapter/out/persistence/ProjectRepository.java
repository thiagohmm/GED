package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.ProjectPort;


import br.com.ged.domain.project.Project;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface ProjectRepository extends ProjectPort, JpaRepository<Project, Long> {

    Optional<Project> findByNameIgnoreCase(String name);

    Optional<Project> findByOfficeIdAndNameIgnoreCase(Long officeId, String name);

    List<Project> findAllByOrderByNameAsc();

    List<Project> findByOfficeIdOrderByNameAsc(Long officeId);

    long countByOfficeId(Long officeId);
}
