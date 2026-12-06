package br.com.ged.application.port.out;

import br.com.ged.domain.document.Document;
import br.com.ged.domain.review.Review;
import br.com.ged.domain.review.ReviewVerdict;

import java.util.List;
import java.util.Optional;

/** Porta de persistencia de revisoes. Implementada pelo adapter JPA. */
public interface ReviewPort {

    Review save(Review review);

    <S extends Review> List<S> saveAll(Iterable<S> reviews);

    void delete(Review review);

    void deleteAll();

    void deleteAll(Iterable<? extends Review> reviews);

    Optional<Review> findById(Long id);

    Optional<Review> findTopByDocumentOrderByRoundDesc(Document document);

    List<Review> findByVerdictOrderByCreatedAtDesc(ReviewVerdict verdict);

    List<Review> findTop10ByVerdictInAndDecidedAtIsNotNullOrderByDecidedAtDesc(List<ReviewVerdict> verdicts);

    List<Review> findByDocumentAndVerdict(Document document, ReviewVerdict verdict);

    List<Review> findByDocumentOrderByRoundAsc(Document document);

    List<Long> findDistinctDocumentIdsForParticipant(String username);
}