def create_chunk(text, page, source, chunk_size =200, overlap =50):

    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    words = text.split()
    chunks = []
    steps= chunk_size-overlap 
    start =0 
    chunk_id =0

    while start < len(words):

        end = start+chunk_size

        chunk_str = " ". join(words[start:end])

        chunks.append({
            "text" : chunk_str,
            # to make chunk_id unique 
            # report.pdf-p1-c0
            # report.pdf-p1-c1
            # report.pdf-p2-c0
            "chunk_id": f"{source}-p{page}-c{chunk_id}",
            "source" : source,
            "page" : page
        })

        # last chunk reached the end, so stop
        if end >= len(words):      
            break
        start+=steps
        chunk_id+=1

    return chunks

    