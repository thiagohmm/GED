package br.com.ged.adapter.out.persistence;

import br.com.ged.application.port.out.ReviewCommentPort;


import br.com.ged.domain.review.Review;
import br.com.ged.domain.review.ReviewComment;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.Collection;
import java.util.List;

public interface ReviewCommentRepository extends ReviewCommentPort, JpaRepository<ReviewComment, Long> {

    List<ReviewComment> findByReviewOrderByCreatedAtAsc(Review review);

    long countByReview(Review review);

    void deleteByReviewIn(Collection<Review> reviews);
}
