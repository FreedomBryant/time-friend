#!/usr/bin/env bash
# 股票行情 MCP Skill - Linux/Mac 安装脚本
set -euo pipefail

echo "============================================"
echo "  股票行情 MCP Skill - 安装脚本"
echo "============================================"
echo

# 查找 Python
PYTHON_CMD="python3"
command -v "$PYTHON_CMD" &>/dev/null || PYTHON_CMD="python"
command -v "$PYTHON_CMD" &>/dev/null || {
    echo "[错误] 未找到 Python，请先安装 Python 3.10+"
    exit 1
}

echo "[1/3] Python: $PYTHON_CMD"
"$PYTHON_CMD" --version
echo

# 安装依赖
echo "[2/3] 安装依赖..."
"$PYTHON_CMD" -m pip install -r "$(dirname "$0")/requirements.txt"
echo

# 测试
echo "[3/3] 测试运行..."
"$PYTHON_CMD" "$(dirname "$0")/mcp_server.py" --test 贵州茅台 600519 hk00700
if [ $? -ne 0 ]; then
    echo "[错误] 测试运行失败"
    exit 1
fi

echo
echo "============================================"
echo "  安装成功！"
echo "============================================"
echo
echo "  项目级配置已就绪（.claude/ 和 .cursor/）"
echo
echo "  下一步："
echo "  ┌─────────────────────────────────────────────┐"
echo "  │  【Claude Code】                            │"
echo "  │  打开此项目文件夹，Claude Code 自动识别     │"
echo "  │                                             │"
echo "  │  【Cursor】                                 │"
echo "  │  打开此项目文件夹，Cursor 自动识别          │"
echo "  │                                             │"
echo "  │  【Windsurf / Copilot / 其他 MCP 工具】     │"
echo "  │  添加 MCP Server：                          │"
echo "  │    Command: python                          │"
echo "  │    Args:   路径/to/mcp_server.py            │"
echo "  └─────────────────────────────────────────────┘"
