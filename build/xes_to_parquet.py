"""Turns a public `.xes` or `.xes.gz` event log into the `.parquet` the notebooks load (one read of a parquet is about 25 times
faster than parsing the XES). The rows are those of `xes_reader.read_xes`, so the notebook reads the same log either way.

    python build/xes_to_parquet.py DomesticDeclarations.xes.gz notebooks/data/DomesticDeclarations.parquet
"""
from __future__ import annotations

import argparse
import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks" / "lib"))
from xes_reader import read_xes  # noqa: E402


def xes_to_parquet(source, target) -> int:
    """Write the log of `source` to `target`; the number of events."""
    source = Path(source)
    if source.name.lower().endswith(".gz"):
        with gzip.open(source) as packed:
            log = read_xes(packed)
    else:
        log = read_xes(str(source))
    log.to_parquet(target, index=False)
    return len(log)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source")
    parser.add_argument("target")
    arguments = parser.parse_args()
    print(f"{xes_to_parquet(arguments.source, arguments.target):,} events written to {arguments.target}")
