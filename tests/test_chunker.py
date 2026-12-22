import pytest

from app.rag.chunker import create_chunk


def make_text(n_words):
    return " ".join(f"w{i}" for i in range(n_words))


def test_chunks_are_not_longer_than_chunk_size():
    chunks = create_chunk(make_text(300), 1, "a.pdf", chunk_size=100, overlap=20)
    for chunk in chunks:
        assert len(chunk["text"].split()) <= 100


def test_overlap_is_shared_between_neighbours():
    chunks = create_chunk(make_text(300), 1, "a.pdf", chunk_size=100, overlap=20)
    assert chunks[0]["text"].split()[-20:] == chunks[1]["text"].split()[:20]


def test_every_word_is_in_some_chunk():
    chunks = create_chunk(make_text(250), 1, "a.pdf", chunk_size=100, overlap=20)
    words_in_chunks = {w for c in chunks for w in c["text"].split()}
    assert words_in_chunks == set(make_text(250).split())


def test_chunk_id_and_metadata():
    chunks = create_chunk(make_text(300), 7, "report.pdf", chunk_size=100, overlap=20)
    assert [c["chunk_id"] for c in chunks][:2] == ["report.pdf-p7-c0", "report.pdf-p7-c1"]
    assert all(c["page"] == 7 and c["source"] == "report.pdf" for c in chunks)


def test_short_text_gives_one_chunk():
    chunks = create_chunk("just a few words", 1, "a.pdf", chunk_size=100, overlap=20)
    assert len(chunks) == 1
    assert chunks[0]["text"] == "just a few words"


def test_empty_text_gives_no_chunks():
    assert create_chunk("", 1, "a.pdf", chunk_size=100, overlap=20) == []


def test_overlap_not_smaller_than_chunk_size_raises():
    with pytest.raises(ValueError):
        create_chunk(make_text(300), 1, "a.pdf", chunk_size=100, overlap=100)
