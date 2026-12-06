package br.com.ged.application.port.out;

import br.com.ged.domain.audit.AuditEvent;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

import java.time.Instant;

/**
 * Porta de persistencia da trilha de auditoria. Implementada pelo adapter JPA.
 * (Page/Pageable sao aceitos como tipo de paginacao pragmatico da camada de aplicacao.)
 */
public interface AuditEventPort {

    AuditEvent save(AuditEvent event);

    Page<AuditEvent> findByFilters(Instant from, Instant to, String action, String actor,
                                   String resourceType, Pageable pageable);
}