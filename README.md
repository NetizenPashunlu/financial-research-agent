# Financial Research Agent

基于多 Agent 协作的金融数据研究自动化系统。

## 架构

```
┌─────────────────┐     JSON      ┌──────────────────┐     dict      ┌────────────────┐
│  BrowserAgent   │──────────────▶│  AnalysisAgent   │──────────────▶│  ReportAgent   │
│  (数据采集层)    │               │  (分析推理层)     │               │  (报告生成层)   │
└─────────────────┘               └──────────────────┘               └────────────────┘
        │                                │                                   │
   Playwright                     PDF Parser +                      Markdown / DOCX
   CSS Selector                   Long-Chain Reasoning               Template Engine
   DOM → JSON ETL                 Cross-Validation                   Schema-Driven
```

**三阶段流水线：**

1. **BrowserAgent（数据采集层）**：基于 Playwright 驱动的浏览器自动化，自动导航至东方财富股吧等数据源，实现 CSS Selector 定位 + DOM 解析，将非结构化 HTML 转为结构化 JSON。包含会话管理（Cookie 持久化）、反爬策略适配（UA 轮换、请求频率控制）和基于规则的情绪关键词统计。

2. **AnalysisAgent（分析推理层）**：接收采集层 JSON 输出后执行多轮长链推理——PDF 解析模块提取年报财务指标，交叉验证模块将财务数据与股吧情绪做多维比对，风险评估模块综合输出风险等级与关键发现清单。

3. **ReportAgent（报告生成层）**：将分析结果注入预定义 schema，按「公司概况→年报要点→市场情绪→风险评估」结构化输出，支持 Markdown / DOCX 双格式。

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt
playwright install chromium

# 运行研究流水线
python main.py 400236

# 指定配置文件
python main.py 400236 --config config.yaml --output-dir ./reports
```

## 项目结构

```
financial-research-agent/
├── main.py                 # 入口：多 Agent 编排引擎
├── config.yaml             # 流水线配置
├── requirements.txt
├── agents/
│   ├── browser_agent.py    # Stage 1: Playwright 浏览器自动化
│   ├── analysis_agent.py   # Stage 2: 长链推理 + 交叉验证
│   └── report_agent.py     # Stage 3: 报告生成 (Markdown/DOCX)
├── parsers/
│   └── pdf_parser.py       # 年报 PDF 解析器
├── config/
│   └── settings.py         # 配置管理 (YAML + dataclass)
├── utils/
│   └── logger.py           # 结构化日志
└── tests/
    ├── test_browser_agent.py
    └── test_analysis_agent.py
```

## 技术栈

| 模块 | 技术 |
|------|------|
| 浏览器自动化 | Playwright (Python) |
| PDF 解析 | pdfplumber / PyMuPDF |
| 数据契约 | Python dataclass + JSON Schema |
| 报告输出 | python-docx + Markdown |
| 配置管理 | PyYAML + dataclass 层级合并 |

## 验证案例

以 **中银5（400236）** 为首个验证 case，端到端自动化完成从数据采集到研报输出：

- 净资产仅 0.18 元/股，低于面值
- 报告期无分红派息
- 多空分歧显著（看空帖数远超看多）
- 风险等级：**HIGH**

## License

MIT
