from __future__ import annotations

from storyvid.audiobook.models import PublicDomainBook

# Curated starter list of US public-domain novels hosted on Project Gutenberg. Gutenberg only
# hosts texts confirmed public domain in the US, so a real Gutenberg ID is itself a reasonable
# verification anchor for the TEXT - unlike the shadowing/ package's films, where PD status had
# to be independently tracked down per title. Still, re-verify each `source_url` resolves to the
# expected title before relying on this list for a real publish - IDs can occasionally be
# reassigned/retired, and this list was populated from well-known, commonly-cited IDs rather than
# independently checked line-by-line.
#
# Note: cover art is normally a SEPARATE copyright from the text (see audiobook/cover_card.py's
# fallback plain card) - modern reprint/Gutenberg cover images are frequently not verifiably PD
# even when the underlying text is. `illustration_url`, where set, is an exception verified on a
# per-title basis: it points at an illustration bundled directly in Gutenberg's OWN official
# edition of that exact book (confirmed to actually load and be a real illustration, not a
# generic placeholder), not a modern publisher's cover sourced from elsewhere - re-verify before
# adding a new one the same way `source_url` claims are re-verified.
PD_BOOKS: list[PublicDomainBook] = [
    PublicDomainBook(
        gutenberg_id=1342,
        title="Pride and Prejudice",
        author="Jane Austen",
        year=1813,
        source_url="https://www.gutenberg.org/ebooks/1342",
        verification_note="Pre-1928 US publication; PD in the US.",
    ),
    PublicDomainBook(
        gutenberg_id=84,
        title="Frankenstein; or, The Modern Prometheus",
        author="Mary Shelley",
        year=1818,
        source_url="https://www.gutenberg.org/ebooks/84",
        verification_note="Pre-1928 US publication; PD in the US.",
    ),
    PublicDomainBook(
        gutenberg_id=11,
        title="Alice's Adventures in Wonderland",
        author="Lewis Carroll",
        year=1865,
        source_url="https://www.gutenberg.org/ebooks/11",
        verification_note="Pre-1928 US publication; PD in the US.",
        illustration_url="https://www.gutenberg.org/cache/epub/11/images/cover.jpg",
    ),
    PublicDomainBook(
        gutenberg_id=345,
        title="Dracula",
        author="Bram Stoker",
        year=1897,
        source_url="https://www.gutenberg.org/ebooks/345",
        verification_note="Pre-1928 US publication; PD in the US.",
    ),
    PublicDomainBook(
        gutenberg_id=2701,
        title="Moby-Dick; or, The Whale",
        author="Herman Melville",
        year=1851,
        source_url="https://www.gutenberg.org/ebooks/2701",
        verification_note="Pre-1928 US publication; PD in the US.",
    ),
    PublicDomainBook(
        gutenberg_id=1661,
        title="The Adventures of Sherlock Holmes",
        author="Arthur Conan Doyle",
        year=1892,
        source_url="https://www.gutenberg.org/ebooks/1661",
        verification_note="Pre-1928 US publication; PD in the US.",
    ),
    PublicDomainBook(
        gutenberg_id=64317,
        title="The Great Gatsby",
        author="F. Scott Fitzgerald",
        year=1925,
        source_url="https://www.gutenberg.org/ebooks/64317",
        verification_note="Entered US public domain 2021-01-01 (95-year term).",
    ),
]


def find_book(query: str) -> PublicDomainBook:
    """Look up a library book by exact gutenberg_id or by (partial, case-insensitive) title."""
    q = query.strip().lower()

    for book in PD_BOOKS:
        if str(book.gutenberg_id) == q:
            return book

    title_matches = [b for b in PD_BOOKS if q in b.title.lower()]
    if len(title_matches) == 1:
        return title_matches[0]
    if len(title_matches) > 1:
        options = ", ".join(f"{b.title} ({b.author})" for b in title_matches)
        raise ValueError(f"'{query}' matches multiple books: {options}. Be more specific.")

    available = ", ".join(f"{b.title} ({b.author})" for b in PD_BOOKS)
    raise ValueError(f"No book matching '{query}' in the library. Available: {available}")
