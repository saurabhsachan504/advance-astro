import pytest
from fastapi import HTTPException
from types import SimpleNamespace

from app.knowledge_library import (
    APPROVED_DOWNLOAD_HOSTS,
    BRIHAT_JATAKA_SOURCE,
    BRIHAT_SAMHITA_SOURCE,
    JATAKA_CHANDRIKA_SOURCE,
    NATIVE_PAGE_TEXT_URLS,
    OCR_MAX_IMAGE_MPIXELS,
    SARVARTHA_CHINTAMANI_SOURCE,
    _chapter_heading_for_source,
    _is_approved_download_host,
    _automatic_approval_hold_reason,
    _parse_djvu_xml_pages,
    _split_page,
    _validate_source_urls,
    assess_text_quality,
    chunk_quality_status,
    clean_ocr_text,
)


def test_brihat_jataka_seed_has_specific_public_domain_provenance():
    source = BRIHAT_JATAKA_SOURCE

    assert source["work_title"] == "The Brihat Jataka of Varaha Mihira"
    assert source["publication_year"] == 1885
    assert source["source_type"] == "public_domain"
    assert source["license_status"] == "public_domain_verified"
    assert "Public Domain Mark" in source["license_reference"]
    _validate_source_urls(source["source_url"], source["download_url"])


def test_brihat_samhita_seed_has_specific_public_domain_provenance():
    source = BRIHAT_SAMHITA_SOURCE

    assert source["work_title"] == "The Brihat Samhita of Varaha Mihira"
    assert source["publication_year"] == 1884
    assert source["text_language"] == "en"
    assert source["source_type"] == "public_domain"
    assert source["license_status"] == "public_domain_verified"
    assert "Public Domain Mark" in source["license_reference"]
    assert "b29353130" in source["download_url"]
    _validate_source_urls(source["source_url"], source["download_url"])


def test_jataka_chandrika_seed_has_specific_public_domain_provenance():
    source = JATAKA_CHANDRIKA_SOURCE

    assert source["work_title"] == "Jatakachundrika, or Moonlight to Astrology"
    assert source["publication_year"] == 1900
    assert source["text_language"] == "en"
    assert source["source_type"] == "public_domain"
    assert source["license_status"] == "public_domain_verified"
    assert "Public Domain Mark" in source["license_reference"]
    assert source["download_url"].startswith("https://archive.org/download/")
    assert "Jataka%20Chandrika" in source["download_url"]
    _validate_source_urls(source["source_url"], source["download_url"])


def test_sarvartha_chintamani_seed_records_its_limited_verified_english_scope():
    source = SARVARTHA_CHINTAMANI_SOURCE

    assert source["work_title"] == "Sarvartha Chintamani"
    assert source["publication_year"] == 1899
    assert source["text_language"] == "en"
    assert source["source_type"] == "public_domain"
    assert source["license_status"] == "public_domain_verified"
    assert "Chapters I-III only" in source["edition"]
    assert "Chapters I-III only" in source["license_reference"]
    assert source["download_url"].startswith("https://archive.org/download/")
    _validate_source_urls(source["source_url"], source["download_url"])


def test_sarvartha_uses_the_verified_archive_native_page_text_layer():
    native_text_url = NATIVE_PAGE_TEXT_URLS[SARVARTHA_CHINTAMANI_SOURCE["slug"]]

    assert native_text_url.endswith("_djvu.xml")
    _validate_source_urls(native_text_url, native_text_url)


def test_sarvartha_rejects_invalid_ocr_roman_chapter_heading():
    sarvartha = SimpleNamespace(slug=SARVARTHA_CHINTAMANI_SOURCE["slug"])
    other_source = SimpleNamespace(slug=BRIHAT_JATAKA_SOURCE["slug"])

    assert _chapter_heading_for_source(sarvartha, "CHAPTER ILD\nText") is None
    assert _chapter_heading_for_source(sarvartha, "CHAPTER II\nText") == "Chapter II"
    assert _chapter_heading_for_source(other_source, "CHAPTER ILD\nText") == "Chapter ILD"


def test_djvu_xml_parser_preserves_page_boundaries_and_words():
    document = b"""<?xml version='1.0'?><DjVuXML><BODY>
    <OBJECT><HIDDENTEXT><PAGECOLUMN><WORD>First</WORD><WORD>page.</WORD></PAGECOLUMN></HIDDENTEXT></OBJECT>
    <OBJECT><HIDDENTEXT><PAGECOLUMN><WORD>Second</WORD><WORD>page.</WORD></PAGECOLUMN></HIDDENTEXT></OBJECT>
    </BODY></DjVuXML>"""

    assert _parse_djvu_xml_pages(document) == [(1, "First page."), (2, "Second page.")]


def test_source_downloads_are_limited_to_verified_archive_hosts():
    assert "archive.org" in APPROVED_DOWNLOAD_HOSTS
    assert _is_approved_download_host("dn790000.ca.archive.org")
    assert not _is_approved_download_host("archive.org.untrusted.example")

    with pytest.raises(HTTPException, match="approved HTTPS archive host"):
        _validate_source_urls(
            BRIHAT_JATAKA_SOURCE["source_url"],
            "https://untrusted.example.org/book.pdf",
        )


def test_private_ocr_allows_verified_high_resolution_archive_pages():
    assert OCR_MAX_IMAGE_MPIXELS == "800"


def test_page_splitter_keeps_small_passages_and_splits_large_ones():
    short = "A reviewed passage with sufficient content for an exact, page-level source record."
    assert _split_page(short) == [short]

    large = ("A sentence that belongs to this historical page. " * 150).strip()
    passages = _split_page(large, max_chars=400)

    assert len(passages) > 1
    assert all(30 <= len(passage) <= 400 for passage in passages)


def test_text_quality_check_blocks_merged_or_mojibake_pdf_text_layers():
    broken = "BRIHATJATAKA.MercuryandSaturnarethefriendsofVenusâ€™andJupiter." * 12
    quality = assess_text_quality([(1, broken), (2, broken)])

    assert quality["passed"] is False
    assert quality["bad_pages"] == 2
    assert quality["merged_word_runs"] >= 2


def test_text_quality_check_accepts_readable_english_pages():
    readable = (
        "This readable historical page contains individual words, normal punctuation, and a clear sentence. "
        "It can be reviewed by an administrator before any passage is approved for retrieval. "
    ) * 4
    quality = assess_text_quality([(1, readable), (2, readable)])

    assert quality["passed"] is True
    assert quality["bad_pages"] == 0


def test_clean_ocr_text_repairs_encoding_and_line_break_hyphenation_without_guessing_words():
    cleaned = clean_ocr_text("The pla-\nnet is at 20\u00c2\u00b0; \u00e2\u20ac\u2122quoted\u00e2\u20ac\u2122 text remains reviewable.")

    assert cleaned == "The planet is at 20\u00b0; 'quoted' text remains reviewable."
    assert chunk_quality_status((cleaned + " This sentence is retained for a source-page quality review.") * 3) == "passed"


def test_automatic_review_only_accepts_substantive_clean_english_pages():
    clean_page = (
        "Chapter I. This source page contains readable English sentences and clear punctuation. "
        "It is long enough to be assessed as a substantive historic-text passage before indexing. "
    ) * 4

    assert _automatic_approval_hold_reason(SimpleNamespace(text=clean_page, quality_status="passed")) is None
    assert "too little" in _automatic_approval_hold_reason(SimpleNamespace(text="A short page.", quality_status="passed"))
    assert "quality" in _automatic_approval_hold_reason(SimpleNamespace(text=clean_page, quality_status="needs_attention"))
