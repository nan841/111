# 飞书本地调用版 TikTok 抓取后端（含 AI 表格分析）

这是把 TikTok 抓取脚本封装成 **本地 HTTP 服务 + 飞书多维表格插件前端** 的版本。

这次我额外给你加了一个 **AI 表格分析功能**：

- 在插件前端直接填写 DeepSeek API Key
- 实时读取 **当前表 / 当前视图** 的表格数据
- 你直接提问题，AI 会结合表格做分析
- 默认内置了适合 **TikTok 短视频带货团队** 的系统提示词
- 重点分析：**为什么高播放、为什么低播放、内容合理性/不合理性、异常数据、下一步动作建议**

---

## 启动方式

### 1）安装依赖

```bash
pip install -r requirements.txt
```

### 2）设置 TikTok Cookie（原抓取功能需要）

#### Windows PowerShell

```powershell
$env:TIKTOK_COOKIE="这里换成你自己的 TikTok Cookie"
$env:TIKTOK_PROXY="http://127.0.0.1:10808"
```

#### Windows CMD

```cmd
set TIKTOK_COOKIE=这里换成你自己的 TikTok Cookie
set TIKTOK_PROXY=http://127.0.0.1:10808
```

> `TIKTOK_PROXY` 不是必填，不走代理就不要设置。
> 现在也支持在项目根目录放 `.env` 或 `cookie.txt`，程序会自动读取 Cookie。
> 这版还加入了 `MX / US / neutral` 多地区参数兜底，墨西哥账号更稳。

### 3）启动服务

```bash
python -m uvicorn service.app:app --host 127.0.0.1 --port 9527 --reload
```

或者直接双击：

```text
start_local.bat
```

启动后访问：

```text
http://127.0.0.1:9527/
```

---

## 新增的 AI 功能怎么用

进入插件页面后，你会看到一个新的区块：

### AI 表格分析

你只需要：

1. 填 DeepSeek API Key
2. 选模型：
   - `deepseek-chat`：更快
   - `deepseek-reasoner`：推理更强
3. 选读取范围：
   - 当前视图可见记录
   - 当前表全部记录
4. 填你要问的问题
5. 点击 **读取表格并分析**

### 示例问题

```text
帮我找出高播放视频的共同点
```

```text
帮我找出低播放视频的主要问题，并按优先级给我整改建议
```

```text
这批美国站视频为什么播放差异这么大？
```

```text
请结合墨西哥市场，判断哪些内容方向更值得继续做
```

### 关于 API Key

- API Key 由前端输入
- 会随本次请求发给你自己的本地后端，再由本地后端转发到 DeepSeek
- **不会写入服务端文件**
- **不会持久保存到本地前端设置里**

---

## 这次新增了什么接口

### AI 分析接口

```http
POST /api/ai/analyze-table
Content-Type: application/json
```

请求体示例：

```json
{
  "api_key": "sk-xxx",
  "model": "deepseek-chat",
  "question": "帮我找出高播放视频的共同点",
  "system_prompt": "你自己的系统提示词",
  "table_snapshot": {
    "table_name": "视频数据表",
    "rows": []
  }
}
```

---

## 原有功能保留

原来的这些功能都还在：

- 选中首行后，向下填写该账号全部视频
- 更新当前账号区域并把新视频顶到最上面
- 全局更新当前视图全部账号区域
- 更新账号列全部行（每行回填 1 条代表视频）
- 按账号列逐个抓取全部视频并立即新增
- 插件页批量输入账号并自动新增

---

## 目录说明

- `service/tiktok_core.py`：TikTok 抓取核心
- `service/app.py`：FastAPI 本地服务入口
- `service/static/index.html`：插件前端页面
- `service/static/app.js`：插件前端逻辑
- `service/static/app.css`：插件前端样式
- `start_local.bat`：Windows 一键启动
- `requirements.txt`：依赖列表

---

## 说明

如果你的表特别大，AI 分析建议先用：

- **当前视图可见记录**
- **最多读取 100~300 行**

这样速度和效果会更稳。
