package br.com.ged.infrastructure.config;



import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "ged.petition")
public record PetitionProperties(
        boolean enabled,
        String agentUrl,
        int timeoutSeconds,
        String sharedSecret) {

    public PetitionProperties {
        if (agentUrl == null || agentUrl.isBlank()) {
            agentUrl = "http://localhost:8000";
        }
        if (timeoutSeconds <= 0) {
            timeoutSeconds = 300;
        }
        if (sharedSecret == null) {
            sharedSecret = "";
        }
    }
}
