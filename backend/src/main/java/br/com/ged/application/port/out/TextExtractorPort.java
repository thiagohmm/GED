package br.com.ged.application.port.out;



import java.nio.file.Path;
import java.util.List;
import java.util.Set;

public interface TextExtractorPort {

    Set<String> extensions();

    List<String> extract(Path file);
}
