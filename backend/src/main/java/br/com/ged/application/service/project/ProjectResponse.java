package br.com.ged.application.service.project;


import br.com.ged.domain.project.Project;

public record ProjectResponse(Long id, String name, Long officeId) {

    public static ProjectResponse from(Project project) {
        return new ProjectResponse(project.getId(), project.getName(), project.getOfficeId());
    }
}
