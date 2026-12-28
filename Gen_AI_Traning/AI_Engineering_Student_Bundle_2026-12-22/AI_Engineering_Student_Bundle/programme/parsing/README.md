# The reference parser

Week 3 extension E1 gives you the hard document set and this reference parser
configuration, and the capstone reaches for the same route on day 3.

The document set it reads is `programme/hard_documents/`.

The vision route uses your own key and the same settings as the rest of the
course, read from your environment or your `.env`: `LLM_PROVIDER` (`openai` or
`anthropic`), `LLM_MODEL`, and `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`. Without a
key it runs the free routes only.

Measured on 27 August 2026 with `gpt-4.1-mini`. The free routes were re-checked
on 25 November 2026 against the reissued lockfile, with the same result.

Run it from the root of your repository, so it uses your environment and your
`.env`. `<bundle>` is wherever you unzipped `AI_Engineering_Student_Bundle`:

    uv run python <bundle>/programme/parsing/reference_parser.py --no-ocr   # free, no key needed
    uv run python <bundle>/programme/parsing/reference_parser.py            # adds the vision route

It writes what it extracts next to itself, in `extracted/` and `review_queue.jsonl`.
Run from inside the bundle, or with plain `python`, it fails with
`No module named 'pypdf'`.

Measured, both ways:

    extracted 7, queued 2   without OCR
    extracted 8, queued 1   with OCR

    footnote-heavy-refunds.txt           direct      conf=1.0   238 chars
    legacy-warranty-1998.txt             direct      conf=1.0   111 chars
    messy-headings-escalation.txt        direct      conf=1.0   482 chars
    mixed-language-notice.txt            direct      conf=1.0   241 chars
    scan-returns-addendum-2019.pdf       vision-ocr  conf=0.7   459 chars  <- needs eyes
    supplier-notice-2026.md              direct      conf=1.0   578 chars
    table-sla-matrix.pdf                 pdf-text    conf=1.0   493 chars
    two-column-compensation-notice.pdf   pdf-text    conf=1.0   824 chars
    QUEUED empty-scan-placeholder.txt    no extractable text and no page image

The one document that stays queued has no text and no image. That is correct
behaviour and it is the point of the exercise: it is queued, with a reason,
rather than dropped. A document that vanishes silently is indistinguishable to
the reader from a policy that does not exist.

## The OCR route

The course chose the route: a vision model through the participant's own key, not a
separate OCR service. `vision_ocr()` is that worked example, for an OpenAI key or
a Claude key. One page of the skewed 2019 scan, measured with `gpt-4.1-mini` at
high detail, cost about $0.0016 and returned a clean transcription.

The course models count images differently. By OpenAI's published image-token
rules, the same page is about 37,000 input tokens on `gpt-4o-mini`, so expect
roughly $0.006 a page, several times the figure above. On `claude-haiku-5-5` it
is under a tenth of a cent. Either way it runs only on pages that need it.

It runs only as a fallback, after pypdf finds no text layer, and everything it
produces carries `confidence 0.7` and a `review_reason`. A transcription is
evidence that a human should check, not a source of truth.

## Why it no longer calls pdftotext

The earlier version of this parser shelled out to `pdftotext`. That binary is
poppler. It is on no lockfile, it is absent from a stock macOS or Windows
machine, and the call was wrapped in a bare `except` that returned an empty
string. So on a machine without poppler, every text-layer PDF looked
unparseable and routed to a paid OCR call, or was queued as a failure.

`pypdf` is in the issued lockfile and reads both text PDFs. Measured against
each other on the same two files:

    table-sla-matrix.pdf                  pypdf 493 chars   pdftotext 534
    two-column-compensation-notice.pdf    pypdf 824 chars   pdftotext 807
    scan-returns-addendum-2019.pdf        pypdf   0 chars   pdftotext   0

pdftotext is marginally better on one and worse on the other, and both agree
the scan has no text layer, which is the decision that matters. Not worth an
undeclared system dependency.
