from pytest import approx

from app.rag.similarity import cosine_similarity


def test_same_direction_scores_one():
    assert cosine_similarity([1, 2, 3], [2, 4, 6]) == approx(1.0)


def test_opposite_direction_scores_minus_one():
    assert cosine_similarity([1, 0], [-1, 0]) == approx(-1.0)


def test_unrelated_vectors_score_zero():
    assert cosine_similarity([1, 0], [0, 1]) == approx(0.0)


def test_zero_vector_scores_zero_instead_of_crashing():
    assert cosine_similarity([0, 0], [1, 2]) == 0.0
