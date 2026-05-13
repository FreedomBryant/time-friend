# 股票实时行情 MCP Skill

查询 A股 / 港股 实时行情的 MCP 服务器，可安装在 **Claude Code**、**Cursor**、**Windsurf**、**GitHub Copilot** 等 AI 编程工具中。

## 功能

| 功能 | 说明 |
|------|------|
| A股行情 | 沪市（60xxxx）、深市（00xxxx/30xxxx）、科创板（68xxxx）、北交所（8xxxxx） |
| 港股行情 | 港股代码（如 00700、09988） |
| 名称搜索 | 支持中文名称模糊匹配（如「贵州茅台」「腾讯」） |
| 返回数据 | 当前价、涨跌幅、开盘价、最高价、最低价、昨收价、震幅 |

## 快速开始

### 1. 安装依赖

```bash
# Windows
install_deps.bat

# Linux / Mac
chmod +x install_deps.sh && ./install_deps.sh
```

或手动安装：

```bash
pip install -r requirements.txt
```

### 2. 测试运行

```bash
python mcp_server.py --test 贵州茅台
python mcp_server.py --test 600519
python mcp_server.py --test hk00700
```

### 3. 安装到 AI 工具

#### Claude Code（项目级）

将 `.claude/settings.local.json` 复制到项目根目录即可。

**全局使用：**

```bash
# Windows
copy .claude\settings.local.json %USERPROFILE%\.claude\settings.json

# Linux / Mac
mkdir -p ~/.claude && cp .claude/settings.local.json ~/.claude/settings.json
```

#### Cursor（项目级）

将 `.cursor/mcp.json` 放到项目根目录即可。

**全局使用：** 打开 `File > Preferences > Cursor Settings > MCP`，添加服务器：

```
Command: python
Args:    完整路径\to\mcp_server.py
```

#### Windsurf / GitHub Copilot / 其他 MCP 工具

添加 MCP Server 配置：

```json
{
  "mcpServers": {
    "stock-quote": {
      "command": "python",
      "args": ["完整路径\\to\\mcp_server.py"]
    }
  }
}
```

## 使用示例

在 AI 工具中直接输入：

- "查一下贵州茅台的股价"
- "今天比亚迪涨了多少"
- "腾讯控股实时行情"
- "600519 的行情"
- "hk00700 当前价格"

AI 会自动调用 `get_stock_quote` 工具返回数据。

## 自定义扩展

### 扩展股票名称映射

创建 JSON 文件并设置环境变量：

```json
// my_stocks.json
{
  "我的自选股": "sh600519",
  "某公司": "sz000001"
}
```

```bash
# Windows
set STOCK_NAMES_JSON=C:\path\to\my_stocks.json

# Linux / Mac
export STOCK_NAMES_JSON=/path/to/my_stocks.json
```

## 数据源

新浪财经 [hq.sinajs.cn](https://hq.sinajs.cn) 接口，无需 API Key，无需注册。

**注意：**
- A股交易时间：周一至周五 9:30-11:30, 13:00-15:00
- 港股交易时间：周一至周五 9:30-12:00, 13:00-16:00
- 非交易时间可能返回最近交易日数据

## 项目结构

```
time-friend/
├── mcp_server.py          # MCP 服务器主程序
├── requirements.txt       # Python 依赖
├── install_deps.bat       # Windows 安装脚本
├── install_deps.sh        # Linux/Mac 安装脚本
├── .claude/
│   └── settings.local.json  # Claude Code 配置（相对路径）
└── .cursor/
    └── mcp.json            # Cursor 配置（相对路径）
```

## 版本

v1.0.0
