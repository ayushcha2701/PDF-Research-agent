"""Check that every citation in an answer points to a passage the search tool really returned.

The prompt asks the model to cite as [file.pdf, p. 7] or [file.pdf, pp. 7-9].
The search tool labels each passage it returns with a line [file.pdf, p. 7].
A citation whose (file, page) never appeared in a search result is not supported.
"""

import re

# [file.pdf, p. 7]   or   [file.pdf, pp. 7-9]
CITATION = re.compile(r"\[([^\[\]]+?),\s*pp?\.\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*\]")

# a passage label on its own line, as written by the search tool: [file.pdf, p. 7]
PASSAGE_LABEL = re.compile(r"^\[(.+?),\s*p\.\s*(\d+)\]\s*$", re.MULTILINE)


def retrieved_sources(tool_results: list[str]) -> set[tuple[str, int]]:
    """(file, page) pairs that appear as passage labels in the search tool's output."""
    found = set()
    for text in tool_results:
        for source, page in PASSAGE_LABEL.findall(text):
            found.add((source.strip(), int(page)))
    return found


def extract_citations(answer: str) -> list[tuple[str, int]]:
    """(file, page) pairs cited in the answer. A range like pp. 7-9 gives its two ends."""
    cited = []
    for source, start, end in CITATION.findall(answer):
        cited.append((source.strip(), int(start)))
        if end:
            cited.append((source.strip(), int(end)))
    return cited


def find_unsupported_citations(answer: str, retrieved: set[tuple[str, int]]) -> list[str]:
    """Citations in the answer that were never returned by the search tool."""
    unsupported = []
    for source, page in extract_citations(answer):
        if (source, page) not in retrieved:
            label = f"[{source}, p. {page}]"
            if label not in unsupported:
                unsupported.append(label)
    return unsupported
