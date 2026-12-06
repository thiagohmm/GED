package br.com.ged.domain.backup;



public record BackupInfo(String name, String createdAt, long databaseBytes, long versions, long documents) {
}
