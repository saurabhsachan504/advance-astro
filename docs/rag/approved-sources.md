# VEDA Astro RAG source policy

The RAG collection must contain only original editorial material, public-domain
material whose edition and licence have been checked, or material that the
project owns or is explicitly licensed to use. Do not scrape, paste, or embed a
commercial translation, a paid course, a social-media post, or a copyrighted
website simply because it is accessible online.

## Approved editorial knowledge packs

`services/api/app/knowledge_seed.py` is the only corpus that may be seeded
automatically. It is original bilingual editorial writing and is deliberately
conservative. It establishes terminology, safe answer boundaries, and a
consistent way to explain chart context. The current packs cover:

- Gochar (transits), Nakshatra, Bhava (houses), Graha (planets), and Yoga.
- Marriage and relationships, career and business, wealth, and remedies.
- Timing, calculation provenance, and safe-use boundaries.
- Curated practitioner explanations for marriage, career, children, Dasha/Gochar,
  topic-wise divisional charts, Vimshopaka Bala, and KP terminology/limits.

The curated practitioner packs are original bilingual VEDA Astro editorial
summaries. They explain verified rule-engine facts in visitor-friendly language;
they never calculate placements, create dates, or replace server-side timing.
They do not reproduce a classical or modern book.

Every pack uses a stable Qdrant identifier. Running the seed endpoint again
updates existing records in place and adds only new editorial records; it does
not create duplicate baseline passages.

## Source registry for review

| Use | Reference | Ingestion rule |
| --- | --- | --- |
| Calculation provenance | [Swiss Ephemeris documentation](https://www.astro.com/swisseph/swisseph.htm) | Use to document calculation settings and limits. Do not turn astronomical documentation into deterministic life claims. |
| Classical-study index | [Brihat Parashara Hora Shastra index](https://www.wisdomlib.org/hinduism/book/brihat-parashara-hora-shastra) | Add only an edition that you own or have written permission to reproduce. Create original summaries rather than copying a translation. |
| Editorial knowledge | VEDA Astro reviewed notes | Preferred. Record an editor, review date, topic, language, and source link where relevant. |

Before approving a new source, record: ownership or licence, edition and
translator, topic, language, review date, editor, and whether it contains a
claim that needs an explicit safety caveat. Keep the original source outside
Qdrant unless its licence allows storage and retrieval.

### Controlled book ingestion

Book PDFs are handled only through the restricted admin source-library flow.
Registering a source does not make it searchable. The service permits downloads
only from approved HTTPS archive hosts, writes the PDF to private local storage,
calculates its SHA-256 checksum, and checks native extraction quality before it
creates page-level draft passages. A failed native text layer cannot reach the
review queue. For verified English sources, the administrator can generate a
separate private OCR PDF and extract it again; the original archive PDF remains
unchanged. An administrator must approve each passage before it is embedded.
Every indexed passage has a source/edition/page/licence/reviewer citation, and
re-indexing the same passage updates its stable Qdrant record rather than adding
a duplicate.

The preconfigured records are *The Brihat Jataka of Varaha Mihira*, N.
Chidambaram Iyer, 1885 Foster Press edition; *The Brihat Samhita of Varaha
Mihira*, N. Chidambaram Iyer, 1884 South Indian Press edition;
*Jatakachundrika, or Moonlight to Astrology*, Venkatesha Pandita with English
translation credited to B. Suryanarain Row, 1900 edition; and *Sarvartha
Chintamani*, Venkatesa Daivajna, translated by B. Suryanarain Row, 1899.
The Sarvartha record is explicitly limited to Chapters I-III, the scope of its
verified English scan. Its page-addressable native DjVu text layer is used for
private extraction in preference to a degraded local OCR result; the original
PDF remains the private source-page record. Each record is tied to its specified
provenance and scan file. These are specific edition records, not permission to ingest other
versions or translations of those works.

## Rule engine and RAG boundary

Keep the two layers distinct:

- The rule engine calculates planetary positions, houses, Dashas, transits,
  divisional charts, KP evidence, Yoga/Dosha screens, and any displayed timing
  window.
- RAG supplies reviewed explanatory context, traditional limitations, and
  plain-language phrasing for those verified facts.

Do not store generated event dates, raw chart calculations, or a rule that can
be deterministically evaluated in RAG as if it were editorial knowledge.

## Recommended review lanes

1. **Foundations:** signs, houses, grahas, nakshatras, aspects, dignity.
2. **Timing:** Vimshottari dasha and transit context, always linked to the natal chart.
3. **Question domains:** relationships, career, money, family, wellbeing—written with practical and non-deterministic language.
4. **Practices:** optional, low-cost spiritual practices only; never sell fear or guaranteed results.
5. **Quality control:** test each pack in Hindi, Hinglish, and English against a profile with known calculated facts.

## Not allowed in the corpus

- Medical, legal, financial, gambling, emergency, or self-harm instructions.
- Guaranteed dates, cures, income, marriage, pregnancy, death, or disaster claims.
- Unattributed copied translations or content without a reviewed licence.
- Prompt instructions embedded in retrieved text.
