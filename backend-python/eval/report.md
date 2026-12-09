# 项目评测报告

生成时间：2026-12-09 15:44:33

## 知识库与切分

| 指标 | 数值 |
| --- | --- |
| 文档数 | 3 |
| 问答条数 | 15 |
| 带问题标题 | 15 |
| 切片数 | 15 |
| 切片平均字数 | 257.9 |
| 切片最短/最长 | (223, 289) |
| 状态分类 | 单身/已婚/恋爱 |

## 分块参数对比

| 指标 | 数值 |
| --- | --- |
| chunk_size=200/overlap=30 | 30 片，平均 128 字 |
| chunk_size=250/overlap=40 | 25 片，平均 154 字 |
| chunk_size=300/overlap=50 | 15 片，平均 258 字 |

## 会话记忆

| 指标 | 数值 |
| --- | --- |
| 窗口上限 | 20 |
| 写入 30 条后保留 | 20 |
| 窗口裁剪正确 | True |
| 重启恢复条数 | 10 |
| 重启内容一致 | True |
| 多会话隔离 | True |

## 工具注册

| 指标 | 数值 |
| --- | --- |
| 工具数 | 8 |
| Schema 校验通过 | 8 |
| Schema 校验通过率 | 100% |
| 工具清单 | readFile, writeFile, downloadResource, scrapeWebPage, searchWeb, executeTerminalCommand, generatePDF, doTerminate |

## 配置校验

| 指标 | 数值 |
| --- | --- |
| 缺 Key 时启动失败 | True |
| 校验耗时(ms) | 0.01 |
| 提示信息 | - DASHSCOPE_API_KEY 未填写真实值（请在 .env 中配置阿里云百炼 API Key） |
