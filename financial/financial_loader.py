"""LangChain DocumentLoader for Eastmoney financial reports.

Wraps the existing ``fetch_financial_reports`` + ``clean_financial_reports``
pipeline so the crawled, cleaned snapshot is exposed as a LangChain ``Document``.
The Eastmoney source is a JSON API rather than an HTML page, so a custom
``BaseLoader`` is used instead of ``WebBaseLoader`` (which extracts HTML text and
would discard the structured cleaning).
"""

from __future__ import annotations

import json
from collections.abc import Iterator

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

from financial.eastmoney_financial import fetch_financial_reports
from financial.financial_cleaner import clean_financial_reports


class FinancialDocumentLoader(BaseLoader):
    """Load one cleaned financial-report snapshot as a single Document.

    ``page_content`` is the cleaned summary serialized as JSON; ``metadata``
    carries the stock code, module name, and source for downstream routing.
    """

    def __init__(self, stock_code: str, *, page_size: int = 5, timeout: int = 15) -> None:
        self.stock_code = stock_code
        self.page_size = page_size
        self.timeout = timeout

    def lazy_load(self) -> Iterator[Document]:
        raw = fetch_financial_reports(self.stock_code, page_size=self.page_size, timeout=self.timeout)
        cleaned = clean_financial_reports(raw)
        yield Document(
            page_content=json.dumps(cleaned, ensure_ascii=False),
            metadata={
                "stock_code": cleaned.get("stock_code") or self.stock_code,
                "module": "financial",
                "source": cleaned.get("source", "eastmoney"),
            },
        )


def load_financial_cleaned(stock_code: str, *, page_size: int = 5, timeout: int = 15) -> dict:
    """Convenience wrapper returning the cleaned dict produced by the loader."""
    documents = FinancialDocumentLoader(stock_code, page_size=page_size, timeout=timeout).load()
    if not documents:
        return {}
    return json.loads(documents[0].page_content)
