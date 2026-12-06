package br.com.ged.domain.document;



public record StoredFile(String relativePath, long sizeBytes, String sha256) {
}
