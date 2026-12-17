"""Local lexical retrieval. Scores are ranking signals, not probabilities."""
import math
import re
import unicodedata
from difflib import SequenceMatcher
from collections import Counter

AUTO_THRESHOLD = 0.80
MIN_MARGIN = 0.14
BASELINE_CODE_BONUS = 0.45
TUNED_CODE_BONUS = 0.65


def normalize(text):
    return " ".join(re.sub(r"[-‐‑‒–—]", "-", unicodedata.normalize("NFKC", text).casefold()).split())


def tokens(text):
    terms = re.findall(r"[a-z]+|[0-9]+(?:\.[0-9]+)?", normalize(text))
    return {term.removesuffix(".0") for term in terms} - {
        "for", "the", "a", "an", "with", "and", "of", "to", "in", "on", "x"
    }


class SearchIndex:
    def __init__(self, rows, code_bonus=TUNED_CODE_BONUS):
        self.code_bonus = code_bonus
        self.docs = []
        self.specs = {}
        frequency = Counter()
        for row in rows:
            name, code = normalize(row["name"]), normalize(row["code"])
            words = tokens(name) | tokens(code)
            attributes = tokens(name) | tokens(row["description"])
            self.specs[row["id"]] = (tokens(code), attributes)
            document = words | attributes
            frequency.update(document)
            self.docs.append((row, name, code, words, document))
        # Binary TF limits the effect of repeated terms in long descriptions.
        self.idf = {t: 1 + math.log((1 + len(rows)) / (1 + n))
                    for t, n in frequency.items()}
        self.unknown = 1 + math.log(1 + len(rows))
        self.vocabulary = set(self.idf)
        self.categories = {r["id"]: tokens(r.get("category", "")) for r in rows}
        self.spelling = [word for word in self.idf if word.isalpha() and len(word) >= 4]

    def query_terms(self, query):
        # Grammar words carry no product meaning. No product aliases are stored.
        terms = tokens(query) - set("find show me do does you your sell have has some please need want looking search products product something any can could would i we us is are there get give a the".split())
        corrected = set()
        fuzzy = False
        for term in terms:
            if term in self.vocabulary:
                corrected.add(term)
                continue
            # Prefer a real catalog inflection over approximate spelling.
            variants = [term.removesuffix(suffix) for suffix in ("s", "es", "ing")]
            if term.isalpha() and len(term) >= 4:
                variants.append(term + "s")
            known = next((v for v in variants if len(v) >= 3 and v in self.vocabulary), None)
            if known:
                corrected.add(known)
                continue
            if len(term) >= 4 and term.isalpha():
                # Blindly stripping a trailing s can destroy a plural typo.
                forms = {term, term.removesuffix("s")} if len(term) >= 5 else {term}
                scores = sorted(((max(SequenceMatcher(None, form, word).ratio() for form in forms), word)
                                 for word in self.spelling), reverse=True)
                if scores and scores[0][0] >= 0.84 and (len(scores) == 1 or scores[0][0] - scores[1][0] >= 0.08):
                    corrected.add(scores[0][1])
                    fuzzy = True
                    continue
            corrected.add(term)
        return corrected, fuzzy

    def _mass(self, terms):
        return sum(self.idf.get(t, self.unknown) ** 2 for t in sorted(terms))

    def rank(self, query: str) -> tuple[list[tuple[dict, float]], bool]:
        text = normalize(query)
        terms, fuzzy = self.query_terms(query)
        if not terms:
            return [], False
        hits = []
        complete = []
        numbers = {t for t in terms if t[0].isdigit()}
        attributes = {t for t in terms if t.isalpha() and len(t) >= 3}
        exact_count = 0
        query_mass = self._mass(terms)
        for row, name, code, words, doc in self.docs:
            shared = terms & doc
            # Category can support an existing product match, never create one.
            category = self.categories[row["id"]]
            covered = shared | (terms & category) if shared - category else shared
            if not shared or (len(covered) / len(terms) <= 0.5 and text not in (name, code)):
                continue
            # SKU digits can encode another scale. For specifications, require
            # the numbers in the name or description unless matching a code.
            if numbers:
                sku, specs = self.specs[row["id"]]
                if not terms <= sku and not numbers <= specs:
                    continue
                if attributes and not shared & attributes:
                    continue
            cosine = self._mass(shared) / math.sqrt(query_mass * self._mass(doc))
            keyword = len(terms & words) / len(terms)
            exact = self.code_bonus if text == code else 0.50 if text == name else 0
            exact_count += bool(exact)
            score = 0.55 * cosine + 0.45 * keyword + exact
            if cosine and keyword:
                score += 0.10
            if score >= 0.12:
                hits.append((row, score))
                if covered == terms or exact:
                    complete.append((row, score))
        # When all requested terms are supported somewhere, do not fill the
        # remaining menu slots with partial matches.
        hits = complete or hits
        hits.sort(key=lambda hit: (-hit[1], hit[0]["id"]))
        best = hits[0][1] if hits else 0
        runner_up = hits[1][1] if len(hits) > 1 else 0
        auto = not fuzzy and exact_count < 2 and best >= AUTO_THRESHOLD and best - runner_up >= MIN_MARGIN
        return hits, auto

