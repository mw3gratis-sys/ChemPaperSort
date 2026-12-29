# ChemPaperSort

Index one folder of scientific PDFs and copy each distinct file once. Originals stay in place.

## Quick start

Install Python 3.10+ and run these commands from the extracted project directory. On Windows you can replace python with py. On macOS or Linux use python3 if needed.

```sh
python -m pip install -r requirements.txt
python chempapersort.py "papers" "organized" --offline
python -m unittest discover -s tests
```

Replace papers with your PDF folder. Choose a new output directory for each run. Subfolders are ignored. Without --offline the program sends candidate DOIs to Crossref for metadata lookup. PDF contents remain local.

A typical output name is Doe_2026_Example_paper.pdf. Offline mode uses Unknown_nd and the original stem. Check index.csv for every input, including duplicates. See examples/example_output.csv for synthetic data.

## Limitations

The first DOI detected on pages 1–2 may belong to a cited paper. Verify metadata before citing. No OCR. Missing data, damaged files and API failures produce fallback names. SHA-256 detects byte-identical copies only. Different files with matching names receive numeric suffixes. Copying needs free disk space. A filesystem error can leave partial output.

## Roadmap

Add DOI review and metadata caching. See CONTRIBUTING.md for testing instructions.
