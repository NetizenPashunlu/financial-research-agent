"""
FinancialPDFParser - Extract structured financial data from annual report PDFs.

Supports:
  - Table extraction from financial statements
  - Key metric identification via regex patterns
  - Multi-page processing with page-range control
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ParsedFinancials:
    """Container for parsed financial data from a PDF."""
    net_asset_per_share: float | None = None
    impairment_loss: float | None = None
    dividend_per_share: float | None = None
    revenue: float | None = None
    net_profit: float | None = None
    debt_ratio: float | None = None
    operating_cashflow: float | None = None
    raw_tables: list[dict] = None

    def __post_init__(self):
        if self.raw_tables is None:
            self.raw_tables = []


# ---------------------------------------------------------------------------
# Regex patterns for financial metric extraction
# ---------------------------------------------------------------------------
METRIC_PATTERNS = {
    "net_asset_per_share": [
        r"每股净资[产本][^\d]*?(\d+\.?\d*)\s*元",
        r"归属于母公司所有者权益.*?每股.*?(\d+\.?\d*)",
    ],
    "impairment_loss": [
        r"资产减值损失[^\d]*?(\d+\.?\d*)",
        r"减值准备[^\d]*?(\d+\.?\d*)\s*亿?元",
    ],
    "dividend_per_share": [
        r"每(?:10)?股派发现金红利(\d+\.?\d*)\s*元",
        r"每股股利.*?(\d+\.?\d*)",
    ],
    "revenue": [
        r"营业(?:总)?收入[^\d]*?(\d+\.?\d*)\s*亿?元",
    ],
    "net_profit": [
        r"归属于.*?净利润[^\d]*?(-?\d+\.?\d*)\s*亿?元",
        r"净利[润润][^\d]*?(-?\d+\.?\d*)",
    ],
    "debt_ratio": [
        r"资产负债率[^\d]*?(\d+\.?\d*)\s*%",
    ],
    "operating_cashflow": [
        r"经营活动.*?现金流量净额[^\d]*?(-?\d+\.?\d*)",
    ],
}


class FinancialPDFParser:
    """
    PDF parser for financial annual reports.

    Extraction strategy:
        1. Text extraction via pdfplumber
        2. Table detection and structured parsing
        3. Regex-based metric extraction with multi-pattern fallback
    """

    def __init__(self, max_pages: int = 200):
        self.max_pages = max_pages

    def parse_file(self, pdf_path: str) -> ParsedFinancials:
        """Parse a local PDF file."""
        try:
            import pdfplumber
        except ImportError:
            logger.warning("pdfplumber not installed, using fallback parser")
            return self._fallback_parse(pdf_path)

        result = ParsedFinancials()

        with pdfplumber.open(pdf_path) as pdf:
            for i, page in enumerate(pdf.pages[: self.max_pages]):
                text = page.extract_text() or ""
                self._extract_metrics(text, result)

                # Extract tables
                tables = page.extract_tables()
                for table in tables:
                    if table and len(table) > 1:
                        result.raw_tables.append({
                            "page": i + 1,
                            "headers": table[0],
                            "rows": table[1:],
                        })

        return result

    def parse_url(self, url: str) -> dict:
        """
        Parse a PDF from URL.
        Downloads to temp file first, then parses.
        """
        import tempfile
        import urllib.request

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            try:
                urllib.request.urlretrieve(url, tmp.name)
                result = self.parse_file(tmp.name)
                return {k: v for k, v in result.__dict__.items()
                        if k != "raw_tables" and v is not None}
            except Exception as e:
                logger.error(f"Failed to download/parse PDF from {url}: {e}")
                return {}
            finally:
                Path(tmp.name).unlink(missing_ok=True)

    def _extract_metrics(self, text: str, result: ParsedFinancials):
        """Extract all known metrics from a page of text."""
        for attr, patterns in METRIC_PATTERNS.items():
            if getattr(result, attr) is not None:
                continue  # Already found

            for pattern in patterns:
                m = re.search(pattern, text)
                if m:
                    try:
                        value = float(m.group(1))
                        setattr(result, attr, value)
                        logger.debug(f"Extracted {attr} = {value} from page")
                        break
                    except ValueError:
                        continue

    def _fallback_parse(self, pdf_path: str) -> ParsedFinancials:
        """Fallback parser using basic text extraction."""
        result = ParsedFinancials()
        try:
            # Try PyMuPDF as fallback
            import fitz
            doc = fitz.open(pdf_path)
            for i, page in enumerate(doc):
                if i >= self.max_pages:
                    break
                text = page.get_text()
                self._extract_metrics(text, result)
            doc.close()
        except ImportError:
            logger.error("No PDF parser available. Install pdfplumber or PyMuPDF.")
        return result
