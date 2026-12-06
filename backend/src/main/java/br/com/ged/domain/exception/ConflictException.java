package br.com.ged.domain.exception;



public class ConflictException extends RuntimeException {

    public ConflictException(String message) {
        super(message);
    }
}
