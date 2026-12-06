package br.com.ged.application.port.out;

import br.com.ged.domain.document.StoredFile;

import java.nio.file.Path;

/** Porta de armazenamento de arquivos binarios. Implementada pelo adapter de disco local. */
public interface StoragePort {

    StoredFile store(Long documentId, int versionNumber, String documentName, byte[] content);

    Path resolveStored(String relativePath);

    /** Raiz absoluta da storage (usada pelo backup para empacotar/extrair). */
    Path storageRoot();

    void deleteStoredFile(String relativePath);

    void deleteDocumentDirectory(Long documentId);
}