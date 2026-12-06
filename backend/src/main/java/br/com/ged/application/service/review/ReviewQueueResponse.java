package br.com.ged.application.service.review;



import java.util.List;

public record ReviewQueueResponse(List<ReviewQueueItem> pending, List<ReviewQueueItem> recentlyDecided) {
}
