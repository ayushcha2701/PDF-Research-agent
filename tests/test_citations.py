from app.core.citations import (
    extract_citations,
    find_unsupported_citations,
    retrieved_sources,
)

TOOL_OUTPUT = (
    "[a.pdf, p. 3]\nsome text about tracing\n\n"
    "[a.pdf, p. 21]\nmore text\n\n"
    "[b.pdf, p. 7]\nother file\n\n"
)


def test_retrieved_sources_reads_the_passage_labels():
    assert retrieved_sources([TOOL_OUTPUT]) == {("a.pdf", 3), ("a.pdf", 21), ("b.pdf", 7)}


def test_retrieved_sources_ignores_labels_that_are_not_on_their_own_line():
    text = "[a.pdf, p. 3]\nthe model once wrote [zzz.pdf, p. 99] inside a sentence\n"
    assert retrieved_sources([text]) == {("a.pdf", 3)}


def test_retrieved_sources_works_across_several_tool_results():
    assert retrieved_sources(["[a.pdf, p. 1]\nx\n", "[a.pdf, p. 2]\ny\n"]) == {("a.pdf", 1), ("a.pdf", 2)}


def test_extract_single_and_range_citations():
    answer = "Yes [a.pdf, p. 3]. Also [b.pdf, pp. 7-9] and [a.pdf, p. 3]."
    assert extract_citations(answer) == [("a.pdf", 3), ("b.pdf", 7), ("b.pdf", 9), ("a.pdf", 3)]


def test_extract_handles_en_dash_ranges_and_no_citations():
    assert extract_citations("[a.pdf, pp. 7–9]") == [("a.pdf", 7), ("a.pdf", 9)]
    assert extract_citations("No citations here.") == []


def test_supported_citations_give_no_warning():
    retrieved = retrieved_sources([TOOL_OUTPUT])
    assert find_unsupported_citations("See [a.pdf, p. 3] and [b.pdf, p. 7].", retrieved) == []


def test_page_that_was_never_retrieved_is_flagged():
    retrieved = retrieved_sources([TOOL_OUTPUT])
    assert find_unsupported_citations("See [a.pdf, p. 4].", retrieved) == ["[a.pdf, p. 4]"]


def test_file_that_was_never_retrieved_is_flagged_even_if_the_page_matches():
    retrieved = retrieved_sources([TOOL_OUTPUT])
    assert find_unsupported_citations("See [c.pdf, p. 3].", retrieved) == ["[c.pdf, p. 3]"]


def test_the_same_bad_citation_is_reported_once():
    answer = "[a.pdf, p. 4] and again [a.pdf, p. 4]"
    assert find_unsupported_citations(answer, set()) == ["[a.pdf, p. 4]"]


def test_answer_without_citations_has_nothing_to_flag():
    assert find_unsupported_citations("I couldn't find enough evidence.", set()) == []
