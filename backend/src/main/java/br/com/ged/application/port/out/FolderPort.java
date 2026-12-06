package br.com.ged.application.port.out;

import br.com.ged.domain.folder.Folder;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de pastas. Implementada pelo adapter JPA. */
public interface FolderPort {

    Folder save(Folder folder);

    void delete(Folder folder);

    List<Folder> findAll();

    Optional<Folder> findById(Long id);

    Optional<Folder> findByParentAndNameIgnoreCase(Folder parent, String name);

    Optional<Folder> findByParentIsNullAndNameIgnoreCase(String name);

    Optional<Folder> findRootByOfficeIdAndNameIgnoreCase(Long officeId, String name);

    boolean existsByParentId(Long parentId);

    List<Folder> findByParentId(Long parentId);
}