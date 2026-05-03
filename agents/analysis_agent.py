"""
AnalysisAgent - Long-chain reasoning over financial data.

Pipeline:
  1. PDF Parser   → extract financial indicators from annual reports
  2. Cross-Validator → compare financials vs. market sentiment
  3. Risk Engine  → synthesize risk level & key findings
"""

from __future__ import annotations

from dataclasses import dataclass, field

from parsers.pdf_parser import FinancialPDFParser
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class AnalysisConfig:
    """Configuration for the analysis agent."""
    risk_threshold_high: float = 0.7
    risk_threshold_medium: float = 0.4
    sentiment_divergence_threshold: float = 0.3
    pdf_max_pages: int = 200


@dataclass
class FinancialIndicators:
    """Key financial metrics extracted from annual reports."""
    net_asset_per_share: float | None = None
    impairment_loss: float | None = None
    dividend_per_share: float | None = None
    revenue: float | None = None
    net_profit: float | None = None
    debt_ratio: float | None = None
    operating_cashflow: float | None = None
    extra_fields: dict = field(default_factory=dict)


class AnalysisAgent:
    """
    Stage 2 Agent: Long-chain reasoning over financial data.

    Executes multi-round analysis:
        Round 1: Extract financial indicators from PDF annual reports
        Round 2: Cross-validate financials with market sentiment data
        Round 3: Generate risk assessment and key findings list
    """

    def __init__(self, config: AnalysisConfig | None = None):
        self.config = config or AnalysisConfig()
        self.pdf_parser = FinancialPDFParser(
            max_pages=self.config.pdf_max_pages
        )

    def analyze(self, raw_data: dict) -> dict:
        """
        Run the full analysis pipeline.

        Args:
            raw_data: Output from BrowserAgent.collect()

        Returns:
            {
                "stock_code": str,
                "financial_indicators": FinancialIndicators dict,
                "sentiment": {"bullish": int, "bearish": int, "neutral": int},
                "divergence_score": float,       # 0-1, higher = more divergence
                "risk_level": "HIGH"|"MEDIUM"|"LOW",
                "key_findings": [str],
                "cross_validation": {str: bool},  # financial vs sentiment checks
            }
        """
        stock_code = raw_data["stock_code"]
        logger.info(f"[Round 1] Extracting financial indicators for {stock_code}")

        # Round 1: PDF Parsing → financial indicators
        indicators = self._extract_indicators(raw_data)
        logger.info(f"Extracted indicators: net_asset={indicators.net_asset_per_share}, "
                     f"impairment={indicators.impairment_loss}")

        # Round 2: Cross-validation
        logger.info(f"[Round 2] Cross-validating financials vs sentiment")
        sentiment = raw_data.get("sentiment_summary", {})
        cross_validation = self._cross_validate(indicators, sentiment, raw_data)
        divergence_score = self._compute_divergence(indicators, sentiment)

        # Round 3: Risk assessment
        logger.info(f"[Round 3] Generating risk assessment")
        risk_level = self._assess_risk(indicators, divergence_score, cross_validation)
        key_findings = self._generate_findings(indicators, sentiment, cross_validation)

        return {
            "stock_code": stock_code,
            "financial_indicators": {
                "net_asset_per_share": indicators.net_asset_per_share,
                "impairment_loss": indicators.impairment_loss,
                "dividend_per_share": indicators.dividend_per_share,
                "revenue": indicators.revenue,
                "net_profit": indicators.net_profit,
                "debt_ratio": indicators.debt_ratio,
                "operating_cashflow": indicators.operating_cashflow,
                **indicators.extra_fields,
            },
            "sentiment": sentiment,
            "divergence_score": round(divergence_score, 3),
            "risk_level": risk_level,
            "key_findings": key_findings,
            "cross_validation": cross_validation,
        }

    # ------------------------------------------------------------------
    # Round 1: Financial Indicator Extraction
    # ------------------------------------------------------------------

    def _extract_indicators(self, raw_data: dict) -> FinancialIndicators:
        """
        Extract financial indicators from PDF annual reports.
        Falls back to heuristic extraction from forum post text if no PDF.
        """
        indicators = FinancialIndicators()

        # Try PDF parsing if report URLs are available
        report_urls = raw_data.get("reports", [])
        if report_urls:
            for report in report_urls[:3]:  # Limit to first 3 reports
                try:
                    parsed = self.pdf_parser.parse_url(report["url"])
                    indicators = self._merge_indicators(indicators, parsed)
                except Exception as e:
                    logger.warning(f"Failed to parse report {report['title']}: {e}")

        # Fallback: heuristic extraction from post titles
        if indicators.net_asset_per_share is None:
            indicators = self._heuristic_extract(raw_data, indicators)

        return indicators

    def _heuristic_extract(self, raw_data: dict, indicators: FinancialIndicators) -> FinancialIndicators:
        """Extract financial hints from forum post text using regex patterns."""
        import re

        all_text = " ".join(p["title"] for p in raw_data.get("posts", []))

        # Pattern: net asset per share
        m = re.search(r"每股净资[产本][约]?(\d+\.?\d*)", all_text)
        if m:
            indicators.net_asset_per_share = float(m.group(1))

        # Pattern: impairment loss
        m = re.search(r"减值[损失]?(\d+\.?\d*)亿?", all_text)
        if m:
            indicators.impairment_loss = float(m.group(1))

        # Pattern: dividend
        m = re.search(r"分红|派息|每(?:10)?股派(\d+\.?\d*)", all_text)
        if m:
            indicators.dividend_per_share = float(m.group(1))
        elif "不分红" in all_text or "无分红" in all_text:
            indicators.dividend_per_share = 0.0

        return indicators

    def _merge_indicators(self, base: FinancialIndicators, new: dict) -> FinancialIndicators:
        """Merge parsed indicators, preferring non-None values."""
        for key, value in new.items():
            if value is not None and hasattr(base, key):
                setattr(base, key, value)
            elif key not in FinancialIndicators.__dataclass_fields__:
                base.extra_fields[key] = value
        return base

    # ------------------------------------------------------------------
    # Round 2: Cross-Validation
    # ------------------------------------------------------------------

    def _cross_validate(self, indicators: FinancialIndicators,
                        sentiment: dict, raw_data: dict) -> dict:
        """
        Compare financial fundamentals against market sentiment.

        Checks:
          - low_asset_bearish: net asset < 1 AND bearish > bullish
          - no_dividend_bearish: dividend == 0 AND bearish > bullish
          - high_impairment_flag: impairment > 0 AND any bearish signal
          - divergence: financials bad but sentiment bullish (or vice versa)
        """
        checks = {}
        bullish = sentiment.get("bullish", 0)
        bearish = sentiment.get("bearish", 0)

        # Check 1: Low net asset + bearish alignment
        if indicators.net_asset_per_share is not None:
            checks["low_asset_bearish"] = (
                indicators.net_asset_per_share < 1.0 and bearish > bullish
            )

        # Check 2: No dividend + bearish
        if indicators.dividend_per_share is not None:
            checks["no_dividend_bearish"] = (
                indicators.dividend_per_share == 0 and bearish > bullish
            )

        # Check 3: High impairment
        if indicators.impairment_loss is not None:
            checks["high_impairment_flag"] = indicators.impairment_loss > 0

        # Check 4: Divergence signal
        financial_bad = (
            (indicators.net_asset_per_share is not None and indicators.net_asset_per_share < 1)
            or (indicators.impairment_loss is not None and indicators.impairment_loss > 0)
        )
        checks["divergence_signal"] = (
            (financial_bad and bullish > bearish)
            or (not financial_bad and bearish > bullish)
        )

        return checks

    def _compute_divergence(self, indicators: FinancialIndicators,
                            sentiment: dict) -> float:
        """
        Compute a 0-1 divergence score between fundamentals and sentiment.
        Higher = more divergent = more uncertainty/risk.
        """
        bullish = sentiment.get("bullish", 0)
        bearish = sentiment.get("bearish", 0)
        total = bullish + bearish + sentiment.get("neutral", 0)
        if total == 0:
            return 0.0

        sentiment_ratio = (bullish - bearish) / total  # -1 to 1

        # Fundamental signal: positive if net_asset > 1 and no impairment
        fund_signal = 0.0
        if indicators.net_asset_per_share is not None:
            fund_signal += 1.0 if indicators.net_asset_per_share > 1.0 else -1.0
        if indicators.impairment_loss is not None:
            fund_signal -= 1.0 if indicators.impairment_loss > 0 else 0.0

        # Divergence = distance between normalized signals
        fund_norm = max(-1, min(1, fund_signal / 2))
        return abs(sentiment_ratio - fund_norm) / 2  # normalize to 0-1

    # ------------------------------------------------------------------
    # Round 3: Risk Assessment
    # ------------------------------------------------------------------

    def _assess_risk(self, indicators: FinancialIndicators,
                     divergence: float, cross_validation: dict) -> str:
        """Classify risk as HIGH / MEDIUM / LOW based on all signals."""
        risk_score = 0.0

        # Fundamental risk factors
        if indicators.net_asset_per_share is not None:
            if indicators.net_asset_per_share < 0.5:
                risk_score += 0.3
            elif indicators.net_asset_per_share < 1.0:
                risk_score += 0.15

        if indicators.impairment_loss is not None and indicators.impairment_loss > 0:
            risk_score += 0.2

        if indicators.dividend_per_share is not None and indicators.dividend_per_share == 0:
            risk_score += 0.1

        # Cross-validation signals
        if cross_validation.get("divergence_signal"):
            risk_score += 0.15

        if cross_validation.get("low_asset_bearish"):
            risk_score += 0.1

        # Divergence contribution
        risk_score += divergence * 0.15

        if risk_score >= self.config.risk_threshold_high:
            return "HIGH"
        elif risk_score >= self.config.risk_threshold_medium:
            return "MEDIUM"
        return "LOW"

    def _generate_findings(self, indicators: FinancialIndicators,
                           sentiment: dict, cross_validation: dict) -> list[str]:
        """Generate human-readable key findings."""
        findings = []

        if indicators.net_asset_per_share is not None:
            if indicators.net_asset_per_share < 1.0:
                findings.append(
                    f"每股净资产仅 {indicators.net_asset_per_share:.2f} 元，低于面值，"
                    f"存在退市风险"
                )

        if indicators.impairment_loss is not None and indicators.impairment_loss > 0:
            findings.append(
                f"报告期减值损失 {indicators.impairment_loss_loss:.2f} 亿元，"
                f"侵蚀所有者权益"
            )

        if indicators.dividend_per_share is not None and indicators.dividend_per_share == 0:
            findings.append("报告期无分红派息，股东回报缺失")

        bullish = sentiment.get("bullish", 0)
        bearish = sentiment.get("bearish", 0)
        if bullish > 0 or bearish > 0:
            ratio = bullish / (bullish + bearish) if (bullish + bearish) > 0 else 0
            findings.append(
                f"市场情绪多空分歧：看多 {bullish} 条 vs 看空 {bearish} 条 "
                f"(看多占比 {ratio:.0%})"
            )

        if cross_validation.get("divergence_signal"):
            findings.append("基本面与市场情绪出现背离，需关注预期差风险")

        return findings
