# 研报台 · Research Hub 独立前端（Iteration v6）

本目录为前后端完全分离的零构建原生 ES Modules 前端工程（零外部 CDN、离线 KaTeX、无 Node.js 构建依赖），既支持由 FastAPI 同源静态托管，也支持独立部署在任意静态服务器或以 `iframe` 灵活嵌入外部工作台（Obsidian / Notion / 量化回测平台）。

---

## 一、目录结构

```text
frontend/
├── index.html             # 极简语义化外壳
├── README.md              # 启动与灵活嵌入指南
├── assets/
│   └── styles.css         # 暖白编辑室美学、暗黑模式、嵌入模式与批量条样式
├── vendor/katex/          # 离线 KaTeX 静态资源与字体
└── src/
    ├── api.js             # 统一 /api/v1 REST 客户端（支持 ?apiBase= 与 window.RHUB_API_BASE）
    ├── state.js           # 轻量状态管理与完整中文字典（零英文枚举漏出）
    ├── embed.js           # iframe / 微前端嵌入适配器与 postMessage 双向通信
    ├── math.js            # 离线 KaTeX 渲染器（多行公式清洗 + 正文行内公式自动渲染）
    ├── charts.js          # 原生响应式交互 SVG 曲线引擎
    ├── views/
    │   ├── assetsView.js  # 具体因子 / 方法论双分栏 + 静默批量整理模式 + 4 章节出版级画布
    │   ├── rawView.js     # 原始资料安静双栏阅读器
    │   ├── chartsView.js  # 市场曲线、资料沉淀趋势与可折叠采集基建概览
    │   └── promptsView.js # 本地大模型固定 Prompt 规范只读检阅视图
    └── main.js            # 导航、防抖搜索、URL Hash 同步与键盘 ↑/↓ 导航
```

---

## 二、两种运行方式

### 1. 同源托管（推荐默认）
启动后端 FastAPI 服务后，直接访问后端根地址（默认 `http://127.0.0.1:8765/`），所有 `/api/v1/...` 请求自动走同源。

### 2. 前后端完全分离启动
在任意静态文件服务器（如 Python 内置 HTTP 服务器或 Nginx）启动 `frontend/`：

```bash
python3 -m http.server 5173 --directory frontend
```

然后通过 URL 参数 `?apiBase=` 指定后端地址访问：

```text
http://127.0.0.1:5173/?apiBase=http://127.0.0.1:8765
```

或在宿主 HTML 注入全局变量（无需修改 URL）：

```html
<script>
  window.RHUB_API_BASE = 'http://127.0.0.1:8765';
</script>
```

---

## 三、灵活嵌入指南（iframe / Obsidian / Notion / 量化工作台）

### 1. 支持的 URL 参数

| 参数 | 可选值 | 说明 |
| --- | --- | --- |
| `embed` | `1` / `true` | 开启紧凑嵌入模式，自适应父容器 100% 宽高，收紧阅读区留白 |
| `hideNav` | `1` / `true` | 隐藏顶部主导航栏，适合嵌入侧边栏或自定义 Tab 容器 |
| `view` | `factors` \| `methodologies` \| `raw` \| `charts` \| `prompts` \| `api` | 指定初始展示视图（`factors` 具体因子、`methodologies` 方法论、`api` API 与数据库文档） |
| `asset_id` | 任意资产 ID | 启动后直接打开指定因子或方法论详情 |
| `theme` | `light` \| `dark` | 强制指定浅色或深色主题 |
| `apiBase` | `http://host:port` | 指定分离部署的后端 API 根地址 |

**嵌入示例（隐藏顶部导航，直接展示具体因子库）：**

```html
<iframe
  id="rhub-frame"
  src="http://127.0.0.1:8765/?embed=1&hideNav=1&view=factors&theme=light"
  style="width:100%;height:760px;border:1px solid #ECECE8;border-radius:10px;"
></iframe>
```

### 2. `window.postMessage` 双向通信协议

#### 研报台向外推送事件（Host 监听 `window.addEventListener('message', ...)`）

所有事件均包含 `{ source: 'research-hub', type, payload, timestamp }`：

- `rhub:ready`：前端初始化完成
  ```json
  { "view": "assets", "category": "factor", "theme": "light", "apiBase": "", "embed": true }
  ```
- `rhub:selectAsset`：用户点击选中某条因子或方法论
  ```json
  { "asset_id": "ast_...", "title": "...", "asset_category": "factor", "verification_status": "untested" }
  ```
- `rhub:batchDone`：批量整理操作完成
  ```json
  { "action": "set_status", "count": 5, "asset_ids": ["ast_1", "ast_2"] }
  ```
- `rhub:navigateDone`：视图切换完成

#### 外部宿主向研报台发送指令（`iframe.contentWindow.postMessage(...)`）

```js
const frame = document.getElementById('rhub-frame').contentWindow;

// 1. 切换视图或定位特定因子
frame.postMessage({
  type: 'rhub:navigate',
  payload: { view: 'methodologies', asset_id: 'ast_xxx' }
}, '*');

// 2. 设置筛选条件（支持按资产范围 asset_class 与频率范围 freq 筛选）
frame.postMessage({
  type: 'rhub:setFilter',
  payload: { q: '动量', category: 'factor', asset_class: 'a_share', freq: 'tick', verification_status: 'untested' }
}, '*');

// 3. 动态同步宿主深浅色主题
frame.postMessage({
  type: 'rhub:setTheme',
  payload: { theme: 'dark' }
}, '*');
```
