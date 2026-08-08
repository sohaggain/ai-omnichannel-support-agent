#!/usr/bin/env python
"""
Seed the RAG knowledge base with the sample FAQ documents in data/sample_kb/.

Usage:
    python scripts/seed_kb.py
    python scripts/seed_kb.py --dir data/sample_kb --category faq
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.rag.ingest import ingest_directory  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the vector store knowledge base.")
    parser.add_argument("--dir", default="data/sample_kb", help="Directory of .md/.txt files to ingest.")
    parser.add_argument("--category", default="faq", help="Category label stored in chunk metadata.")
    args = parser.parse_args()

    total = ingest_directory(args.dir, category=args.category)
    print(f"Ingested {total} chunks from {args.dir} (category={args.category}).")


if __name__ == "__main__":
    main()
