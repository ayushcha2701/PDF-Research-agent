def keyword_search(query, text):

    query_word= set(query.lower().split())
    text_words = set(text.lower().split())

    if not query_word:
        return 0.0

    ##it will have the common words
    matches = (query_word & text_words)

    return len(matches)/len(query_word)