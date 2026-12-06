package br.com.ged.application.port.out;

import br.com.ged.domain.office.Office;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de escritorios. Implementada pelo adapter JPA. */
public interface OfficePort {

    Office save(Office office);

    void delete(Office office);

    List<Office> findAll();

    Optional<Office> findById(Long id);

    long count();

    Optional<Office> findByNameIgnoreCase(String name);

    List<Office> findAllByOrderByNameAsc();
}