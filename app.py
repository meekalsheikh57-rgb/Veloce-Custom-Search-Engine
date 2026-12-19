from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse

from src.search_engine import SearchEngine


ROOT_DIRECTORY = Path(__file__).resolve().parent
DATA_DIRECTORY = ROOT_DIRECTORY / "data"
PAGE_PATH = ROOT_DIRECTORY / "templates" / "index.html"
ENGINE = SearchEngine(str(DATA_DIRECTORY), enable_ocr=False)

app = FastAPI(title="Veloce Search Engine", docs_url=None, redoc_url=None)


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(
        PAGE_PATH.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/info")
def info():
    return {
        "documents": len(ENGINE.documents),
        "terms": ENGINE.trie.word_count,
    }


@app.get("/api/suggestions")
def suggestions(q: str = ""):
    return ENGINE.live_suggestions(q)


@app.get("/api/search")
def search(q: str = "", top_k: int = Query(10, ge=1, le=10)):
    return ENGINE.search(q, top_k=top_k)


@app.get("/api/document")
def document(name: str = Query(..., min_length=1)):
    result = next(
        (item for item in ENGINE.documents if item["name"] == name),
        None,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    is_pdf = name.lower().endswith(".pdf")
    return {
        "name": name,
        "file_type": "pdf" if is_pdf else "txt",
        "text": "" if is_pdf else result["text"],
        "file_url": "/api/file?name=" + quote(name, safe="") if is_pdf else "",
    }


@app.get("/api/file")
def pdf_file(name: str = Query(..., min_length=1)):
    result = next(
        (
            item for item in ENGINE.documents
            if item["name"] == name and name.lower().endswith(".pdf")
        ),
        None,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="PDF not found.")

    return FileResponse(
        DATA_DIRECTORY / result["name"],
        media_type="application/pdf",
        headers={
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
