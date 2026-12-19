# Veloce Search Engine

A Python DSA semester project demonstrating a local document index, prefix
autocomplete, TF-IDF ranking, and edit-distance spelling suggestions. Core
structures and algorithms are implemented in project modules; the project does
not use `heapq`, `difflib`, `bisect`, or Python's built-in sorting methods for
its DSA logic.

## Run

Requires Python 3.8 or later, the packages in `requirements.txt`, and the
Tesseract OCR application for scanned PDF pages. Install Tesseract on Windows
from [the UB Mannheim installer page](https://github.com/UB-Mannheim/tesseract/wiki)
and ensure `tesseract.exe` is available on `PATH`.

```text
python -m pip install -r requirements.txt
python main.py
```

To open the styled local web interface instead, run:

```text
python web_app.py
```

Then visit `http://127.0.0.1:8000/` in your browser. The responsive Veloce
interface adapts to phones, tablets, and desktops, and provides
live autocomplete and spelling suggestions, TF-IDF results, document snippets,
index statistics, and a light/dark appearance toggle. Select **Open full
document** on a result to read a TXT file or open its PDF, then use **Back to
search** to return without losing the results. The server listens on localhost
only.

## Deploy to Vercel

The project includes a FastAPI entry point in `app.py` and a `vercel.json`
configuration. From the project folder, deploy with:

```powershell
vercel --prod
```

If prompted, sign in and link the existing Vercel project. The CLI prints the
deployed URL when the build completes. Vercel installs dependencies from
`requirements.txt`; the TXT and PDF sample files are bundled with the function.
Vercel deployment indexes PDFs with selectable text; scanned-PDF OCR remains
available when running locally with Tesseract. Use `python web_app.py` for
local browsing; `vercel dev` can fail on some Windows CLI versions because of
Windows path escaping. The deployed search site and its bundled documents are
publicly reachable, so do not place private documents in `data/` before
deployment.

The program indexes `.txt` and `.pdf` files in `data/` at startup. It extracts
embedded PDF text first, then uses OCR on pages without selectable text.
Scanned-page OCR takes longer and its accuracy depends on image quality.
During search and autocomplete prompts, suggestions refresh as you type; press
Tab to accept the first autocomplete completion. Search results show a score,
source filename, and text snippet.

The sample collection contains 20 original technology and science study guides
in both TXT and PDF formats. Each TXT guide contains over 300 lines; the PDFs
are generated from the same original notes. The documents are original study
material, not copied articles. Run `python generate_sample_data.py` to
regenerate the 20 TXT/PDF pairs.

To use the engine from Python:

```python
from src.search_engine import SearchEngine

engine = SearchEngine("data")
response = engine.search("space exploration", top_k=3)
print(response["results"])
print(engine.autocomplete("comp"))
```

## Architecture

| Module | Responsibility |
| --- | --- |
| `src/search_engine.py` | Text parser, linked list, inverted index, trie, max-heap, Levenshtein spellchecker, merge sort, TXT/PDF loading, scoring, and suggestions. |
| `main.py` | Interactive terminal interface with live suggestions and elapsed-time display. |
| `web_app.py` | Local-only HTTP server exposing the search engine to the web interface. |
| `templates/index.html` | Responsive Veloce Search Engine user interface. |
| `generate_sample_data.py` | Creates the original long-form sample guides in TXT and PDF formats. |
| `data/` | Twenty 300+ line TXT guides and their twenty PDF versions. |

Document IDs are assigned in filename order, beginning at zero. The parser
removes a small common-English stopword set. TF is term occurrences divided by
the number of indexed tokens in that document; IDF is `log(N / DF)`, where `N`
is the corpus document count and `DF` is the number of documents containing the
term. A query returns documents matching at least one non-stopword query term.
Suggestions are displayed but are not silently substituted into the query.

## Data structures and complexity

Let `C` be input text characters, `T` token count, `L` a word length, `V` the
number of vocabulary terms, `D` the postings count for one term, `P` the total
number of distinct term-document postings, `n` the number of values being
sorted, and `R` the number of matching documents.

| Structure / algorithm | Time | Space | Notes |
| --- | --- | --- | --- |
| Text parser | `O(C)` | `O(T)` | Regex normalization and stopword filtering. |
| Singly linked postings list | `O(D)` add/find | `O(D)` | One node per distinct document for a term; frequency updates avoid duplicate nodes. |
| Custom hash table | Average `O(L)` hash plus bucket lookup; worst `O(V + L)` | `O(V + P)` | Separate chaining; hashing the string itself takes `O(L)`. |
| Trie | `O(σL)` per insert/search | `O(total characters)` | `σ` is the maximum node degree (bounded by the character alphabet); edges use node-local lists. |
| Trie autocomplete | `O(S + M log M)` | `O(S + H + M)` | `S` nodes visited, `M` matches sorted for stable output, `H` trie depth. |
| Max-heap | `O(log R)` push/pop; `O(1)` top | `O(R)` | Heap ordering uses score descending, then filename ascending. |
| Levenshtein DP | `O(ab)` per candidate | `O(ab)` | Full matrix for input lengths `a` and `b`. |
| Merge sort | `O(n log n)` | `O(n)` | Stable divide-and-conquer ordering implemented in `src/search_engine.py`. |
| Search scoring | `O(Tq + Pq + R log R)` plus spellcheck and heap operations | `O(N + R)` | `Tq` query processing; `Pq` postings visited; result candidates are sorted and loaded into the heap. Spellcheck runs edit distance against vocabulary terms. |

Indexing cost depends on postings-list lengths: adding each token scans its
term's existing document postings, for up to O(T * Dmax) postings work, where
`Dmax` is the largest postings-list length. Trie insertion adds
O(σ * total token characters), with bounded alphabet size `σ`. The simple
linked-list lookup and fixed-capacity hash table intentionally favor clarity
for a classroom demonstration over production-scale optimization.
