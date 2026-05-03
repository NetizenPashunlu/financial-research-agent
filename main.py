"""
Financial Research Agent - Multi-Agent Orchestration Engine

A multi-agent system for automated financial research:
  1. BrowserAgent  - scrapes stock forum data via Playwright
  2. AnalysisAgent - long-chain reasoning over financial data + sentiment
  3. ReportAgent   - generates structured research reports
"""

from agents.browser_agent import BrowserAgent
from agents.analysis_agent import AnalysisAgent
from agents.report_agent import ReportAgent
from config.settings import PipelineConfig
from utils.logger import get_logger

logger = get_logger(__name__)


class ResearchOrchestrator:
    """Orchestrates the multi-agent financial research pipeline."""

    def __init__(self, config: PipelineConfig | None = None):
        self.config = config or PipelineConfig()
        self.browser_agent = BrowserAgent(self.config.browser)
        self.analysis_agent = AnalysisAgent(self.config.analysis)
        self.report_agent = ReportAgent(self.config.report)

    def run(self, stock_code: str) -> dict:
        """
        Execute the full research pipeline for a given stock.

        Pipeline flow:
            stock_code -> BrowserAgent -> raw_data (JSON)
                        -> AnalysisAgent -> analysis_result (dict)
                        -> ReportAgent -> report (markdown + docx)

        Args:
            stock_code: A-share stock code, e.g. "400236"

        Returns:
            dict with keys: stock_code, raw_data, analysis, report_path
        """
        logger.info(f"Starting research pipeline for {stock_code}")

        # Stage 1: Data Collection
        logger.info("[Stage 1/3] BrowserAgent - Collecting market data...")
        raw_data = self.browser_agent.collect(stock_code)
        logger.info(f"Collected {len(raw_data.get('posts', []))} forum posts, "
                     f"{len(raw_data.get('reports', []))} research report links")

        # Stage 2: Analysis & Reasoning
        logger.info("[Stage 2/3] AnalysisAgent - Running long-chain reasoning...")
        analysis = self.analysis_agent.analyze(raw_data)
        logger.info(f"Risk level: {analysis['risk_level']}, "
                     f"Key findings: {len(analysis['key_findings'])}")

        # Stage 3: Report Generation
        logger.info("[Stage 3/3] ReportAgent - Generating research report...")
        report_path = self.report_agent.generate(
            stock_code=stock_code,
            analysis=analysis,
            raw_data=raw_data,
        )
        logger.info(f"Report generated: {report_path}")

        return {
            "stock_code": stock_code,
            "raw_data": raw_data,
            "analysis": analysis,
            "report_path": report_path,
        }


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Financial Research Agent - Automated stock research pipeline"
    )
    parser.add_argument("stock_code", help="A-share stock code, e.g. 400236")
    parser.add_argument("--config", default=None, help="Path to config YAML")
    parser.add_argument("--output-dir", default="./output", help="Report output directory")
    args = parser.parse_args()

    config = PipelineConfig.from_yaml(args.config) if args.config else PipelineConfig()
    config.report.output_dir = args.output_dir

    orchestrator = ResearchOrchestrator(config)
    result = orchestrator.run(args.stock_code)

    print(f"\n{'='*60}")
    print(f"Research Complete: {result['stock_code']}")
    print(f"Risk Level: {result['analysis']['risk_level']}")
    print(f"Report: {result['report_path']}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
