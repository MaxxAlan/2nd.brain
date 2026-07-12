"""Standalone indexing script — run via index-all.bat or directly."""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app.core.indexer import index_all


async def main():
    print()
    print("=" * 50)
    print("  2nd.brain — Index All Files (3-Tier Pipeline)")
    print("=" * 50)
    print()
    print("  T1: Metadata + Hash + Language Detection (instant)")
    print("  T2: Embedding via nomic-embed-text (fast)")
    print("  T3: AI Summary (only valuable files: README, docs, etc.)")
    print()

    result = await index_all()

    print()
    print("=" * 50)
    print(f"  Status: {result['status']}")
    print(f"  Files:  {result['done']}/{result['total']}")
    print(f"  Errors: {result['errors']}")
    print(f"  Time:   {result['elapsed']}s")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
