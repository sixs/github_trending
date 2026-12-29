# GitHub Trending 日报系统

自动抓取 GitHub Trending 数据，通过 AI 生成深度分析报告，并推送至多个平台。

## 🌟 项目简介

本项目是一个自动化工具，每天定时从 GitHub Trending 页面抓取热门项目数据，利用 AI 技术为每个项目生成深度分析报告，然后将日报推送到微信公众号和飞书机器人，并通过 GitHub Pages 展示历史数据。

## 🚀 核心功能

- **自动化数据采集**：定时抓取 GitHub Trending 的日榜、周榜、月榜数据
- **AI 深度分析**：通过 OpenAI 兼容接口调用任意大模型（OpenAI / 自建网关 / DashScope 兼容模式等），为每个项目生成背景介绍、核心特性和技术亮点；系统提示词独立为 Markdown 文件，可直接编辑
- **多平台推送**：
  - 微信公众号推送
  - 飞书机器人推送
- **静态网站展示**：通过 GitHub Pages 展示历史日报数据
- **响应式设计**：支持 PC 和移动端浏览

## 📁 项目结构

```
github_trending/
├── .github/workflows/      # GitHub Actions 工作流
├── prompts/
│   └── summary_system.md  # AI 导读的系统提示词（可直接编辑）
├── public/                 # 静态网页文件（GitHub Pages）
├── scripts/                # 核心脚本
│   ├── main.py            # 主程序入口
│   ├── github_trending.py # GitHub 数据抓取
│   ├── llm_client.py      # OpenAI 兼容接口客户端
│   ├── ai_processor.py    # AI 分析处理
│   ├── cache_manager.py   # LLM摘要缓存管理
│   ├── page_generator.py  # 页面生成
│   ├── wechat_publisher.py# 微信推送
│   └── feishu_publisher.py# 飞书推送
├── .env.example            # 本地运行时的模型接口配置模板
└── README.md
```

## 🔧 技术架构

### 数据采集层
- 使用 `requests` 和 `BeautifulSoup` 抓取 GitHub Trending 页面，每个榜单一页
- 抓取失败自动重试 3 次并输出诊断信息；三个榜单全部为空时任务直接失败，不会静默生成空日报
- 提取项目名称、链接、描述、星标数等关键信息

### AI 分析层
- 通过 **OpenAI 兼容接口**（`POST /chat/completions`）调用大模型，不绑定任何提供商：OpenAI 官方、new-api / one-api 等自建网关、DashScope 兼容模式等均可直接接入
- 接口地址、密钥、模型名全部由环境变量配置（`LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL`），代码中不写死
- 系统提示词独立存放在 `prompts/summary_system.md`，返回内容会做格式校验，不合格不缓存
- 为每个项目生成标准化的分析报告：
  - **项目背景**：解决的行业痛点
  - **核心介绍**：技术实现方案
  - **关键特性**：核心技术亮点

### 智能缓存层
- **缓存管理**：实现LLM摘要缓存，避免重复调用并定期刷新（7天有效期）
  - 首次调用时通过LLM生成项目摘要并缓存
  - 后续调用优先使用缓存内容
  - 缓存超过7天自动刷新，确保信息新鲜度
  - 系统提示词变更后旧缓存自动失效；LLM 调用失败的兜底文案不写入缓存，下次运行会重新生成
  - 缓存文件存储在 `data/project_summaries_cache.json`
- **性能优化**：大幅减少LLM调用次数，降低成本并提升响应速度

### 内容展示层
- 生成精美的 HTML 页面
- 响应式设计，适配各种设备
- 按年月分类的历史数据导航

### 推送分发层
- 微信公众号推送（需配置服务器）
- 飞书机器人推送（Webhook 方式）
- GitHub Pages 静态网站展示

## ⚙️ 部署配置

### 环境要求
- Python 3.9+（推荐 3.10，与 GitHub Actions 保持一致）
- 依赖包：`requests`, `beautifulsoup4`

### 目录结构说明
- `data/`：缓存数据目录（自动生成）
  - `project_summaries_cache.json`：LLM摘要缓存文件

### GitHub Actions 配置

在仓库的 Settings > Secrets 中配置以下环境变量：

#### AI 分析配置（OpenAI 兼容接口）
- `LLM_BASE_URL`：接口地址，例如 `https://new-api.sixseven.ltd/v1`、`https://api.openai.com/v1`、`https://dashscope.aliyuncs.com/compatible-mode/v1`
- `LLM_API_KEY`：接口密钥
- `LLM_MODEL`：模型名，由接口方决定，例如 `gpt-4o-mini`、`qwen-plus`、`deepseek-chat`
- 可选：`LLM_TIMEOUT`（单次超时，默认 60 秒）、`LLM_MAX_RETRIES`（最大尝试次数，默认 3）、`LLM_TEMPERATURE`（默认 0.3）、`LLM_MAX_TOKENS`（默认不发送）

#### 微信推送配置（可选）
- `SERVER_URL`：微信推送服务器地址
- `SERVER_API_KEY`：服务器 API 密钥
- `THUMB_ID`：微信素材 ID

#### 飞书推送配置（可选）

##### 方式一：Webhook机器人推送
- `FEISHU_WEBHOOK_URL`：飞书机器人 Webhook URL
- `FEISHU_SIGN_KEY`：飞书机器人签名密钥（可选）

##### 方式二：应用API推送（推荐）
- `FEISHU_APP_ID`：飞书应用 App ID
- `FEISHU_APP_SECRET`：飞书应用 App Secret
- `FEISHU_RECEIVE_IDS`：接收者ID列表（JSON数组格式，如：["oc_xxx", "chat_yyy"]）

### 飞书机器人配置步骤

#### Webhook机器人配置
1. 在飞书群聊中添加自定义机器人
2. 获取 Webhook URL
3. 在 GitHub 仓库的 Settings > Secrets 中添加：
   - Name: `FEISHU_WEBHOOK_URL`
   - Value: 从飞书获取的 Webhook URL
4. （可选）如需签名验证，还需添加：
   - Name: `FEISHU_SIGN_KEY`
   - Value: 从飞书获取的签名密钥

#### 应用API推送配置（推荐）
1. 在飞书开放平台创建自建应用
2. 获取 App ID 和 App Secret
3. 获取需要推送的群聊或用户的 ID
4. 在 GitHub 仓库的 Settings > Secrets 中添加：
   - Name: `FEISHU_APP_ID`
   - Value: 从飞书获取的 App ID
   - Name: `FEISHU_APP_SECRET`
   - Value: 从飞书获取的 App Secret
   - Name: `FEISHU_RECEIVE_IDS`
   - Value: 接收者ID列表，格式为JSON数组，例如：`["oc_xxxxxxxxxxxx", "chat_yyyyyyyyyyyy"]`

## 📅 使用说明

### 手动运行
```bash
# 安装依赖
pip install -r scripts/requirements.txt

# 配置模型接口（复制模板并填写；.env 已被 .gitignore 忽略）
cp .env.example .env

# 运行主程序
python scripts/main.py
```

### 自定义提示词

系统提示词位于 `prompts/summary_system.md`，可以直接编辑角色、写作原则和输出要求。

注意：页面渲染依赖输出中的三个标签 `【项目背景】`、`【核心介绍】`、`【关键特性】`。如果要改输出格式，需要同步修改 `scripts/ai_processor.py` 中的 `REQUIRED_LABELS` 和 `scripts/page_generator.py` 的渲染逻辑。提示词内容一旦变化，已有摘要缓存会自动失效，并在下次运行时重新生成。

### 自动运行
项目配置了每日自动运行的 GitHub Actions 工作流，默认在北京时间 07:30 执行（对应 UTC 23:30）。

## 🛡️ 安全性

- 所有敏感信息通过环境变量和 GitHub Secrets 管理
- 不在代码中硬编码任何密钥
- 使用 `.gitignore` 防止敏感文件被提交

## 🤝 贡献

欢迎提交 Issue 和 Pull Request 来改进这个项目。

## 📄 许可证

MIT License
