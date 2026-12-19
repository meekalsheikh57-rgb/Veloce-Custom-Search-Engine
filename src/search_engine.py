import math
import os
import re
from io import BytesIO

from pypdf import PdfReader


def merge_sort(items, key=None, reverse=False):
    if key is None:
        key = lambda item: item
    values = list(items)
    if len(values) < 2:
        return values

    middle = len(values) // 2
    left = merge_sort(values[:middle], key, reverse)
    right = merge_sort(values[middle:], key, reverse)
    merged = []
    left_index = 0
    right_index = 0

    while left_index < len(left) and right_index < len(right):
        left_key = key(left[left_index])
        right_key = key(right[right_index])
        take_left = left_key >= right_key if reverse else left_key <= right_key
        if take_left:
            merged.append(left[left_index])
            left_index += 1
        else:
            merged.append(right[right_index])
            right_index += 1

    merged.extend(left[left_index:])
    merged.extend(right[right_index:])
    return merged


class TextParser:
    STOPWORDS = {
        "a", "an", "and", "are", "as", "at", "be", "been", "by", "for",
        "from", "has", "have", "in", "into", "is", "it", "its", "of", "on",
        "or", "that", "the", "their", "this", "to", "was", "were", "with",
    }

    _NON_LETTER = re.compile(r"[^a-z0-9\s]")
    _WHITESPACE = re.compile(r"\s+")

    @classmethod
    def tokenize(cls, text, remove_stopwords=True):
        normalized = text.lower()
        normalized = cls._NON_LETTER.sub(" ", normalized)
        normalized = cls._WHITESPACE.sub(" ", normalized).strip()
        tokens = normalized.split() if normalized else []
        if remove_stopwords:
            tokens = [token for token in tokens if token not in cls.STOPWORDS]
        return tokens


class OccurrenceNode:
    def __init__(self, doc_id, frequency=1):
        self.doc_id = doc_id
        self.frequency = frequency
        self.next = None


class LinkedList:
    def __init__(self):
        self.head = None
        self.length = 0

    def add_or_increment(self, doc_id):
        current = self.head
        while current is not None:
            if current.doc_id == doc_id:
                current.frequency += 1
                return current
            current = current.next

        node = OccurrenceNode(doc_id)
        if self.head is None:
            self.head = node
        else:
            current = self.head
            while current.next is not None:
                current = current.next
            current.next = node
        self.length += 1
        return node

    def find(self, doc_id):
        current = self.head
        while current is not None:
            if current.doc_id == doc_id:
                return current
            current = current.next
        return None

    def __iter__(self):
        current = self.head
        while current is not None:
            yield current
            current = current.next

    def __len__(self):
        return self.length


class TrieNode:
    def __init__(self):
        self.children = []
        self.is_word = False


class Trie:
    def __init__(self):
        self.root = TrieNode()
        self.word_count = 0

    @staticmethod
    def _find_child(node, character):
        for edge_character, child in node.children:
            if edge_character == character:
                return child
        return None

    def insert(self, word):
        if not word:
            return
        node = self.root
        for character in word:
            child = self._find_child(node, character)
            if child is None:
                child = TrieNode()
                node.children.append((character, child))
            node = child
        if not node.is_word:
            node.is_word = True
            self.word_count += 1

    def search(self, word):
        node = self.root
        for character in word:
            node = self._find_child(node, character)
            if node is None:
                return False
        return node.is_word

    def autocomplete(self, prefix, limit=5):
        if limit <= 0:
            return []
        node = self.root
        for character in prefix:
            node = self._find_child(node, character)
            if node is None:
                return []

        matches = []

        def visit(current, word):
            if current.is_word:
                matches.append(word)
            for character, child in current.children:
                visit(child, word + character)

        visit(node, prefix)
        return merge_sort(matches)[:limit]

    def words(self):
        return self.autocomplete("", self.word_count)


class _HashEntry:
    def __init__(self, key, value, next_entry=None):
        self.key = key
        self.value = value
        self.next = next_entry


class InvertedIndex:
    def __init__(self, capacity=257):
        self.capacity = capacity
        self.buckets = [None] * capacity
        self.term_count = 0

    def _bucket_index(self, word):
        value = 0
        for character in word:
            value = (value * 31 + ord(character)) % self.capacity
        return value

    def _find_entry(self, word):
        entry = self.buckets[self._bucket_index(word)]
        while entry is not None:
            if entry.key == word:
                return entry
            entry = entry.next
        return None

    def add(self, word, doc_id):
        index = self._bucket_index(word)
        entry = self.buckets[index]
        while entry is not None:
            if entry.key == word:
                entry.value.add_or_increment(doc_id)
                return
            entry = entry.next
        postings = LinkedList()
        postings.add_or_increment(doc_id)
        self.buckets[index] = _HashEntry(word, postings, self.buckets[index])
        self.term_count += 1

    def get_postings(self, word):
        entry = self._find_entry(word)
        return entry.value if entry is not None else None

    def document_frequency(self, word):
        postings = self.get_postings(word)
        return len(postings) if postings is not None else 0

    def words(self):
        for bucket in self.buckets:
            entry = bucket
            while entry is not None:
                yield entry.key
                entry = entry.next


class MaxHeap:
    def __init__(self):
        self._items = []

    @staticmethod
    def _higher_priority(left, right):
        if left[0] != right[0]:
            return left[0] > right[0]
        return left[1] < right[1]

    def push(self, item):
        self._items.append(item)
        self._heapify_up(len(self._items) - 1)

    def pop(self):
        if not self._items:
            raise IndexError("pop from empty MaxHeap")
        if len(self._items) == 1:
            return self._items.pop()
        maximum = self._items[0]
        self._items[0] = self._items.pop()
        self._heapify_down(0)
        return maximum

    def _heapify_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if self._higher_priority(self._items[parent], self._items[index]):
                break
            self._items[parent], self._items[index] = (
                self._items[index], self._items[parent]
            )
            index = parent

    def _heapify_down(self, index):
        size = len(self._items)
        while True:
            left = index * 2 + 1
            right = left + 1
            best = index
            if left < size and self._higher_priority(
                self._items[left], self._items[best]
            ):
                best = left
            if right < size and self._higher_priority(
                self._items[right], self._items[best]
            ):
                best = right
            if best == index:
                return
            self._items[index], self._items[best] = (
                self._items[best], self._items[index]
            )
            index = best

    def __len__(self):
        return len(self._items)


class SpellChecker:
    @staticmethod
    def edit_distance(first, second):
        rows = len(first) + 1
        columns = len(second) + 1
        matrix = [[0] * columns for _ in range(rows)]

        for row in range(rows):
            matrix[row][0] = row
        for column in range(columns):
            matrix[0][column] = column

        for row in range(1, rows):
            for column in range(1, columns):
                substitution_cost = 0 if first[row - 1] == second[column - 1] else 1
                matrix[row][column] = min(
                    matrix[row - 1][column] + 1,
                    matrix[row][column - 1] + 1,
                    matrix[row - 1][column - 1] + substitution_cost,
                )
        return matrix[-1][-1]

    @classmethod
    def suggest(cls, word, vocabulary, maximum_distance=2):
        best_distance = maximum_distance + 1
        suggestions = []
        for candidate in vocabulary:
            distance = cls.edit_distance(word, candidate)
            if distance < best_distance:
                best_distance = distance
                suggestions = [candidate]
            elif distance == best_distance and distance <= maximum_distance:
                suggestions.append(candidate)
        if best_distance > maximum_distance:
            return []
        return merge_sort(suggestions)


class SearchEngine:
    def __init__(self, data_directory, enable_ocr=True):
        self.data_directory = data_directory
        self.enable_ocr = enable_ocr
        self.index = InvertedIndex()
        self.trie = Trie()
        self.documents = []
        self.document_lengths = []
        self._index_documents()

    def _index_documents(self):
        if not os.path.isdir(self.data_directory):
            raise FileNotFoundError(
                "Data directory does not exist: " + self.data_directory
            )
        filenames = [
            name for name in os.listdir(self.data_directory)
            if name.lower().endswith((".txt", ".pdf"))
        ]
        filenames = merge_sort(filenames)

        for filename in filenames:
            path = os.path.join(self.data_directory, filename)
            if filename.lower().endswith(".pdf"):
                reader = PdfReader(path)
                page_text = []
                for page_number, page in enumerate(reader.pages):
                    extracted = page.extract_text() or ""
                    if not extracted.strip() and self.enable_ocr:
                        extracted = self._ocr_pdf_page(path, page_number)
                    page_text.append(extracted)
                text = "\n".join(page_text)
            else:
                with open(path, "r", encoding="utf-8") as source:
                    text = source.read()
            doc_id = len(self.documents)
            tokens = TextParser.tokenize(text)
            self.documents.append({
                "doc_id": doc_id,
                "name": filename,
                "text": text,
                "tokens": tokens,
            })
            self.document_lengths.append(len(tokens))
            for token in tokens:
                self.index.add(token, doc_id)
                self.trie.insert(token)

    @staticmethod
    def _ocr_pdf_page(path, page_number):
        import pymupdf
        import pytesseract
        from PIL import Image

        with pymupdf.open(path) as document:
            page = document.load_page(page_number)
            image_bytes = page.get_pixmap(dpi=200, alpha=False).tobytes("png")
        with Image.open(BytesIO(image_bytes)) as image:
            try:
                return pytesseract.image_to_string(image, lang="eng")
            except pytesseract.pytesseract.TesseractNotFoundError as error:
                raise RuntimeError(
                    "Tesseract OCR was not found. Install Tesseract and add "
                    "its executable to PATH, then restart the terminal."
                ) from error

    def autocomplete(self, prefix, limit=5):
        normalized = TextParser.tokenize(prefix, remove_stopwords=False)
        if not normalized:
            return self.trie.autocomplete("", limit)
        return self.trie.autocomplete(normalized[0], limit)

    def live_suggestions(self, text, limit=5):
        if not text or text[-1].isspace():
            return {"completions": [], "correction": None}
        current_part = text.split()[-1]
        tokens = TextParser.tokenize(current_part, remove_stopwords=False)
        if not tokens:
            return {"completions": [], "correction": None}
        word = tokens[-1]
        completions = self.trie.autocomplete(word, limit)
        correction = None
        if not completions and len(word) >= 3 and not self.trie.search(word):
            suggestions = SpellChecker.suggest(word, self.trie.words())
            if suggestions:
                correction = suggestions[0]
        return {"completions": completions, "correction": correction}

    def spellcheck(self, query):
        tokens = TextParser.tokenize(query)
        corrections = []
        for token in tokens:
            if not self.trie.search(token):
                suggestions = SpellChecker.suggest(token, self.trie.words())
                if suggestions:
                    corrections.append((token, suggestions[0]))
        return corrections

    def search(self, query, top_k=5):
        query_tokens = TextParser.tokenize(query)
        if top_k <= 0 or not query_tokens:
            return {"results": [], "corrections": self.spellcheck(query)}

        corrections = self.spellcheck(query)
        terms = []
        for token in query_tokens:
            if token not in terms:
                terms.append(token)

        scores = [0.0] * len(self.documents)
        matched_terms = [[] for _ in self.documents]
        total_documents = len(self.documents)
        for term in terms:
            postings = self.index.get_postings(term)
            if postings is None:
                continue
            document_frequency = len(postings)
            if document_frequency == 0:
                continue
            inverse_document_frequency = math.log(
                total_documents / document_frequency
            )
            for occurrence in postings:
                doc_id = occurrence.doc_id
                length = self.document_lengths[doc_id]
                term_frequency = occurrence.frequency / length if length else 0.0
                scores[doc_id] += term_frequency * inverse_document_frequency
                matched_terms[doc_id].append(term)

        candidates = []
        for doc_id, score in enumerate(scores):
            if matched_terms[doc_id]:
                document = self.documents[doc_id]
                candidates.append({
                    "doc_id": doc_id,
                    "name": document["name"],
                    "score": score,
                    "matched_terms": matched_terms[doc_id],
                    "snippet": self._make_snippet(
                        document["text"], matched_terms[doc_id]
                    ),
                })

        ordered = merge_sort(
            candidates,
            key=lambda result: (-result["score"], result["name"]),
        )
        heap = MaxHeap()
        for result in ordered:
            heap.push((result["score"], result["name"], result))

        results = []
        while len(heap) and len(results) < top_k:
            results.append(heap.pop()[2])
        return {"results": results, "corrections": corrections}

    @staticmethod
    def _make_snippet(text, terms, context=65):
        lowered = text.lower()
        position = -1
        for term in terms:
            candidate_position = lowered.find(term)
            if candidate_position >= 0 and (
                position < 0 or candidate_position < position
            ):
                position = candidate_position
        if position < 0:
            return text[:context * 2].strip()
        start = max(0, position - context)
        end = min(len(text), position + context)
        snippet = text[start:end].strip().replace("\n", " ")
        if start > 0:
            snippet = "..." + snippet
        if end < len(text):
            snippet += "..."
        return snippet
