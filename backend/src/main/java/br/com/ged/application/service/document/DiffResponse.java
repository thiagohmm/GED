package br.com.ged.application.service.document;



import br.com.ged.domain.diff.DiffLine;

import java.util.List;

public record DiffResponse(int fromVersion, int toVersion, List<DiffLine> lines) {
}
