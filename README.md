# Stylometry

The existing Joyce research pipeline remains available through the repository's existing scripts.

## Analyze Diary notes offline

Diary stores its database encrypted inside Android's private app storage, so the stylometry pipeline cannot read that database directly. Use Diary's **Select all text notes & export** button to create one `diary-text-export.ndjson` file with the text of all searchable notes.

The export is plaintext. Choose a folder on the phone itself, such as **Downloads**. Do not choose Google Drive or another cloud provider, and do not commit or upload the export. The local analysis below uses Python's standard library only; it makes no network calls and is not part of GitHub Actions.

From Termux, once the stylometry repository and export are already on the phone:

```sh
cd ~/stylometry-
python diary_stylometry.py ~/storage/downloads/diary-text-export.ndjson --output ~/storage/downloads/diary-analysis
```

On first use, grant Termux shared-storage access with `termux-setup-storage`. If notes are stored as individual JSON, HTML, TXT or Markdown files instead, pass their folder path; a ZIP archive is also supported.

The output contains note-level lexical/sentence indicators in `diary_note_metrics.csv` and corpus-level statistics in `diary_corpus_summary.json`. It excludes note text, titles, filenames, and word-frequency lists. This is a descriptive lexical baseline; the existing spaCy-based syntactic research workflow still targets Ulysses and must not be run on Diary exports in GitHub Actions.
