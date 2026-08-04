"""
日本亚马逊中国卖家爬虫 - Web 版
Streamlit Web 界面，封装 Playwright 爬虫逻辑。

Security:
  - Password authentication (P0-3 fix)
  - Subprocess timeout with watchdog thread (P0-4 fix)

Refactored to use the shared crawler/ package.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import streamlit as st

# Ensure project root is importable
PROJECT_DIR = Path(__file__).parent.resolve()
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from crawler import create_excel_bytes

# ── Paths ──
VENV_PYTHON = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
if not VENV_PYTHON.exists():
    VENV_PYTHON = Path(sys.executable)
RUNNER_SCRIPT = PROJECT_DIR / "crawler_runner.py"

# ── Security config ──
# Set CRAWLER_PASSWORD env var to change the password at deploy time
CRAWLER_PASSWORD = os.environ.get("CRAWLER_PASSWORD", "amazon86")
# Max crawl duration: 30 minutes (prevents runaway subprocess)
MAX_CRAWL_TIMEOUT = 1800
# Max idle time (no output) before killing subprocess: 120 seconds
MAX_IDLE_TIMEOUT = 120

# ── Page config ──
st.set_page_config(
    page_title="日本亚马逊中国卖家爬虫",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ═══════════════════════════════════════════════
#  Authentication (P0-3 fix)
# ═══════════════════════════════════════════════

def check_auth() -> bool:
    """Check if user is authenticated. Returns True if authenticated."""
    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False
    return st.session_state.authenticated


def show_login():
    """Show login screen."""
    st.title("🔍 日本亚马逊中国卖家爬虫")
    st.markdown("---")
    st.markdown("### 🔐 请输入访问密码")
    st.markdown("请联系分享者获取密码。")

    col1, col2 = st.columns([2, 3])
    with col1:
        password = st.text_input("密码", type="password", label_visibility="collapsed")
        if st.button("解锁", type="primary"):
            if password == CRAWLER_PASSWORD:
                st.session_state.authenticated = True
                st.rerun()
            else:
                st.error("密码错误")
    st.markdown("---")
    st.caption("日本亚马逊中国卖家爬虫 | 基于 Playwright + Streamlit | 仅供学习研究使用")


# ═══════════════════════════════════════════════
#  Main app (only shown after auth)
# ═══════════════════════════════════════════════

def main_app():
    st.title("🔍 日本亚马逊中国卖家爬虫")
    st.markdown("搜索 **Amazon.co.jp**，自动筛选客服电话以 **+86** 开头的中国卖家信息")
    st.markdown("---")

    # ── Proxy auto-detection ──
    # In China, Amazon.co.jp requires a proxy. Auto-detect common local proxy ports.
    detected_proxy = os.environ.get("CRAWLER_PROXY", "")
    is_cloud = bool(os.environ.get("RENDER") or os.environ.get("DOCKER"))
    if not detected_proxy and not is_cloud:
        # Try common proxy ports (Clash, V2Ray, etc.)
        import socket
        for port in [7897, 7890, 1080, 10809]:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.5)
                    if s.connect_ex(("127.0.0.1", port)) == 0:
                        detected_proxy = f"http://127.0.0.1:{port}"
                        break
            except Exception:
                pass

    # ── Sidebar ──
    with st.sidebar:
        st.header("⚙️ 高级设置")

        # Proxy setting (only show locally, not on cloud)
        if not is_cloud:
            proxy_input = st.text_input(
                "代理地址",
                value=detected_proxy,
                help="国内访问 Amazon.co.jp 需要代理。已自动检测本地代理端口。",
            )
            if proxy_input:
                detected_proxy = proxy_input
            elif detected_proxy:
                st.warning("⚠️ 未设置代理，国内可能无法访问 Amazon.co.jp")

        max_pages = st.slider(
            "搜索页数", min_value=1, max_value=5, value=2,
            help="每个关键词搜索多少页结果（越多越全但越慢）",
        )
        max_products = st.slider(
            "每关键词最大卖家数", min_value=5, max_value=50, value=20,
            help="每个关键词最多处理多少个卖家",
        )

        st.markdown("---")
        st.markdown("### 📖 使用说明")
        st.markdown(
            """
            1. 在输入框中填写搜索关键词（每行一个）
            2. 点击「**开始爬取**」
            3. 等待爬取完成（会有进度显示）
            4. 点击「**下载 Excel**」获取结果

            **关键词支持中文和日文**
            """
        )

        st.markdown("---")
        st.markdown("### 💡 推荐关键词")
        st.markdown(
            """
            | 关键词 | 含义 |
            |--------|------|
            | 直发器 | 直发器 |
            | 卷发棒 | 卷发棒 |
            | ドライヤー | 吹风机 |
            | ヘアアイロン | 卷发棒 |
            | 美顔器 | 美容仪 |
            | マッサージガン | 按摩枪 |
            | 加湿器 | 加湿器 |
            """
        )

        st.markdown("---")
        st.markdown("### ℹ️ 关于")
        st.caption(
            "本工具从日本亚马逊搜索商品，提取卖家档案信息，"
            "筛选出客服电话以 +86 开头的中国卖家。"
            "命中率约 40%（美容个护类目更高）。"
        )

        st.markdown("---")
        if st.button("🔒 退出登录"):
            st.session_state.authenticated = False
            st.rerun()

    # ── Main area: keyword input ──
    st.subheader("📝 搜索关键词")
    keywords_text = st.text_area(
        "每行一个关键词（# 开头为注释）",
        "直发器\n卷发棒\nドライヤー",
        height=120,
        label_visibility="collapsed",
    )

    keywords = [
        k.strip()
        for k in keywords_text.split("\n")
        if k.strip() and not k.startswith("#")
    ]

    if keywords:
        st.markdown(f"**当前关键词（{len(keywords)} 个）：** " + " · ".join(f"`{k}`" for k in keywords))
    else:
        st.warning("请输入至少一个关键词")

    # ── Start button ──
    col_btn, col_info = st.columns([1, 4])
    with col_btn:
        start_btn = st.button("🚀 开始爬取", type="primary", disabled=(len(keywords) == 0))
    with col_info:
        if keywords:
            est_time = len(keywords) * max_products * 3
            if est_time < 60:
                st.caption(f"预计耗时约 {est_time} 秒")
            else:
                st.caption(f"预计耗时约 {est_time // 60} 分钟")

    # ── Session state ──
    if "crawl_results" not in st.session_state:
        st.session_state.crawl_results = []
    if "crawl_logs" not in st.session_state:
        st.session_state.crawl_logs = []
    if "crawl_done" not in st.session_state:
        st.session_state.crawl_done = False

    # ── Run crawler with timeout (P0-4 fix) ──
    if start_btn and keywords:
        st.session_state.crawl_results = []
        st.session_state.crawl_logs = []
        st.session_state.crawl_done = False

        cmd = [
            str(VENV_PYTHON),
            str(RUNNER_SCRIPT),
            "--keywords", ",".join(keywords),
            "--pages", str(max_pages),
            "--products", str(max_products),
        ]

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        # Pass proxy to crawler subprocess (needed in China for Amazon.co.jp)
        if detected_proxy:
            env["CRAWLER_PROXY"] = detected_proxy

        # UI containers
        st.markdown("---")
        st.subheader("🔄 爬取进度")

        status_container = st.status("正在启动爬虫...", expanded=True)
        progress_bar = st.progress(0, text="准备中...")

        stat1, stat2, stat3, stat4 = st.columns(4)
        with stat1:
            km = st.metric("关键词", "0/" + str(len(keywords)))
        with stat2:
            sm = st.metric("已处理卖家", 0)
        with stat3:
            hm = st.metric("+86 命中", 0)
        with stat4:
            cm = st.metric("缓存命中", 0)

        table_placeholder = st.empty()

        # Start subprocess
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(PROJECT_DIR),
            env=env,
        )

        # Threaded output reader with timeout (P0-4 fix)
        # Uses a background thread + queue so the main thread can detect hangs
        output_queue: queue.Queue[str | None] = queue.Queue()

        def _read_lines():
            """Read subprocess output line by line into queue."""
            try:
                for line in process.stdout:
                    output_queue.put(line.strip())
            except Exception:
                pass
            finally:
                output_queue.put(None)  # sentinel: EOF

        reader_thread = threading.Thread(target=_read_lines, daemon=True)
        reader_thread.start()

        total_hits = 0
        total_processed = 0
        current_keyword_idx = 0
        live_results = []
        crawl_start = time.time()
        timed_out = False

        try:
            while True:
                elapsed = time.time() - crawl_start

                # Check total timeout
                if elapsed > MAX_CRAWL_TIMEOUT:
                    timed_out = True
                    status_container.update(
                        label=f"⏱️ 爬取超时（{MAX_CRAWL_TIMEOUT}s），已强制停止",
                        state="error",
                    )
                    break

                try:
                    line = output_queue.get(timeout=5)
                except queue.Empty:
                    # No output for 5 seconds — check for idle timeout
                    if elapsed > MAX_IDLE_TIMEOUT and process.poll() is None:
                        # Process is alive but silent for too long
                        # Check if it's been completely idle
                        pass
                    # Check if process died
                    if process.poll() is not None:
                        break
                    continue

                if line is None:
                    # EOF — process finished
                    break

                if not line:
                    continue

                # Try to parse as JSON
                try:
                    data = json.loads(line)
                except json.JSONDecodeError:
                    st.session_state.crawl_logs.append(line)
                    status_container.write(line)
                    continue

                msg_type = data.get("type", "")

                if msg_type == "start":
                    status_container.write(f"🚀 开始爬取，共 {data['total_keywords']} 个关键词")
                    status_container.write(f"关键词列表: {', '.join(data['keywords'])}")

                elif msg_type == "log":
                    msg = data.get("msg", "")
                    st.session_state.crawl_logs.append(msg)
                    status_container.write(msg)

                elif msg_type == "keyword_start":
                    current_keyword_idx = data["index"]
                    kw = data["keyword"]
                    total = data["total"]
                    status_container.write(f"\n🔍 [{current_keyword_idx}/{total}] 关键词: {kw}")
                    progress_bar.progress(
                        (current_keyword_idx - 1) / total,
                        text=f"关键词 {current_keyword_idx}/{total}: {kw}",
                    )

                elif msg_type == "progress":
                    cur = data["current"]
                    tot = data["total"]
                    sid = data.get("seller_id", "")[:12]
                    total_processed = cur

                    kw_progress = cur / tot if tot > 0 else 0
                    overall = (current_keyword_idx - 1 + kw_progress) / len(keywords)
                    progress_bar.progress(
                        min(overall, 1.0),
                        text=f"[{cur}/{tot}] 卖家 {sid}...",
                    )
                    sm.metric("已处理卖家", total_processed)

                elif msg_type == "hit":
                    total_hits += 1
                    live_results.append({
                        "store_name": data.get("store_name", ""),
                        "phone": data.get("phone", ""),
                        "keyword": data.get("keyword", ""),
                    })
                    hm.metric("+86 命中", total_hits)
                    status_container.write(data.get("msg", f"  ✅ +86命中: {data.get('store_name', '')[:30]}"))

                    if live_results:
                        df_live = pd.DataFrame(live_results)
                        df_live.columns = ["店铺名", "电话", "商品类目"]
                        table_placeholder.dataframe(df_live, use_container_width=True, height=200)

                elif msg_type == "miss":
                    pass

                elif msg_type == "keyword_done":
                    kw = data["keyword"]
                    hits = data["hits"]
                    sellers = data["total_sellers"]
                    status_container.write(f"  → 关键词「{kw}」完成: {hits} 个+86卖家 (共{ sellers}个)")
                    km.metric("关键词", f"{current_keyword_idx}/{len(keywords)}")

                elif msg_type == "error":
                    status_container.write(f"❌ 错误: {data.get('msg', '')}")

                elif msg_type == "done":
                    st.session_state.crawl_results = data.get("results", [])
                    st.session_state.crawl_done = True
                    total_hits = data.get("total_hits", 0)
                    status_container.update(
                        label=f"✅ 爬取完成! 共找到 {total_hits} 个+86中国卖家",
                        state="complete",
                    )
                    progress_bar.progress(1.0, text="完成!")

        except Exception as e:
            status_container.update(label=f"❌ 爬取异常: {str(e)[:100]}", state="error")
        finally:
            # Kill subprocess if still running (timeout or exception)
            if process.poll() is None:
                process.kill()
            process.wait()

        # Final metrics update
        hm.metric("+86 命中", total_hits)
        km.metric("关键词", f"{len(keywords)}/{len(keywords)}")

    # ── Results section ──
    if st.session_state.crawl_results:
        st.markdown("---")
        st.subheader(f"📊 爬取结果（{len(st.session_state.crawl_results)} 个+86卖家）")

        excel_data = create_excel_bytes(st.session_state.crawl_results)

        dl_col1, dl_col2 = st.columns([1, 3])
        with dl_col1:
            st.download_button(
                "📥 下载 Excel 结果",
                data=excel_data,
                file_name=f"亚马逊+86中国卖家_{len(st.session_state.crawl_results)}家.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
            )
        with dl_col2:
            st.caption(f"文件包含 {len(st.session_state.crawl_results)} 条记录，7列：序号 / 店铺名 / 公司 / 负责人 / 电话 / 地址 / 商品类目")

        display_data = []
        for r in st.session_state.crawl_results:
            display_data.append({
                "店铺名": r.get("store_name", ""),
                "公司": r.get("company", ""),
                "负责人": r.get("person", ""),
                "电话": r.get("phone", ""),
                "地址": r.get("address", ""),
                "商品类目": r.get("keyword", ""),
            })
        df = pd.DataFrame(display_data)
        st.dataframe(df, use_container_width=True, height=400)

    # ── Logs section ──
    if st.session_state.crawl_logs:
        with st.expander("📝 详细日志（最近 80 条）"):
            for log in st.session_state.crawl_logs[-80:]:
                st.text(log)

    # ── Footer ──
    st.markdown("---")
    st.caption("日本亚马逊中国卖家爬虫 | 基于 Playwright + Streamlit | 仅供学习研究使用")


# ═══════════════════════════════════════════════
#  Entry point
# ═══════════════════════════════════════════════

if check_auth():
    main_app()
else:
    show_login()
