"""
knowledge/download.py

Downloads public NASA documents into knowledge/docs/ when the folder has no PDF,
so that a fresh deployment has something to search. PDFs added by hand are kept
and nothing is downloaded.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path
from typing import List

from knowledge.ingestion import DOCS_DIR

NASA_DOCUMENTS = {
    "NASA-HRP-Integrated-Research-Plan-2015.pdf":
        "https://www.nasa.gov/wp-content/uploads/2015/06/human_research_program_integrated_research_plan.pdf",
    "NASA-Evidence-Report-Behavioral-Conditions-2016.pdf":
        "https://ntrs.nasa.gov/api/citations/20160004365/downloads/20160004365.pdf",
}


def ensure_documents(docs_dir: Path = DOCS_DIR) -> List[str]:
    """Return the names of the PDFs available, downloading them if there are none."""
    docs_dir.mkdir(parents=True, exist_ok=True)

    if not any(docs_dir.glob("*.pdf")):
        for name, url in NASA_DOCUMENTS.items():
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(request, timeout=60) as reply:
                    content = reply.read()
                if not content.startswith(b"%PDF"):
                    raise ValueError("the reply is not a PDF")
                (docs_dir / name).write_bytes(content)
                print(f"[download] {name}: {len(content)} bytes", flush=True)
            except Exception as error:  # one missing document must not stop the app
                print(f"[download] {name} failed: {error}", flush=True)

    return sorted(path.name for path in docs_dir.glob("*.pdf"))
