"""
ReportAgent - Generates structured research reports from analysis results.

Supports Markdown and DOCX output formats.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class ReportConfig:
    """Configuration for report generation."""
    output_dir: str = "./output"
    format: str = "markdown"  # "markdown" | "docx"
    template_dir: str = "./report/templates"


# Report schema definition
REPORT_SCHEMA = {
    "sections": [
        "company_overview",
        "financial_highlights",
        "market_sentiment",
        "risk_assessment",
    ],
    "required_fields": ["stock_code", "risk_level", "key_findings"],
}


class ReportAgent:
    """
    Stage 3 Agent: Generates structured research reports.

    Injects analysis results into a predefined template,
    producing Markdown and/or DOCX formatted reports.
    """

    def __init__(self, config: ReportConfig | None = None):
        self.config = config or ReportConfig()
        self.schema = REPORT_SCHEMA

    def generate(self, stock_code: str, analysis: dict,
                 raw_data: dict) -> str:
        """
        Generate a research report.

        Args:
            stock_code: Stock ticker
            analysis: Output from AnalysisAgent.analyze()
            raw_data: Output from BrowserAgent.collect()

        Returns:
            Path to the generated report file.
        """
        Path(self.config.output_dir).mkdir(parents=True, exist_ok=True)

        stock_name = raw_data.get("stock_name", "Unknown")
        indicators = analysis.get("financial_indicators", {})
        sentiment = analysis.get("sentiment", {})
        risk_level = analysis.get("risk_level", "N/A")
        key_findings = analysis.get("key_findings", [])
        cross_validation = analysis.get("cross_validation", {})
        divergence = analysis.get("divergence_score", 0)

        # Build report content
        content = self._build_markdown(
            stock_code=stock_code,
            stock_name=stock_name,
            indicators=indicators,
            sentiment=sentiment,
            risk_level=risk_level,
            key_findings=key_findings,
            cross_validation=cross_validation,
            divergence=divergence,
        )

        # Write markdown
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{stock_code}_research_{timestamp}.md"
        filepath = os.path.join(self.config.output_dir, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info(f"Report written to {filepath}")

        # Optionally generate DOCX
        if self.config.format in ("docx", "both"):
            docx_path = self._generate_docx(content, stock_code, timestamp)
            logger.info(f"DOCX report written to {docx_path}")
            return docx_path

        return filepath

    def _build_markdown(self, **ctx) -> str:
        """Build the markdown report from analysis context."""
        stock_code = ctx["stock_code"]
        stock_name = ctx["stock_name"]
        indicators = ctx["indicators"]
        sentiment = ctx["sentiment"]
        risk_level = ctx["risk_level"]
        key_findings = ctx["key_findings"]
        cross_validation = ctx["cross_validation"]
        divergence = ctx["divergence"]

        lines = [
            f"# {stock_name}（{stock_code}）深度研究报告",
            f"\n> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
            f"> 风险等级：**{risk_level}**",
            "",
            "---",
            "",
            "## 一、公司概况",
            "",
            f"- 股票代码：{stock_code}",
            f"- 股票名称：{stock_name}",
            "",
            "## 二、年报要点",
            "",
            "| 指标 | 数值 |",
            "|------|------|",
        ]

        for label, key in [
            ("每股净资产", "net_asset_per_share"),
            ("减值损失（亿元）", "impairment_loss"),
            ("每股分红", "dividend_per_share"),
            ("营业收入（亿元）", "revenue"),
            ("净利润（亿元）", "net_profit"),
            ("资产负债率", "debt_ratio"),
            ("经营性现金流（亿元）", "operating_cashflow"),
        ]:
            val = indicators.get(key)
            lines.append(f"| {label} | {val if val is not None else 'N/A'} |")

        lines.extend([
            "",
            "## 三、市场情绪",
            "",
            f"- 看多帖子：{sentiment.get('bullish', 0)} 条",
            f"- 看空帖子：{sentiment.get('bearish', 0)} 条",
            f"- 中性帖子：{sentiment.get('neutral', 0)} 条",
            f"- 多空背离度：{divergence:.1%}",
            "",
            "## 四、风险评估",
            "",
        ])

        # Cross-validation results
        for check, result in cross_validation.items():
            icon = "⚠️" if result else "✅"
            lines.append(f"- {icon} {check}: {'触发' if result else '未触发'}")

        lines.extend(["", "### 关键发现", ""])
        for i, finding in enumerate(key_findings, 1):
            lines.append(f"{i}. {finding}")

        lines.extend([
            "",
            "---",
            f"\n*本报告由 Financial Research Agent 自动生成*",
        ])

        return "\n".join(lines)

    def _generate_docx(self, markdown_content: str,
                       stock_code: str, timestamp: str) -> str:
        """
        Convert markdown report to DOCX format.
        Requires python-docx package.
        """
        try:
            from docx import Document
            from docx.shared import Pt, Inches
        except ImportError:
            logger.warning("python-docx not installed, skipping DOCX generation")
            return markdown_content.replace(".md", ".docx")

        doc = Document()
        style = doc.styles["Normal"]
        style.font.name = "微软雅黑"
        style.font.size = Pt(11)

        # Parse markdown into DOCX paragraphs
        for line in markdown_content.split("\n"):
            if line.startswith("# "):
                doc.add_heading(line[2:], level=1)
            elif line.startswith("## "):
                doc.add_heading(line[3:], level=2)
            elif line.startswith("### "):
                doc.add_heading(line[4:], level=3)
            elif line.startswith("| ") and "---" not in line:
                # Simple table row handling
                cells = [c.strip() for c in line.split("|")[1:-1]]
                # (Simplified — full impl would track table state)
            elif line.strip():
                doc.add_paragraph(line)

        filename = f"{stock_code}_research_{timestamp}.docx"
        filepath = os.path.join(self.config.output_dir, filename)
        doc.save(filepath)
        return filepath
