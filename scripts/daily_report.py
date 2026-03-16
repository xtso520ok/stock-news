#!/usr/bin/env python3
"""
每日A股市场分析报告生成器
使用 DeepSeek API 生成每日中国A股市场分析报告
"""

import os
import json
import datetime
import urllib.request
import urllib.error
import ssl

# --- 配置 ---
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"
REPORT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports")


def get_beijing_date():
    """获取北京时间日期"""
    utc_now = datetime.datetime.now(datetime.timezone.utc)
    beijing_tz = datetime.timezone(datetime.timedelta(hours=8))
    return utc_now.astimezone(beijing_tz).strftime("%Y-%m-%d")


def call_deepseek(prompt: str, max_tokens: int = 4096) -> str:
    """调用 DeepSeek API"""
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
    }
    payload = json.dumps({
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system",
                "content": (
                    "你是一位资深的中国A股市场分析师。请基于你的知识和最新市场动态，"
                    "提供专业、客观、有深度的市场分析。回答请使用中文。"
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.7,
    }).encode("utf-8")

    ctx = ssl.create_default_context()
    req = urllib.request.Request(DEEPSEEK_API_URL, data=payload, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=120, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"DeepSeek API error {e.code}: {body}") from e


def fetch_news_from_web(date_str: str) -> str:
    """从公开财经网站抓取当日新闻摘要"""
    urls = [
        "https://finance.eastmoney.com/",
        "https://stock.10jqka.com.cn/",
    ]
    summaries = []
    ctx = ssl.create_default_context()
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                html = resp.read().decode("utf-8", errors="replace")
                # 提取 <title> 作为来源确认
                import re
                title_m = re.search(r"<title>(.*?)</title>", html, re.DOTALL)
                if title_m:
                    summaries.append(f"来源: {title_m.group(1).strip()}")
                # 提取所有链接文本中包含关键词的新闻标题
                links = re.findall(r'<a[^>]*>([^<]{8,60})</a>', html)
                keywords = ["股", "板块", "涨", "跌", "利好", "利空", "政策", "央行",
                            "基金", "市场", "指数", "概念", "龙头", "机构", "资金"]
                relevant = [t.strip() for t in links if any(k in t for k in keywords)]
                summaries.extend(relevant[:20])
        except Exception as e:
            summaries.append(f"[{url} 获取失败: {e}]")
    return "\n".join(summaries) if summaries else "暂无法获取实时新闻数据"


def generate_report() -> str:
    """生成完整的每日分析报告"""
    date_str = get_beijing_date()

    # 1) 尝试抓取实时新闻线索
    news_context = fetch_news_from_web(date_str)

    # 2) 使用 DeepSeek 生成综合分析报告
    prompt = f"""
今天是 {date_str}。请为我生成一份中国A股市场每日分析报告。

以下是从财经网站抓取到的部分新闻线索（供参考）：
---
{news_context[:3000]}
---

请严格按照以下 Markdown 格式输出报告：

# A股市场每日分析报告 - {date_str}

## 一、市场重大新闻 TOP10

（列出今日中国A股市场最重要的10条新闻，每条附简要解读，编号1-10）

## 二、特别利好板块 TOP5

（列出今日最受利好的5个板块，说明利好原因和相关个股，编号1-5）

## 三、特别利空板块 TOP5

（列出今日最受利空的5个板块，说明利空原因和相关个股，编号1-5）

## 四、未来一个月利好个股推荐 TOP5

（推荐5只未来一个月内看好的个股，每只附：股票代码、所属板块、推荐理由、风险提示，编号1-5）

## 五、市场总结与展望

（对当前市场整体走势的简要总结和短期展望）

---

> ⚠️ 免责声明：本报告由AI自动生成，仅供参考，不构成投资建议。投资有风险，入市需谨慎。

注意事项：
- 基于你所掌握的最新市场信息进行分析
- 确保分析客观、专业
- 个股推荐需给出具体股票代码（如 600519）
- 保持 Markdown 格式规范
"""
    return call_deepseek(prompt, max_tokens=4096)


def save_report(content: str) -> str:
    """保存报告到文件"""
    date_str = get_beijing_date()
    os.makedirs(REPORT_DIR, exist_ok=True)
    filename = f"{date_str}.md"
    filepath = os.path.join(REPORT_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


def update_readme(date_str: str):
    """更新 README.md 中的报告索引"""
    readme_path = os.path.join(os.path.dirname(REPORT_DIR), "README.md")
    # 读取现有 README（如果有）
    existing_entries = []
    header = ""
    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        in_table = False
        for line in lines:
            if line.startswith("| 日期"):
                in_table = True
                continue
            if line.startswith("|---"):
                continue
            if in_table and line.startswith("| "):
                existing_entries.append(line.strip())
            elif in_table and not line.startswith("|"):
                in_table = False

    new_entry = f"| {date_str} | [查看报告](reports/{date_str}.md) |"
    if new_entry not in existing_entries:
        existing_entries.insert(0, new_entry)

    # 重新生成 README
    content = f"""# 📊 A股市场每日分析报告

> 自动生成的中国A股市场每日分析报告，每天北京时间 08:00 更新。

## 报告列表

| 日期 | 报告链接 |
|------|----------|
{chr(10).join(existing_entries)}

---

> ⚠️ 免责声明：本项目所有报告均由AI自动生成，仅供参考，不构成投资建议。投资有风险，入市需谨慎。
"""
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    if not DEEPSEEK_API_KEY:
        raise ValueError("DEEPSEEK_API_KEY 环境变量未设置")

    date_str = get_beijing_date()
    print(f"📅 正在生成 {date_str} 的A股市场分析报告...")

    report = generate_report()
    filepath = save_report(report)
    print(f"✅ 报告已保存: {filepath}")

    update_readme(date_str)
    print("✅ README.md 已更新")


if __name__ == "__main__":
    main()
