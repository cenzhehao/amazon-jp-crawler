"""Shared constants - single source of truth for all crawler scripts."""

# Browser user agents (rotated to avoid detection)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
]

# Default settings
DEFAULT_CONCURRENCY = 4
DEFAULT_MAX_PAGES = 2
DEFAULT_MAX_PRODUCTS = 25

# Amazon Japan URLs
AMAZON_JP_BASE = "https://www.amazon.co.jp"
SELLER_PROFILE_URL = AMAZON_JP_BASE + "/sp?seller={seller_id}"

# Product category patterns for labeling (ordered by priority)
CATEGORY_PATTERNS = [
    (["巻き髪", "カールアイロン", "コテ", "curl iron", "curling", "カールヘア", "カーリング", "巻き 髪 アイロン", "curl ヘアアイロン"], "卷发棒/卷发器"),
    (["ストレートアイロン", "ヘアストレート", "ヘアアイロン.*ストレート", "straight.*iron", "ヘアアイロン ストレート", "縮毛矯正", "直发棒", "直发器", "拉直", "夹板"], "直发器/直发棒"),
    (["2way.*アイロン", "2in1.*アイロン", "両用 アイロン", "2WAY アイロン", "カール ストレート 両用"], "二合一卷直两用"),
    (["ヘアドライヤー", "ドライヤー", "ヘアドライ", "hair dryer", "吹风机", "電吹風"], "电吹风/吹风机"),
    (["美顔器", "美容機器", "フェイシャル", "美顔ローラー", "美顔 スチーマー", "美容器", "LED マスク", "美容 デバイス", "スキンケア デバイス"], "美容仪"),
    (["ヘアブラシ", "ブラシ.*ヘア", "コーム", "comb", "hair brush", "くし"], "梳子/发梳"),
    (["シャワーヘッド", "shower head", "シャワー ヘッド", "節水 シャワー"], "淋浴头/花洒"),
    (["ヘアケア", "トリートメント", "ヘアオイル", "ヘアミルク", "シャンプー", "コンディショナー", "hair treatment", "hair oil"], "护发用品"),
    (["ヘアアクセサリー", "ヘアゴム", "ヘアクリップ", "ヘアピン", "ヘアバンド", "シュシュ"], "美发配件"),
    (["マッサージガン", "マッサージ器", "筋膜", "massage gun"], "筋膜枪/按摩器"),
    (["ネイル", "nail", "ジェル", "除光液"], "美甲用品"),
    (["歯ブラシ", "電動歯ブラシ", "口腔洗浄", "toothbrush"], "电动牙刷"),
    (["加湿器", "アロマディフューザー", "humidifier"], "加湿器"),
    (["収納", "ケース", "ボックス", "ラック"], "收纳用品"),
    (["LED.*ライト", "デスクライト", "照明", "lamp"], "灯具/台灯"),
    (["化粧品", "メイク", "コスメ", "ファンデーション", "リップ", "口紅", "アイシャドウ", "マスカラ"], "化妆品"),
]

# Excel column configuration
EXCEL_HEADERS = ["序号", "店铺名", "公司", "负责人", "电话", "地址", "商品类目"]
EXCEL_COL_WIDTHS = [6, 30, 35, 20, 22, 55, 18]
