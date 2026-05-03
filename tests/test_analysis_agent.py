"""Tests for AnalysisAgent."""

import pytest

from agents.analysis_agent import AnalysisAgent, AnalysisConfig, FinancialIndicators


class TestRiskAssessment:
    def setup_method(self):
        self.agent = AnalysisAgent()

    def test_high_risk(self):
        indicators = FinancialIndicators(
            net_asset_per_share=0.18,
            impairment_loss=5.0,
            dividend_per_share=0.0,
        )
        sentiment = {"bullish": 3, "bearish": 15, "neutral": 5}
        cross_val = {
            "low_asset_bearish": True,
            "no_dividend_bearish": True,
            "high_impairment_flag": True,
            "divergence_signal": False,
        }
        risk = self.agent._assess_risk(indicators, 0.6, cross_val)
        assert risk == "HIGH"

    def test_low_risk(self):
        indicators = FinancialIndicators(
            net_asset_per_share=5.0,
            impairment_loss=0.0,
            dividend_per_share=0.5,
        )
        sentiment = {"bullish": 20, "bearish": 3, "neutral": 5}
        cross_val = {
            "low_asset_bearish": False,
            "no_dividend_bearish": False,
            "high_impairment_flag": False,
            "divergence_signal": False,
        }
        risk = self.agent._assess_risk(indicators, 0.1, cross_val)
        assert risk == "LOW"


class TestCrossValidation:
    def setup_method(self):
        self.agent = AnalysisAgent()

    def test_low_asset_bearish_alignment(self):
        indicators = FinancialIndicators(
            net_asset_per_share=0.18,
            dividend_per_share=0.0,
        )
        sentiment = {"bullish": 3, "bearish": 15, "neutral": 5}
        result = self.agent._cross_validate(indicators, sentiment, {})
        assert result["low_asset_bearish"] is True

    def test_divergence_signal(self):
        indicators = FinancialIndicators(
            net_asset_per_share=0.18,
            impairment_loss=5.0,
        )
        # Bad fundamentals but bullish sentiment → divergence
        sentiment = {"bullish": 20, "bearish": 3, "neutral": 5}
        result = self.agent._cross_validate(indicators, sentiment, {})
        assert result["divergence_signal"] is True


class TestDivergenceScore:
    def setup_method(self):
        self.agent = AnalysisAgent()

    def test_aligned_signals(self):
        indicators = FinancialIndicators(
            net_asset_per_share=5.0,
            impairment_loss=0.0,
        )
        sentiment = {"bullish": 20, "bearish": 3, "neutral": 5}
        score = self.agent._compute_divergence(indicators, sentiment)
        assert score < 0.3  # Low divergence

    def test_divergent_signals(self):
        indicators = FinancialIndicators(
            net_asset_per_share=0.18,
            impairment_loss=5.0,
        )
        sentiment = {"bullish": 20, "bearish": 3, "neutral": 5}
        score = self.agent._compute_divergence(indicators, sentiment)
        assert score > 0.3  # High divergence
