package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.OfficePort;


import br.com.ged.domain.office.Office;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface OfficeRepository extends OfficePort, JpaRepository<Office, Long> {

    Optional<Office> findByNameIgnoreCase(String name);

    List<Office> findAllByOrderByNameAsc();
}
