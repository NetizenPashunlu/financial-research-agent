"""
Pipeline configuration with YAML support.

Config hierarchy:
  1. CLI arguments (highest priority)
  2. YAML config file
  3. Defaults from dataclass fields
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agents.browser_agent import BrowserConfig
from agents.analysis_agent import AnalysisConfig
from agents.report_agent import ReportConfig
from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class PipelineConfig:
    """Top-level pipeline configuration."""
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    report: ReportConfig = field(default_factory=ReportConfig)

    @classmethod
    def from_yaml(cls, path: str | None) -> PipelineConfig:
        """Load config from a YAML file, falling back to defaults."""
        if path is None:
            return cls()

        try:
            import yaml
        except ImportError:
            logger.warning("PyYAML not installed, using default config")
            return cls()

        config_path = Path(path)
        if not config_path.exists():
            logger.warning(f"Config file not found: {path}")
            return cls()

        with open(config_path) as f:
            raw = yaml.safe_load(f) or {}

        config = cls()

        # Merge browser config
        if "browser" in raw:
            for k, v in raw["browser"].items():
                if hasattr(config.browser, k):
                    setattr(config.browser, k, v)

        # Merge analysis config
        if "analysis" in raw:
            for k, v in raw["analysis"].items():
                if hasattr(config.analysis, k):
                    setattr(config.analysis, k, v)

        # Merge report config
        if "report" in raw:
            for k, v in raw["report"].items():
                if hasattr(config.report, k):
                    setattr(config.report, k, v)

        return config
