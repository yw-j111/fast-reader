# A reproducible search benchmark

Windows x64, CPython 3.12.14, Fast Reader 0.1.0. One local run with a synthetic 34-page English PDF, 20 lines per page. The query `ring buffer` occurs five times. Each match gets 80 characters of context on either side.

| Operation | Body characters | JSONL tokens | Wall time | Peak working set | Cached pages |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full text, cache off | 47,100 | 12,989 | 344 ms | 56.2 MB | 0 |
| Search, empty cache | 855 | 505 | 471 ms | 57.0 MB | 0 |
| Same search, warm cache | 855 | 505 | 326 ms | 54.0 MB | 34 |

The search returned 96.1% fewer output tokens on this fixture. The first search took longer than full extraction. All three runs visited the full document. Timings include subprocess startup. Counts include the final JSON status and can vary slightly with timing fields. They exclude prompts, tool wrappers and model responses. Results depend on match density, document type and tokenizer.

Run `tests/benchmark.py` with the project Python for an offline measurement. For token counts install `tiktoken==0.14.0` in a test environment and add `--tokens`. The first use of `o200k_base` downloads its vocabulary. The benchmark generates temporary data and uses a fresh cache. No private documents are required.
