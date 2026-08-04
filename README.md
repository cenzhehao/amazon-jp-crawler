# 日本亚马逊 +86 中国卖家爬虫

搜索 Amazon.co.jp，自动提取卖家档案信息，筛选出客服电话以 **+86** 开头的中国卖家。

## 快速开始

### 安装依赖

```bash
# 创建虚拟环境
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

### 使用方式

#### 1. Web 界面（推荐分享给非技术人员）

```bash
python -m streamlit run app.py --server.port 8501 --server.headless true
```

浏览器打开 `http://localhost:8501`，输入密码（默认 `amazon86`，可通过环境变量 `CRAWLER_PASSWORD` 修改）。

#### 2. 命令行批量爬取

```bash
# 默认关键词
python batch_crawl.py

# 自定义关键词
python batch_crawl.py 直发器 卷发棒 ドライヤー

# 从文件加载 + 自定义参数
python batch_crawl.py --file keywords.txt --concurrency 6 --pages 3 --products 30

# 目标 100 个 +86 卖家后自动停止
python batch_crawl.py --target 100
```

#### 3. 单关键词测试

```bash
python amazon_jp_scraper.py --keyword "直发器" --pages 2 --products 15
```

## 项目结构

```
.
├── crawler/                # 共享模块包（所有脚本共用）
│   ├── __init__.py         # 包入口，导出公共 API
│   ├── constants.py        # 常量（User-Agent、默认配置、类目模式）
│   ├── models.py           # SellerInfo 数据模型
│   ├── storage.py          # 原子文件 I/O + 线程安全缓存/进度
│   ├── parser.py           # 卖家档案解析（纯函数 + sync/async 封装）
│   ├── scraper.py          # 搜索 + 卖家ID提取（sync/async）
│   ├── exporter.py         # Excel/CSV 导出
│   ├── browser.py          # Playwright 浏览器配置
│   └── category.py         # 产品类目检测
├── tests/                  # 单元测试
│   ├── test_storage.py     # 存储模块测试
│   ├── test_parser.py      # 解析器测试
│   └── test_category.py    # 类目检测测试
├── app.py                  # Streamlit Web 界面
├── crawler_runner.py       # Web 后端爬虫（子进程模式）
├── batch_crawl.py          # 统一批量爬虫（替代旧脚本）
├── amazon_jp_scraper.py    # 单关键词爬虫（原始脚本）
├── requirements.txt        # Python 依赖
├── .gitignore
└── README.md
```

### 已弃用脚本

以下脚本已被 `batch_crawl.py` 替代，保留仅作参考：

| 旧脚本 | 替代方案 |
|--------|---------|
| `batch_100.py` | `python batch_crawl.py --target 100` |
| `batch_parallel.py` | `python batch_crawl.py -c 4` |
| `batch_parallel2.py` | `python batch_crawl.py -c 6 --file keywords.txt` |
| `batch_optimized.py` | `python batch_crawl.py`（缓存已内置） |
| `merge_final.py` | 不再需要（结果自动合并去重） |
| `label_and_merge.py` | 不再需要（类目检测已内置） |

## 运行测试

```bash
python -m pytest tests/ -v
```

## 安全特性

- **Web 认证**：Streamlit 应用需要密码才能访问（P0 修复）
- **原子写入**：缓存和进度文件使用 temp-file + rename，崩溃不丢数据（P0 修复）
- **线程安全缓存**：多线程/协程并发访问不会产生竞态条件（P0 修复）
- **子进程超时**：Web 后端爬虫有 30 分钟超时保护，防止挂起（P0 修复）

## 技术栈

- **Python 3.10+**
- **Playwright** — 浏览器自动化
- **Streamlit** — Web 界面
- **openpyxl** — Excel 导出
- **pandas** — 数据展示
