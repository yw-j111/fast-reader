# Reading from a terminal or agent

Use the interpreter from [installation](../README.md). These examples assume the repository root and a POSIX shell. In PowerShell replace `"$py"` with `& $py`.

```sh
py=.fr-venv/bin/python
"$py" scripts/read.py report.pdf --inspect --records 12
"$py" scripts/read.py report.pdf --pages 3-6,9 --find "queue" --context 80 --no-cache
"$py" scripts/read.py report.pdf --pages 4 --ocr all --mode fine
"$py" scripts/read.py receipt.jpg --mode photo --rotate 90 --crop 0,20,100,70
"$py" scripts/read.py notes.docx --media 1,3 --no-cache
"$py" scripts/read.py sales.xlsx --outline
"$py" scripts/read.py deck.pptx --pages 2-4 --stats --profile
```

## Output contract

Read stdout one JSON object per line. On a successful text match, a result looks like this for a file containing just the word queue.

```json
{"file":"example.txt","unit":1,"offset":0,"text":"queue","method":"text"}
```

- The final object reports `returned`, `chars_scanned`, `errors`, `truncated`, `next_offset`, `cache_hits`, `cache_warning`, `review_units` and timing. Check errors even when results exist. Exit codes are 0 for success, 1 for file errors and 2 for invalid arguments.
- A result offset is local to its unit. To continue, pass the **summary** next_offset to `--offset` with the same files, order, filters and limits. The reader replays earlier units. A full final batch can require one empty follow-up. The default 6,000 characters and 60 records exclude metadata, errors and the summary.
- Search is literal, case-insensitive and local to each unit. Overlapping contexts merge. The default radius is at most 180 characters per side and shrinks for small limits. An explicit radius survives pagination, so the match itself may appear in a later batch. To read the source beyond a snippet, remove the search filter and reset the offset.
- PDF pages, slide selections, image frames and Office media numbers start at 1. Embedded image numbers follow ZIP order across the whole document. An image may occur on multiple pages. Crop coordinates are percentages (left, top, right, bottom). Rotation applies to OCR. Use `--ocr off` for PDF text alone.
- Previews do not OCR. Statistics process selected units before search and count whitespace. JSON and CSV are read as lines. Word headers, comments, nested shapes, formulas, handwriting and layout may be incomplete. Review low-confidence OCR against the source.

## Processing path

The CLI selects units, checks the local cache for eligible extractions and reads native text first. OCR loads lazily. Images are prepared in memory and tiles are combined in reading order. Search and output limits apply after extraction. File hashing, Office parsing and offset replay may still read an entire file. The process exits after each invocation.
