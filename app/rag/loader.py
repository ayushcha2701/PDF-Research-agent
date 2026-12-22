from pathlib import Path
from pypdf import PdfReader
from app.core.config import settings


def load_documents(folder_path = None):

    documents = {}
    folder = Path(folder_path or settings.documents_dir)

    for file in folder.glob("*.pdf"):
        
        reader = PdfReader(file)
        pages=[]
        for page_num, page in enumerate(reader.pages, start=1):
            pages.append({
                "page": page_num,
                "text": page.extract_text() or "",
            })
        documents[file.name] = pages
        ##document will contain the source file name and the the value = list of pages
        ##{ "PDF_Research_Copilot_Chat_Record.pdf": [      # ← key = source (file name)
        ## {"page": 1, "text": "..."},                # ← value = list of pages
        ## {"page": 2, "text": "..."},
        ##...
        ## ]
        ##}
        ## we need "source" in case of multiple pdf in the future, so we need to keep 
        # the source in order the record of source for chunks
    return documents