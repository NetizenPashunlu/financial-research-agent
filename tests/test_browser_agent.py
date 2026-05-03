"""Tests for BrowserAgent."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from agents.browser_agent import BrowserAgent, BrowserConfig, SELECTORS


class TestBrowserConfig:
    def test_defaults(self):
        config = BrowserConfig()
        assert config.headless is True
        assert config.timeout == 30000
        assert config.max_posts == 50

    def test_custom(self):
        config = BrowserConfig(headless=False, max_posts=100)
        assert config.headless is False
        assert config.max_posts == 100


class TestSentimentHint:
    def setup_method(self):
        self.agent = BrowserAgent()

    def test_bullish_title(self):
        assert self.agent._hint_sentiment("利好消息！股价即将上涨") == "bullish"

    def test_bearish_title(self):
        assert self.agent._hint_sentiment("利空出尽，继续下跌破位") == "bearish"

    def test_neutral_title(self):
        assert self.agent._hint_sentiment("今日大盘走势分析") == "neutral"

    def test_mixed_title(self):
        # Equal bullish/bearish hits → neutral
        assert self.agent._hint_sentiment("利好利空交织") == "neutral"


class TestComputeSentiment:
    def setup_method(self):
        self.agent = BrowserAgent()

    def test_mixed_posts(self):
        posts = [
            {"sentiment_hint": "bullish"},
            {"sentiment_hint": "bullish"},
            {"sentiment_hint": "bearish"},
            {"sentiment_hint": "neutral"},
        ]
        result = self.agent._compute_sentiment(posts)
        assert result == {"bullish": 2, "bearish": 1, "neutral": 1}

    def test_empty_posts(self):
        result = self.agent._compute_sentiment([])
        assert result == {"bullish": 0, "bearish": 0, "neutral": 0}
