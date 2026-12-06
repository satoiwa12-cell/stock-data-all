from datetime import datetime, timezone, timedelta
import json
from pathlib import Path

JST = timezone(timedelta(hours=9))

VALID_STOCK_TYPES = {"Cyclical", "Semi-Cyclical", "Growth", "Defensive"}
VALID_CYCLE_PHASES = {
    "Bottom_Recovery",
    "Expansion",
    "Peak_Overheat",
    "Contraction",
    "NA",
}


def evaluate_veto(item: dict) -> tuple[bool, str]:
    """
    シクリカル生存基準・ノックアウト判定。
    一時的な1期の赤字・CF悪化は許容し、2期連続の営業CFマイナス＋手元資金減少、
    または自己資本比率基準割れ＋有利子負債過多を除外対象とする。
    """
    stock_type = item.get("Stock_Type", "Defensive")
    eq_ratio = float(item.get("equity_ratio_pct", 50.0))
    net_debt_to_eq = float(item.get("net_debt_to_equity", 0.0))
    ocf_neg_streak = int(item.get("ocf_neg_streak", 0))
    cash_decreased = bool(item.get("cash_decreased", False))

    if stock_type == "Cyclical":
        if ocf_neg_streak >= 2 and cash_decreased:
            return True, f"2期連続の営業CFマイナス＋手元資金減少（自己資本比率{eq_ratio:.0f}%）"
        if eq_ratio < 25.0 and net_debt_to_eq > 1.0:
            return True, f"自己資本比率{eq_ratio:.0f}%（25%未満）かつ有利子負債過多"
        return False, ""

    # 非シクリカル（Semi-Cyclical / Growth / Defensive）の基準例
    if ocf_neg_streak >= 2 and cash_decreased:
        return True, f"2期連続の営業CFマイナス＋手元資金減少（自己資本比率{eq_ratio:.0f}%）"
    if eq_ratio < 20.0 and net_debt_to_eq > 1.5:
        return True, f"自己資本比率{eq_ratio:.0f}%（20%未満）かつ負債水準高止まり"
    return False, ""


def normalize_stock(item: dict) -> dict:
    stock_type = item.get("Stock_Type", "Defensive")
    if stock_type not in VALID_STOCK_TYPES:
        stock_type = "Defensive"

    cycle_phase = item.get("Cycle_Phase", "NA")
    if stock_type != "Cyclical" and cycle_phase == "NA":
        cycle_phase = "NA"
    elif cycle_phase not in VALID_CYCLE_PHASES:
        cycle_phase = "Contraction" if stock_type == "Cyclical" else "NA"

    veto, veto_reason = evaluate_veto(item)
    l2_cap = 0 if veto else int(item.get("l2_cap", 100))
    l2_cap = max(0, min(100, l2_cap))

    raw20 = [int(x) for x in item.get("raw20", [10, 10, 10, 10, 10])[:5]]
    while len(raw20) < 5:
        raw20.append(10)

    return {
        "code": str(item["code"]),
        "name": str(item["name"]),
        "Stock_Type": stock_type,
        "Cycle_Phase": cycle_phase,
        "veto": bool(veto),
        "veto_reason": str(veto_reason),
        "raw20": raw20,
        "qual50": int(item.get("qual50", 30)),
        "l0": str(item.get("l0", "")),
        "l2_flag": str(item.get("l2_flag", "Neutral")),
        "l2_cap": l2_cap,
        "l3_signal": str(item.get("l3_signal", "Range_Support")),
        "metrics": str(item.get("metrics", "")),
        "comment": str(item.get("comment", "")),
    }


def main() -> None:
    raw_candidates = [
        {
            "code": "8035",
            "name": "東京エレクトロン",
            "Stock_Type": "Cyclical",
            "Cycle_Phase": "Peak_Overheat",
            "equity_ratio_pct": 68.0,
            "net_debt_to_equity": -0.3,
            "ocf_neg_streak": 0,
            "cash_decreased": False,
            "raw20": [16, 18, 11, 18, 16],
            "qual50": 41,
            "l0": "為替感応度高・外需変動",
            "l2_flag": "Geo_High",
            "l2_cap": 50,
            "l3_signal": "Overbought_Wait",
            "metrics": "PBR 5年レンジ上限圏 / 営業利益率高水準 / 受注伸び鈍化",
            "comment": "好況ピーク圏のため新規買い見送り・利確／トレーリング優先。地政学Cap 50%。",
        },
        {
            "code": "3407",
            "name": "旭化成",
            "Stock_Type": "Cyclical",
            "Cycle_Phase": "Bottom_Recovery",
            "equity_ratio_pct": 48.0,
            "net_debt_to_equity": 0.25,
            "ocf_neg_streak": 0,
            "cash_decreased": False,
            "raw20": [8, 10, 17, 16, 11],
            "qual50": 35,
            "l0": "金利高止まり・素材市況",
            "l2_flag": "Capex_Drag",
            "l2_cap": 50,
            "l3_signal": "Bottom_Reversal",
            "metrics": "PBR 0.8倍台（5年下限圏） / 自己資本比率48% / 25日線反発・出来高増",
            "comment": "市況底打ち初動。200日線下だが安値切り上げ・出来高増を確認し分割打診枠50%内で検討。",
        },
        {
            "code": "6861",
            "name": "キーエンス",
            "Stock_Type": "Growth",
            "Cycle_Phase": "NA",
            "equity_ratio_pct": 92.0,
            "net_debt_to_equity": -0.8,
            "ocf_neg_streak": 0,
            "cash_decreased": False,
            "raw20": [15, 20, 6, 20, 18],
            "qual50": 46,
            "l0": "金利高止まり・FA需要",
            "l2_flag": "Neutral",
            "l2_cap": 100,
            "l3_signal": "Trend_Up_Pullback",
            "metrics": "高ROIC・実質無借金 / 25日線近傍の押し目形成",
            "comment": "高い収益性とキャッシュ創出力を維持。押し目水準で本命検討。",
        },
        {
            "code": "8766",
            "name": "東京海上HD",
            "Stock_Type": "Semi-Cyclical",
            "Cycle_Phase": "Expansion",
            "equity_ratio_pct": 24.0,
            "net_debt_to_equity": 0.0,
            "ocf_neg_streak": 0,
            "cash_decreased": False,
            "raw20": [14, 15, 13, 15, 16],
            "qual50": 42,
            "l0": "金利上昇（運用利回り追い風）",
            "l2_flag": "Neutral",
            "l2_cap": 100,
            "l3_signal": "Trend_Up",
            "metrics": "政策保有株売却・資本還元強化 / 75日線上向き",
            "comment": "金利上昇環境と資本効率改善が噛み合う展開。",
        },
        {
            "code": "9432",
            "name": "NTT",
            "Stock_Type": "Defensive",
            "Cycle_Phase": "NA",
            "equity_ratio_pct": 33.0,
            "net_debt_to_equity": 0.9,
            "ocf_neg_streak": 0,
            "cash_decreased": False,
            "raw20": [7, 12, 14, 12, 15],
            "qual50": 37,
            "l0": "国内金利上昇（通信インフラ）",
            "l2_flag": "Neutral",
            "l2_cap": 100,
            "l3_signal": "Range_Support",
            "metrics": "通信・インフラ基盤 / 安定配当 / 下値サポート圏",
            "comment": "ディフェンシブ基盤。下値サポート水準での推移を確認。",
        },
        {
            "code": "9991",
            "name": "サンプル財務悪化社",
            "Stock_Type": "Cyclical",
            "Cycle_Phase": "Contraction",
            "equity_ratio_pct": 18.0,
            "net_debt_to_equity": 1.4,
            "ocf_neg_streak": 2,
            "cash_decreased": True,
            "raw20": [2, 3, 9, 3, 2],
            "qual50": 18,
            "l0": "景気後退圧力",
            "l2_flag": "Geo_High",
            "l2_cap": 0,
            "l3_signal": "Breakdown_Exit",
            "metrics": "自己資本比率18% / 営業CF連続悪化・手元資金減少",
            "comment": "シクリカル生存基準抵触によりVeto（Dランク除外）。",
        },
    ]

    output = {
        "generated_at": datetime.now(JST).strftime("%Y-%m-%d %H:%M JST"),
        "stocks": [normalize_stock(c) for c in raw_candidates],
    }

    out_path = Path("data/stocks_all.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
