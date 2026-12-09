"""MCP 服务端配置：全部来自环境变量。"""
from __future__ import annotations

import os

PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
PEXELS_URL = "https://api.pexels.com/v1/search"
REQUEST_TIMEOUT = 20.0
