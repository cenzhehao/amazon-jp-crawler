# Render 部署指南

## 前提条件
- GitHub 账号（代码已推送到 GitHub）
- Render 账号（免费注册）

## 部署步骤

### 1. 注册 Render 账号
1. 打开 https://render.com/
2. 点击 "Get Started" → 用 GitHub 账号登录
3. 授权 Render 访问你的 GitHub

### 2. 创建 Web Service
1. 登录 Render 后，点击 "New +" → "Web Service"
2. 选择你的 GitHub 仓库 `amazon-jp-crawler`
3. 配置：
   - **Name**: `amazon-jp-crawler`（或任意名称）
   - **Runtime**: `Docker`（自动检测 Dockerfile）
   - **Plan**: `Free`
   - **Docker Command**: 留空（使用 Dockerfile 默认 CMD）
4. 添加环境变量：
   - `CRAWLER_PASSWORD` = `amazon86`（访问密码，可自定义）
5. 点击 "Create Web Service"

### 3. 等待构建
- Render 会自动拉取代码、构建 Docker 镜像
- 首次构建约 5-10 分钟（Playwright 镜像较大）
- 构建完成后，状态变为 "Live"

### 4. 获取公网链接
- 构建完成后，Render 会分配一个 URL：`https://amazon-jp-crawler.onrender.com`
- 这个 URL 就是分享给别人用的链接
- 对方打开链接 → 输入密码 `amazon86` → 使用爬虫

## 注意事项

### 免费版限制
- **512MB 内存**：已优化 Chromium 内存使用（加了 `--no-sandbox` 等参数）
- **15 分钟无访问会休眠**：有人访问时自动唤醒（约 30-60 秒）
- **750 小时/月**：足够 1 个服务全天运行

### 如果内存不足（OOM 崩溃）
- 减少每关键词最大卖家数（侧边栏设置，建议 10-15）
- 减少 simultaneously 处理的关键词数量
- 如需更多内存，升级到 Starter 计划（$7/月，512MB → 2GB）

### 更新代码
- 推送新代码到 GitHub 后，Render 会自动重新部署
- 无需手动操作

### 密码修改
- 在 Render 的环境变量中修改 `CRAWLER_PASSWORD`
- 修改后需重启服务（Render 控制台 → Manual Deploy → Restart）
