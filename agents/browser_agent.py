"""
BrowserAgent - Automated market data collection via Playwright.

Scrapes stock forum posts, research report links, and sentiment indicators
from financial data sources (e.g. East Money Guba).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from playwright.async_api import async_playwright, Page, Browser

from utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class BrowserConfig:
    """Configuration for the browser agent."""
    headless: bool = True
    timeout: int = 30000          # ms
    request_delay: float = 1.5    # seconds between requests
    max_posts: int = 50           # max forum posts to collect
    user_agent_rotation: bool = True
    cookie_persist: bool = True
    cookie_path: str = ".browser_cookies.json"


# ---------------------------------------------------------------------------
# Selectors (CSS / XPath) — tuned for East Money Guba
# ---------------------------------------------------------------------------
SELECTORS = {
    "stock_name": "span.name",
    "post_list": "ul.listlist > li",
    "post_title": "a.title",
    "post_author": "span.author",
    "post_time": "span.time",
    "post_reads": "span.read",
    "report_list": "div.research-list > div.item",
    "report_title": "a.title",
    "report_date": "span.date",
}


class BrowserAgent:
    """
    Stage 1 Agent: Collects market data from financial websites.

    Responsibilities:
        - Session management (cookie persistence, UA rotation)
        - Anti-scraping adaptation (rate limiting, retry logic)
        - HTML → structured JSON ETL pipeline
    """

    def __init__(self, config: BrowserConfig | None = None):
        self.config = config or BrowserConfig()
        self._browser: Browser | None = None
        self._ua_pool = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
        ]
        self._ua_index = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def collect(self, stock_code: str) -> dict:
        """
        Main entry point: collect all available data for a stock.

        Returns:
            {
                "stock_code": str,
                "stock_name": str,
                "posts": [{"title", "author", "time", "reads", "sentiment_hint"}],
                "reports": [{"title", "date", "url"}],
                "sentiment_summary": {"bullish": int, "bearish": int, "neutral": int},
            }
        """
        import asyncio
        return asyncio.run(self._collect_async(stock_code))

    async def _collect_async(self, stock_code: str) -> dict:
        async with async_playwright() as pw:
            self._browser = await pw.chromium.launch(
                headless=self.config.headless,
            )
            context = await self._create_context()
            page = await context.new_page()

            # Navigate to stock forum
            url = f"http://guba.eastmoney.com/list,{stock_code}.html"
            logger.info(f"Navigating to {url}")
            await page.goto(url, timeout=self.config.timeout)
            await page.wait_for_load_state("networkidle")

            # Extract data
            stock_name = await self._extract_stock_name(page)
            posts = await self._extract_posts(page)
            reports = await self._extract_reports(page)

            # Compute sentiment
            sentiment = self._compute_sentiment(posts)

            await context.close()
            await self._browser.close()

            return {
                "stock_code": stock_code,
                "stock_name": stock_name,
                "posts": posts[: self.config.max_posts],
                "reports": reports,
                "sentiment_summary": sentiment,
            }

    # ------------------------------------------------------------------
    # Data Extraction
    # ------------------------------------------------------------------

    async def _extract_stock_name(self, page: Page) -> str:
        el = await page.query_selector(SELECTORS["stock_name"])
        return (await el.inner_text()).strip() if el else "Unknown"

    async def _extract_posts(self, page: Page) -> list[dict]:
        items = await page.query_selector_all(SELECTORS["post_list"])
        posts = []
        for item in items[: self.config.max_posts]:
            title_el = await item.query_selector(SELECTORS["post_title"])
            author_el = await item.query_selector(SELECTORS["post_author"])
            time_el = await item.query_selector(SELECTORS["post_time"])
            reads_el = await item.query_selector(SELECTORS["post_reads"])

            title = (await title_el.inner_text()).strip() if title_el else ""
            author = (await author_el.inner_text()).strip() if author_el else ""
            time_str = (await time_el.inner_text()).strip() if time_el else ""
            reads = (await reads_el.inner_text()).strip() if reads_el else "0"

            posts.append({
                "title": title,
                "author": author,
                "time": time_str,
                "reads": int(re.sub(r"\D", "", reads) or "0"),
                "sentiment_hint": self._hint_sentiment(title),
            })

            # Rate limiting
            import asyncio
            await asyncio.sleep(self.config.request_delay)

        return posts

    async def _extract_reports(self, page: Page) -> list[dict]:
        items = await page.query_selector_all(SELECTORS["report_list"])
        reports = []
        for item in items:
            title_el = await item.query_selector(SELECTORS["report_title"])
            date_el = await item.query_selector(SELECTORS["report_date"])
            if title_el:
                title = (await title_el.inner_text()).strip()
                url = await title_el.get_attribute("href")
                date = (await date_el.inner_text()).strip() if date_el else ""
                reports.append({"title": title, "date": date, "url": url or ""})
        return reports

    # ------------------------------------------------------------------
    # Sentiment Analysis (rule-based, lightweight)
    # ------------------------------------------------------------------

    BULLISH_KEYWORDS = {"利好", "上涨", "突破", "反弹", "抄底", "加仓", "牛", "涨"}
    BEARISH_KEYWORDS = {"利空", "下跌", "破位", "套牢", "割肉", "减仓", "熊", "跌"}

    def _hint_sentiment(self, text: str) -> str:
        bullish_hits = sum(1 for kw in self.BULLISH_KEYWORDS if kw in text)
        bearish_hits = sum(1 for kw in self.BEARISH_KEYWORDS if kw in text)
        if bullish_hits > bearish_hits:
            return "bullish"
        elif bearish_hits > bullish_hits:
            return "bearish"
        return "neutral"

    def _compute_sentiment(self, posts: list[dict]) -> dict:
        counts = {"bullish": 0, "bearish": 0, "neutral": 0}
        for p in posts:
            s = p.get("sentiment_hint", "neutral")
            counts[s] = counts.get(s, 0) + 1
        return counts

    # ------------------------------------------------------------------
    # Session Management
    # ------------------------------------------------------------------

    async def _create_context(self):
        ua = self._next_ua()
        context = await self._browser.new_context(user_agent=ua)

        # Restore cookies if available
        if self.config.cookie_persist:
            try:
                with open(self.config.cookie_path) as f:
                    cookies = json.load(f)
                await context.add_cookies(cookies)
                logger.info(f"Restored {len(cookies)} cookies")
            except (FileNotFoundError, json.JSONDecodeError):
                pass

        return context

    def _next_ua(self) -> str:
        if not self.config.user_agent_rotation:
            return self._ua_pool[0]
        ua = self._ua_pool[self._ua_index % len(self._ua_pool)]
        self._ua_index += 1
        return ua
