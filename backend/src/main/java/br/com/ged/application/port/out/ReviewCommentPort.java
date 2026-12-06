package br.com.ged.application.port.out;

import br.com.ged.domain.review.Review;
import br.com.ged.domain.review.ReviewComment;

import java.util.Collection;
import java.util.List;

/** Porta de persistencia de comentarios de revisao. Implementada pelo adapter JPA. */
public interface ReviewCommentPort {

    ReviewComment save(ReviewComment comment);

    List<ReviewComment> findByReviewOrderByCreatedAtAsc(Review review);

    long countByReview(Review review);

    void deleteByReviewIn(Collection<Review> reviews);
}