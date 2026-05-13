#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票实时行情 MCP 服务器 (stock-quote)
===============================
跨平台 MCP Server：支持 Claude Code / Cursor / Windsurf / GitHub Copilot 等

功能：
  - 查询 A股 / 港股 实时行情
  - 支持股票代码（600519 / sh600519）和中文名称（贵州茅台 / 腾讯）
  - 返回当前价、涨跌幅、开盘价、最高价、最低价、昨收价、震幅

数据源：新浪财经hq接口（无需 API Key）

用法：
  python mcp_server.py          # MCP stdio 模式（由宿主自动启动）
  python -m mcp_server          # 同上（推荐）

测试（独立运行）：
  python mcp_server.py --test   # 测试查询：python mcp_server.py --test 贵州茅台
  python mcp_server.py --help   # 显示帮助

版本：1.0.0
"""

import sys
import re
import os
import http.client
import json
import time
import signal
from typing import Optional

# ── 版本 ──
VERSION = "1.0.0"
SERVER_NAME = "stock-quote"

# ── Windows 编码修复 ──
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# ── 股票名称 → 代码映射 ──
# 可通过 STOCK_NAMES_JSON 环境变量加载外部 JSON 文件扩展
NAME_MAP: dict[str, str] = {
    # ── 沪市主板 ──
    "贵州茅台": "sh600519", "茅台": "sh600519",
    "中国平安": "sh601318", "平安": "sh601318",
    "招商银行": "sh600036",
    "中信证券": "sh600030",
    "伊利股份": "sh600887", "伊利": "sh600887",
    "海尔智家": "sh600690", "海尔": "sh600690",
    "中国中免": "sh601888",
    "海天味业": "sh603288", "海天": "sh603288",
    "片仔癀": "sh600436",
    "恒瑞医药": "sh600276", "恒瑞": "sh600276",
    "药明康德": "sh603259",
    "隆基绿能": "sh601012", "隆基": "sh601012",
    "通威股份": "sh600438", "通威": "sh600438",
    "紫金矿业": "sh601899", "紫金": "sh601899",
    "中国石油": "sh601857",
    "中国石化": "sh600028",
    "中国银行": "sh601988",
    "工商银行": "sh601398",
    "建设银行": "sh601939",
    "农业银行": "sh601288",
    "中国人寿": "sh601628",
    "中国神华": "sh601088",
    "长江电力": "sh600900",
    "中芯国际": "sh688981",
    "比亚迪股份": "sh601127",
    "江淮汽车": "sh600418", "江淮": "sh600418",
    "宁波银行": "sh000001",  # 占位，实际为 sz000001

    # ── 深市 ──
    "五粮液": "sz000858",
    "格力电器": "sz000651", "格力": "sz000651",
    "美的集团": "sz000333", "美的": "sz000333",
    "宁德时代": "sz300750", "宁德": "sz300750",
    "比亚迪": "sz002594",
    "迈瑞医疗": "sz300760", "迈瑞": "sz300760",
    "东方财富": "sz300059",
    "立讯精密": "sz002475", "立讯": "sz002475",
    "泸州老窖": "sz000568",
    "温氏股份": "sz300498",
    "阳光电源": "sz300274",
    "亿纬锂能": "sz300014",
    "爱尔眼科": "sz300015",
    "同花顺": "sz300033",
    "科大讯飞": "sz002230",
    "天齐锂业": "sz002466",
    "赣锋锂业": "sz002460",
    "万科A": "sz000002",
    "平安银行": "sz000001",

    # ── 港股 ──
    "腾讯控股": "hk00700", "腾讯": "hk00700",
    "阿里巴巴": "hk09988", "阿里": "hk09988",
    "美团": "hk03690",
    "小米集团": "hk01810", "小米": "hk01810",
    "京东": "hk09618",
    "网易": "hk09999",
    "百度": "hk09888",
    "香港交易所": "hk00388", "港交所": "hk00388",
    "龙湖集团": "hk00960",
    "农夫山泉": "hk09633",
    "理想汽车": "hk02015",
    "小鹏汽车": "hk09868",
    "蔚来": "hk09866",
}

# 尝试从外部 JSON 文件加载更多映射
_NAMES_JSON_PATH = os.environ.get("STOCK_NAMES_JSON", "")
if _NAMES_JSON_PATH and os.path.isfile(_NAMES_JSON_PATH):
    try:
        with open(_NAMES_JSON_PATH, "r", encoding="utf-8") as f:
            custom_map = json.load(f)
            if isinstance(custom_map, dict):
                NAME_MAP.update(custom_map)
    except Exception:
        pass  # 忽略外部配置错误


def _float(val) -> float:
    """安全转 float，失败返回 0.0"""
    try:
        return float(val)
    except (ValueError, TypeError):
        return 0.0


# ═══════════════════════════════════════════
# 股票查询核心逻辑
# ═══════════════════════════════════════════

def guess_code(user_input: str) -> str:
    """
    将用户输入转换为标准股票代码（带交易所前缀）
    
    优先级：
    1. 已有前缀 (sh/sz/hk/bj) → 直接使用
    2. 纯数字 → 根据首数字判断交易所
    3. 中文名称 → 查表匹配
    4. 其他 → 视为代码返回
    """
    s = user_input.strip()
    if not s:
        raise ValueError("输入不能为空")

    # 1. 已有交易所前缀
    prefix = s[:2].lower()
    if prefix in ("sh", "sz", "hk", "bj"):
        return s.lower()

    # 2. 纯数字代码
    if s.isdigit():
        if s.startswith("6"):
            return f"sh{s}"
        elif s.startswith(("0", "2", "3")):
            return f"sz{s}"
        elif s.startswith(("4", "8")):
            return f"bj{s}"
        return f"sz{s}"

    # 3. 中文名称匹配
    if re.search(r'[\u4e00-\u9fff]', s):
        if s in NAME_MAP:
            return NAME_MAP[s]
        # 模糊匹配
        matches = {k: v for k, v in NAME_MAP.items() if s in k}
        if len(matches) == 1:
            return list(matches.values())[0]
        elif len(matches) > 1:
            raise ValueError(
                f"找到多个匹配: {', '.join(matches.keys())}。"
                "请使用更精确的名称或直接输入股票代码。"
            )

    # 4. 返回原始值（由新浪接口判定是否有效）
    return s.lower()


def fetch_quote(code: str, retries: int = 2, timeout: int = 10) -> Optional[str]:
    """
    调用新浪财经接口获取行情
    
    Args:
        code: 股票代码，如 sh600519
        retries: 重试次数
        timeout: 超时秒数
    
    Returns:
        原始响应文本（GBK 编码），失败返回 None
    """
    code = code.lower()
    last_err = None

    for attempt in range(retries + 1):
        conn = None
        try:
            conn = http.client.HTTPSConnection("hq.sinajs.cn", timeout=timeout)
            headers = {
                "Referer": "https://finance.sina.com.cn",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
            }
            conn.request("GET", f"/list={code}", headers=headers)
            resp = conn.getresponse()
            data = resp.read()

            # 检查 HTTP 状态
            if resp.status not in (200, 304):
                last_err = f"HTTP {resp.status}"
                continue

            text = data.decode("gbk", errors="replace")
            return text

        except http.client.HTTPException:
            last_err = f"HTTP 异常 (attempt {attempt + 1})"
        except Exception as e:
            last_err = str(e)

        if attempt < retries:
            time.sleep(0.5 * (attempt + 1))  # 指数退避

    return None


def parse_quote(text: str, code: str) -> Optional[dict]:
    """解析新浪返回的行情字符串"""
    if not text or not text.strip():
        return None

    # 提取引号内的数据
    match = re.search(r'var hq_str_\w+="(.*?)";?$', text, re.MULTILINE)
    if not match:
        # 尝试直接拆分
        if 'var hq_str' in text:
            parts = text.split('"')
            if len(parts) >= 2:
                fields = parts[1].split(",")
            else:
                return None
        else:
            return None
    else:
        fields = match.group(1).split(",")

    if not fields or len(fields) < 6:
        return None

    code_lower = code.lower()

    # 统一解析字段
    name = fields[0].strip()
    open_p = _float(fields[1])
    yclose = _float(fields[2])
    price = _float(fields[3])
    high = _float(fields[4])
    low = _float(fields[5])

    # 港股额外字段：成交量、成交价等，此处不处理
    # A股额外字段：日期、时间等

    amplitude = ((high - low) / yclose * 100) if yclose != 0 else 0
    change = price - yclose
    change_pct = (change / yclose * 100) if yclose != 0 else 0

    return {
        "name": name,
        "code": code.upper(),
        "price": round(price, 2),
        "open": round(open_p, 2),
        "high": round(high, 2),
        "low": round(low, 2),
        "yclose": round(yclose, 2),
        "amplitude": round(amplitude, 2),
        "change": round(change, 2),
        "change_pct": round(change_pct, 2),
        "market": "HK" if code_lower.startswith("hk") else "A股",
    }


def format_quote(data: dict) -> str:
    """格式化为人类可读的文本报告"""
    arrow = "↑" if data["change"] > 0 else ("↓" if data["change"] < 0 else "─")

    lines = [
        f"【{data['name']}】({data['code']}) | {data['market']}",
        f"  今日收盘价： {data['price']:.2f}",
        f"  昨    收：   {data['yclose']:.2f}",
        f"  今    开：   {data['open']:.2f}",
        f"  最    高：   {data['high']:.2f}",
        f"  最    低：   {data['low']:.2f}",
        f"  涨跌额：   {data['change']:+.2f} {arrow}",
        f"  涨跌幅：   {data['change_pct']:+.2f}%",
        f"  震    幅：   {data['amplitude']:.2f}%",
    ]

    # 添加分隔线
    sep = "─" * 30
    lines.insert(0, sep)
    lines.append(sep)

    return "\n".join(lines)


def get_stock_quote(query: str) -> str:
    """
    主入口：查询股票行情
    
    Args:
        query: 股票代码或中文名称
    
    Returns:
        格式化后的行情文本
    """
    code = guess_code(query)
    raw = fetch_quote(code)

    if not raw:
        return f"查询失败：无法获取 {query}（{code}）的数据，请稍后重试。\n\n可能原因：\n" \
               "  - 非交易时间（港股/ A股 有各自交易时段）\n" \
               "  - 股票已退市或代码不存在\n" \
               "  - 网络问题"

    data = parse_quote(raw, code)
    if not data:
        return f"解析失败：{query} 返回数据异常。\n\n代码: {code}\n原始数据: {raw[:200]}"

    return format_quote(data)


# ═══════════════════════════════════════════
# 测试模式（非 MCP 运行时可使用）
# ═══════════════════════════════════════════

def run_test(args: list[str]) -> int:
    """独立测试模式"""
    if "--help" in args or "-h" in args:
        print(f"""
股票行情查询工具 (v{VERSION})

用法:
  python mcp_server.py --test [股票代码或名称]

示例:
  python mcp_server.py --test 贵州茅台
  python mcp_server.py --test 600519
  python mcp_server.py --test sh600519
  python mcp_server.py --test hk00700
  python mcp_server.py --test 腾讯
  python mcp_server.py --test 比亚迪

环境变量:
  STOCK_NAMES_JSON  外部 JSON 文件路径，用于扩展股票名称映射
""")
        return 0

    if not args:
        # 默认测试几个热门股票
        test_queries = ["贵州茅台", "600519", "hk00700", "腾讯"]
    else:
        test_queries = args

    print(f"\n{'='*40}")
    print(f"  股票行情测试 (v{VERSION})")
    print(f"{'='*40}\n")

    for query in test_queries:
        try:
            print(f"\n查询: {query}")
            print(get_stock_quote(query))
        except Exception as e:
            print(f"  [错误] {e}")

    print(f"\n共测试 {len(test_queries)} 个查询\n")
    return 0


# ═══════════════════════════════════════════
# MCP Server（stdio 模式）
# ═══════════════════════════════════════════

def run_mcp_server():
    """以 MCP 协议模式启动（通过 stdio 通信）"""
    try:
        import mcp.server.stdio
        import mcp.types as types
        from mcp.server import Server
        from mcp.server.models import InitializationOptions
        from mcp.types import ServerCapabilities
        import anyio
    except ImportError:
        print(
            "错误：缺少 mcp 依赖。\n"
            "请运行: pip install mcp\n"
            "或:      python -m pip install -r requirements.txt",
            file=sys.stderr,
        )
        sys.exit(1)

    server = Server(SERVER_NAME)

    @server.list_tools()
    async def handle_list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name="get_stock_quote",
                description=(
                    "查询 A股/港股 实时行情。支持股票代码（600519/sh600519）"
                    "和中文名称（贵州茅台/腾讯控股）。"
                    "返回当前价格、涨跌幅、开盘价、最高价、最低价、昨收价、震幅。"
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": (
                                "股票代码（600519 / sh600519 / sz000858 / hk00700）"
                                "或股票名称（贵州茅台 / 腾讯控股 / 比亚迪）"
                            ),
                        }
                    },
                    "required": ["query"],
                },
            )
        ]

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
        if name != "get_stock_quote":
            raise ValueError(f"未知工具: {name}")

        query = arguments.get("query", "")
        if not query:
            return [types.TextContent(
                type="text",
                text="错误：请提供查询参数（query），如股票代码或名称。"
            )]

        try:
            result = get_stock_quote(query)
            return [types.TextContent(type="text", text=result)]
        except Exception as e:
            return [types.TextContent(type="text", text=f"错误: {e}")]

    async def _main():
        async with mcp.server.stdio.stdio_server() as (read, write):
            await server.run(
                read,
                write,
                InitializationOptions(
                    server_name=SERVER_NAME,
                    server_version=VERSION,
                    capabilities=ServerCapabilities(tools={}),
                ),
            )

    # 优雅退出
    def _signal_handler(sig, frame):
        print(f"\n[{SERVER_NAME}] 收到退出信号，正在关闭...", file=sys.stderr)
        sys.exit(0)

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    anyio.run(_main)


# ═══════════════════════════════════════════
# 入口点
# ═══════════════════════════════════════════

def main():
    if "--test" in sys.argv or "-t" in sys.argv:
        idx = sys.argv.index("--test") if "--test" in sys.argv else sys.argv.index("-t")
        test_args = sys.argv[idx + 1:]
        sys.exit(run_test(test_args))

    # 默认启动 MCP 服务器
    run_mcp_server()


if __name__ == "__main__":
    main()
