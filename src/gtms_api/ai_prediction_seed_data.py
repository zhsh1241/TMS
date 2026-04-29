from __future__ import annotations

from typing import Any


DATASET_VERSION = "2026-04-18-business-data-v3-multiperiod"
DEFAULT_PERIOD = "2026-03"
PERIODS = ["2026-01", "2026-02", "2026-03"]


PLANTS = [
    {"value": "PLANT-001", "label": "上海座椅总成工厂", "region": "华东"},
    {"value": "PLANT-002", "label": "长沙内饰装配工厂", "region": "华中"},
    {"value": "PLANT-003", "label": "武汉仪表板工厂", "region": "华中"},
    {"value": "PLANT-004", "label": "郑州物流配套工厂", "region": "华北"},
    {"value": "PLANT-005", "label": "广州华南制造工厂", "region": "华南"},
]


PERIOD_METRICS: dict[str, dict[str, dict[str, Any]]] = {
    "2026-01": {
        "PLANT-001": {"plantId": "PLANT-001", "label": "上海座椅总成工厂", "monthlyFreight": 2198.4, "yoy": 7.2, "mom": 3.6, "orderVolume": 20980, "avgFreight": 4180, "loadRate": 82, "anomalyLevel": "medium"},
        "PLANT-002": {"plantId": "PLANT-002", "label": "长沙内饰装配工厂", "monthlyFreight": 1652.1, "yoy": 5.4, "mom": 2.8, "orderVolume": 19840, "avgFreight": 3610, "loadRate": 84, "anomalyLevel": "medium"},
        "PLANT-003": {"plantId": "PLANT-003", "label": "武汉仪表板工厂", "monthlyFreight": 1268.6, "yoy": 1.2, "mom": 0.9, "orderVolume": 18520, "avgFreight": 3075, "loadRate": 87, "anomalyLevel": "low"},
        "PLANT-004": {"plantId": "PLANT-004", "label": "郑州物流配套工厂", "monthlyFreight": 1418.2, "yoy": 4.4, "mom": 2.1, "orderVolume": 16890, "avgFreight": 3410, "loadRate": 84, "anomalyLevel": "low"},
        "PLANT-005": {"plantId": "PLANT-005", "label": "广州华南制造工厂", "monthlyFreight": 1588.5, "yoy": 6.3, "mom": 3.7, "orderVolume": 17960, "avgFreight": 3650, "loadRate": 83, "anomalyLevel": "medium"},
    },
    "2026-02": {
        "PLANT-001": {"plantId": "PLANT-001", "label": "上海座椅总成工厂", "monthlyFreight": 2326.8, "yoy": 10.8, "mom": 5.8, "orderVolume": 22340, "avgFreight": 4410, "loadRate": 80, "anomalyLevel": "medium-high"},
        "PLANT-002": {"plantId": "PLANT-002", "label": "长沙内饰装配工厂", "monthlyFreight": 1738.9, "yoy": 7.1, "mom": 5.3, "orderVolume": 20690, "avgFreight": 3820, "loadRate": 82, "anomalyLevel": "medium-high"},
        "PLANT-003": {"plantId": "PLANT-003", "label": "武汉仪表板工厂", "monthlyFreight": 1298.2, "yoy": 1.7, "mom": 2.3, "orderVolume": 18940, "avgFreight": 3155, "loadRate": 86, "anomalyLevel": "low"},
        "PLANT-004": {"plantId": "PLANT-004", "label": "郑州物流配套工厂", "monthlyFreight": 1462.6, "yoy": 5.2, "mom": 3.1, "orderVolume": 17240, "avgFreight": 3485, "loadRate": 83, "anomalyLevel": "medium"},
        "PLANT-005": {"plantId": "PLANT-005", "label": "广州华南制造工厂", "monthlyFreight": 1658.7, "yoy": 8.4, "mom": 4.4, "orderVolume": 18470, "avgFreight": 3775, "loadRate": 81, "anomalyLevel": "medium"},
    },
    "2026-03": {
        "PLANT-001": {"plantId": "PLANT-001", "label": "上海座椅总成工厂", "monthlyFreight": 2480.5, "yoy": 18.6, "mom": 12.4, "orderVolume": 23880, "avgFreight": 4730, "loadRate": 77, "anomalyLevel": "high"},
        "PLANT-002": {"plantId": "PLANT-002", "label": "长沙内饰装配工厂", "monthlyFreight": 1810.2, "yoy": 9.8, "mom": 6.1, "orderVolume": 21420, "avgFreight": 3980, "loadRate": 80, "anomalyLevel": "high"},
        "PLANT-003": {"plantId": "PLANT-003", "label": "武汉仪表板工厂", "monthlyFreight": 1325.4, "yoy": 1.9, "mom": -2.4, "orderVolume": 19260, "avgFreight": 3210, "loadRate": 85, "anomalyLevel": "low"},
        "PLANT-004": {"plantId": "PLANT-004", "label": "郑州物流配套工厂", "monthlyFreight": 1498.8, "yoy": 6.7, "mom": 4.5, "orderVolume": 17480, "avgFreight": 3560, "loadRate": 82, "anomalyLevel": "medium"},
        "PLANT-005": {"plantId": "PLANT-005", "label": "广州华南制造工厂", "monthlyFreight": 1716.3, "yoy": 11.2, "mom": 7.4, "orderVolume": 18890, "avgFreight": 3890, "loadRate": 79, "anomalyLevel": "medium-high"},
    },
}


BASE_ROUTES = {
    "PLANT-001": [("R-SH-SH", "上海→上海", 960, "38%", "高成本"), ("R-SH-SZ", "上海→苏州", 640, "24%", "偏高"), ("R-SH-WH", "上海→武汉", 520, "18%", "观察"), ("R-SH-CS", "上海→长沙", 360, "12%", "稳定"), ("R-SH-NB", "上海→宁波", 318, "9%", "稳定"), ("R-SH-HZ", "上海→杭州", 276, "7%", "观察")],
    "PLANT-002": [("R-CS-CS", "长沙→长沙", 760, "34%", "高成本"), ("R-CS-WH", "长沙→武汉", 510, "23%", "偏高"), ("R-CS-GZ", "长沙→广州", 430, "17%", "观察"), ("R-CS-ZZ", "长沙→郑州", 295, "11%", "稳定"), ("R-CS-NC", "长沙→南昌", 268, "8%", "稳定"), ("R-CS-SY", "长沙→邵阳", 236, "7%", "观察")],
    "PLANT-003": [("R-WH-WH", "武汉→武汉", 410, "27%", "稳定"), ("R-WH-ZZ", "武汉→郑州", 360, "20%", "稳定"), ("R-WH-SH", "武汉→上海", 335, "18%", "观察"), ("R-WH-GZ", "武汉→广州", 298, "14%", "稳定"), ("R-WH-HF", "武汉→合肥", 246, "11%", "稳定"), ("R-WH-CS", "武汉→长沙", 225, "10%", "观察")],
    "PLANT-004": [("R-ZZ-XA", "郑州→西安", 520, "29%", "偏高"), ("R-ZZ-BJ", "郑州→北京", 410, "24%", "观察"), ("R-ZZ-SH", "郑州→上海", 360, "18%", "稳定"), ("R-ZZ-WH", "郑州→武汉", 275, "13%", "稳定"), ("R-ZZ-JN", "郑州→济南", 248, "9%", "稳定"), ("R-ZZ-TJ", "郑州→天津", 221, "7%", "观察")],
    "PLANT-005": [("R-GZ-FS", "广州→佛山", 610, "33%", "偏高"), ("R-GZ-DG", "广州→东莞", 470, "22%", "观察"), ("R-GZ-CS", "广州→长沙", 425, "19%", "观察"), ("R-GZ-ZZ", "广州→郑州", 350, "15%", "稳定"), ("R-GZ-HZ", "广州→惠州", 286, "8%", "稳定"), ("R-GZ-ZH", "广州→珠海", 264, "6%", "观察")],
}


BASE_EXCEPTIONS = {
    "PLANT-001": [("ALT-SH-001", "上海→上海 / 运单 SH2406010021", "费用超标 +186.4%", "高风险", 82.4, 6180, 3920, "东海干线物流"), ("ALT-SH-002", "上海→苏州 / 运单 SH2406010045", "费用超标 +92.8%", "中风险", 41.2, 4880, 3150, "华东联运供应链"), ("ALT-SH-003", "上海→宁波 / 运单 SH2406010068", "临时加价 +63.5%", "中风险", 28.6, 4260, 2610, "甬沪速运"), ("ALT-SH-004", "上海→杭州 / 运单 SH2406010074", "夜配异常 +41.9%", "观察", 16.8, 3220, 2270, "杭申配送")],
    "PLANT-002": [("ALT-CS-001", "长沙→长沙 / 运单 CS2406010110", "费用超标 +224.6%", "高风险", 105.6, 5540, 2980, "湘捷同城物流"), ("ALT-CS-002", "长沙→武汉 / 运单 CS2406010131", "费用超标 +118.2%", "中风险", 56.8, 4390, 2970, "中部快线运输"), ("ALT-CS-003", "长沙→南昌 / 运单 CS2406010138", "甩挂异常 +73.4%", "中风险", 33.5, 3950, 2280, "赣湘联运"), ("ALT-CS-004", "长沙→邵阳 / 运单 CS2406010144", "低装载 +36.5%", "观察", 14.9, 2980, 2183, "湘西南配送")],
    "PLANT-003": [("ALT-WH-001", "武汉→上海 / 运单 WH2406010090", "费用超标 +28.4%", "观察", 12.3, 3380, 2980, "长江联运"), ("ALT-WH-002", "武汉→合肥 / 运单 WH2406010104", "返程空驶 +19.6%", "观察", 8.7, 2760, 2308, "皖鄂物流"), ("ALT-WH-003", "武汉→长沙 / 运单 WH2406010112", "加班配送 +24.1%", "观察", 9.4, 2640, 2127, "江城快运")],
    "PLANT-004": [("ALT-ZZ-001", "郑州→西安 / 运单 ZZ2406010049", "费用超标 +64.1%", "中风险", 25.1, 4120, 3040, "豫陕干线物流"), ("ALT-ZZ-002", "郑州→北京 / 运单 ZZ2406010063", "待时费 +44.8%", "观察", 17.6, 3620, 2500, "京豫专线"), ("ALT-ZZ-003", "郑州→济南 / 运单 ZZ2406010070", "回单异常 +31.2%", "观察", 11.3, 2860, 2180, "鲁豫汽配物流")],
    "PLANT-005": [("ALT-GZ-001", "广州→佛山 / 运单 GZ2406010088", "费用超标 +79.6%", "中风险", 31.6, 4760, 3180, "华南配载服务"), ("ALT-GZ-002", "广州→东莞 / 运单 GZ2406010103", "费用超标 +51.8%", "观察", 18.9, 3980, 2880, "岭南快运"), ("ALT-GZ-003", "广州→惠州 / 运单 GZ2406010109", "临配加急 +42.7%", "观察", 14.4, 3360, 2355, "粤港直达"), ("ALT-GZ-004", "广州→珠海 / 运单 GZ2406010117", "装载不足 +38.9%", "观察", 13.7, 3120, 2246, "珠三角协同物流")],
}


BASE_CARRIERS = {
    "PLANT-001": [("CAR-SH-001", "#1 东海干线物流", "A-", 92.4, 6820, 6.1, 97.4, 96.8, 94.9), ("CAR-SH-002", "#2 华东联运供应链", "B+", 89.8, 5140, 7.8, 95.9, 95.1, 93.0), ("CAR-SH-003", "#3 甬沪速运", "B", 87.6, 4260, 8.9, 94.7, 93.8, 91.7), ("CAR-SH-004", "#4 杭申配送", "B", 85.9, 3980, 9.8, 93.2, 92.6, 90.9)],
    "PLANT-002": [("CAR-CS-001", "#1 湘捷同城物流", "A-", 90.6, 5960, 8.4, 96.0, 95.0, 92.8), ("CAR-CS-002", "#2 中部快线运输", "B+", 88.3, 4880, 9.6, 94.8, 93.5, 91.2), ("CAR-CS-003", "#3 赣湘联运", "B", 86.7, 4180, 10.4, 93.9, 92.7, 90.4), ("CAR-CS-004", "#4 湘西南配送", "B", 85.2, 3740, 11.1, 92.8, 91.5, 89.7)],
    "PLANT-003": [("CAR-WH-001", "#1 长江联运", "A", 95.1, 6240, 4.1, 98.2, 97.6, 96.3), ("CAR-WH-002", "#2 中原汽配物流", "A", 93.6, 4920, 4.8, 97.5, 96.4, 95.2), ("CAR-WH-003", "#3 皖鄂物流", "A-", 91.9, 4180, 5.7, 96.7, 95.6, 93.9), ("CAR-WH-004", "#4 江城快运", "A-", 90.8, 3860, 6.1, 95.9, 94.8, 93.2)],
    "PLANT-004": [("CAR-ZZ-001", "#1 豫陕干线物流", "A-", 91.4, 4750, 6.7, 96.4, 95.9, 93.5), ("CAR-ZZ-002", "#2 中州配送服务", "B+", 89.9, 4120, 7.4, 95.6, 94.7, 92.3), ("CAR-ZZ-003", "#3 京豫专线", "B+", 88.7, 3940, 8.1, 94.8, 94.1, 91.5), ("CAR-ZZ-004", "#4 鲁豫汽配物流", "B", 87.9, 3580, 8.8, 94.1, 93.4, 90.8)],
    "PLANT-005": [("CAR-GZ-001", "#1 华南配载服务", "B+", 88.9, 5280, 8.2, 95.1, 94.2, 92.0), ("CAR-GZ-002", "#2 岭南快运", "B", 87.1, 4660, 9.3, 94.0, 93.6, 90.8), ("CAR-GZ-003", "#3 粤港直达", "B", 86.4, 4120, 10.1, 93.5, 92.9, 90.1), ("CAR-GZ-004", "#4 珠三角协同物流", "B", 85.8, 3860, 10.6, 92.9, 92.1, 89.5)],
}


def _benchmark_list(period: str) -> list[dict[str, Any]]:
    return [PERIOD_METRICS[period][plant["value"]] for plant in PLANTS]


def _build_routes_by_period(period: str) -> dict[str, list[dict[str, Any]]]:
    factor = {"2026-01": 0.88, "2026-02": 0.94, "2026-03": 1.0}[period]
    result: dict[str, list[dict[str, Any]]] = {}
    for plant_id, routes in BASE_ROUTES.items():
        result[plant_id] = [
            {
                "routeId": route_id,
                "routeLabel": label,
                "cost": int(round(cost * factor)),
                "share": share,
                "status": status,
            }
            for route_id, label, cost, share, status in routes
        ]
    return result


def _build_exceptions_by_period(period: str) -> dict[str, list[dict[str, Any]]]:
    factor = {"2026-01": 0.78, "2026-02": 0.90, "2026-03": 1.0}[period]
    month = period.split("-")[1]
    result: dict[str, list[dict[str, Any]]] = {}
    for plant_id, items in BASE_EXCEPTIONS.items():
        result[plant_id] = [
            {
                "id": f"{item_id}-{month}",
                "title": title,
                "meta": meta,
                "severity": severity,
                "amount": f"¥{round(amount * factor, 1)}",
                "rate": f"¥{int(round(rate * factor)):,}/吨",
                "routeAvg": f"¥{int(round(route_avg * factor)):,}/吨",
                "date": f"2026-{month}-{12 + index * 4:02d}",
                "carrier": carrier,
            }
            for index, (item_id, title, meta, severity, amount, rate, route_avg, carrier) in enumerate(items)
        ]
    return result


def _build_carriers_by_period(period: str) -> dict[str, list[dict[str, Any]]]:
    score_offset = {"2026-01": 1.3, "2026-02": 0.7, "2026-03": 0.0}[period]
    volume_factor = {"2026-01": 0.90, "2026-02": 0.95, "2026-03": 1.0}[period]
    exception_offset = {"2026-01": -1.1, "2026-02": -0.5, "2026-03": 0.0}[period]
    result: dict[str, list[dict[str, Any]]] = {}
    for plant_id, items in BASE_CARRIERS.items():
        result[plant_id] = [
            {
                "id": item_id,
                "title": title,
                "meta": f"{score + score_offset:.1f} 分 / {grade}",
                "score": f"{score + score_offset:.1f} 分",
                "grade": grade,
                "volume": f"{int(round(volume * volume_factor)):,} 单",
                "exceptionRate": f"{max(1.8, exception_rate + exception_offset):.1f}%",
                "billingAccuracy": f"{billing_accuracy:.1f}%",
                "returnRate": f"{return_rate:.1f}%",
                "onTimeRate": f"{on_time_rate:.1f}%",
            }
            for item_id, title, grade, score, volume, exception_rate, billing_accuracy, return_rate, on_time_rate in items
        ]
    return result


ROUTES_BY_PERIOD = {period: _build_routes_by_period(period) for period in PERIODS}
EXCEPTIONS_BY_PERIOD = {period: _build_exceptions_by_period(period) for period in PERIODS}
CARRIERS_BY_PERIOD = {period: _build_carriers_by_period(period) for period in PERIODS}


def _plant_summary_items(plant: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {"label": "当月运费", "value": f"{plant['monthlyFreight']:.1f}万"},
        {"label": "同比", "value": f"{plant['yoy']:+.1f}%"},
        {"label": "环比", "value": f"{plant['mom']:+.1f}%"},
        {"label": "异常等级", "value": plant["anomalyLevel"]},
    ]


def _drawer_payload(
    *,
    drawer_id: str,
    drawer_type: str,
    drawer_title: str,
    plant: dict[str, Any],
    summary_metrics: list[dict[str, Any]],
    detail_rows: list[dict[str, Any]],
    trend_data: list[dict[str, Any]],
    related_entities: list[dict[str, Any]],
    suggested_questions: list[str],
) -> dict[str, Any]:
    return {
        "drawerId": drawer_id,
        "drawerType": drawer_type,
        "drawerTitle": drawer_title,
        "agentContext": "",
        "plantContext": plant["label"],
        "summaryMetrics": summary_metrics,
        "detailRows": detail_rows,
        "trendData": trend_data,
        "relatedEntities": related_entities,
        "suggestedQuestions": suggested_questions,
    }


def _period_chart(plant_id: str) -> dict[str, Any]:
    return {
        "title": "季度运费趋势",
        "type": "bar",
        "labels": PERIODS,
        "series": [{"name": "季度运费趋势", "color": "#1bb7a6", "values": [PERIOD_METRICS[period][plant_id]["monthlyFreight"] for period in PERIODS]}],
    }


def _route_chart(routes: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": "重点线路成本分布",
        "type": "bar",
        "labels": [item["routeLabel"] for item in routes],
        "series": [{"name": "线路成本", "color": "#149e90", "values": [item["cost"] for item in routes]}],
    }


def _carrier_chart(carriers: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "title": "承运商异常率对比",
        "type": "bar",
        "labels": [item["title"].split(" ", 1)[1] for item in carriers],
        "series": [{"name": "异常率", "color": "#169f90", "values": [float(item["exceptionRate"].replace("%", "")) for item in carriers]}],
    }


def _build_insight_view(plant: dict[str, Any], period: str) -> dict[str, Any]:
    routes = ROUTES_BY_PERIOD[period][plant["plantId"]]
    quick_prompts = [
        f"为什么{period} {plant['label']}运输成本突然升高？",
        f"{period} {plant['label']}哪些线路拉高了整体成本？",
        f"和其他工厂对比，为什么{period} {plant['label']}运输成本更高？",
    ]
    period_chart = _period_chart(plant["plantId"])
    route_chart = _route_chart(routes)
    summary_metrics = _plant_summary_items(plant)
    left_specs = [
        ("01", f"{period} {plant['label']} 成本分析", f"{period} 月结视图", [{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']}"} for item in routes], [period_chart], [{"type": "route", "label": item["routeLabel"]} for item in routes[:3]]),
        ("02", f"{period} {plant['label']} 高成本线路复盘", f"{period} 线路复盘", [{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 状态 {item['status']}"} for item in routes], [route_chart], [{"type": "route", "label": item["routeLabel"]} for item in routes]),
        ("03", f"{period} {plant['label']} 环比波动说明", f"{period} 趋势解读", [{"label": "环比", "value": f"{plant['mom']:+.1f}%"}, {"label": "同比", "value": f"{plant['yoy']:+.1f}%"}], [period_chart], [{"type": "plant", "label": plant["label"]}]),
        ("04", f"{period} {plant['label']} 装载率与单均运费联动", f"{period} 运营联动", [{"label": "装载率", "value": f"{plant['loadRate']}%"}, {"label": "单均运费", "value": f"¥{plant['avgFreight']:,}"}, {"label": "异常等级", "value": plant["anomalyLevel"]}], [period_chart, route_chart], [{"type": "plant", "label": plant["label"]}]),
        ("05", f"{period} {plant['label']} 成本结构拆解", f"{period} 结构拆解", [{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']} / 状态 {item['status']}"} for item in routes[:5]], [route_chart], [{"type": "route", "label": item["routeLabel"]} for item in routes[:5]]),
    ]
    left_items = [
        {
            "id": f"REC-{plant['plantId']}-{period.replace('-', '')}-{suffix}",
            "title": title,
            "meta": meta,
            "drawerPayload": _drawer_payload(drawer_id=f"REC-{plant['plantId']}-{period.replace('-', '')}-{suffix}", drawer_type="list", drawer_title=title, plant=plant, summary_metrics=summary_metrics, detail_rows=detail_rows, trend_data=trend_data, related_entities=related_entities, suggested_questions=quick_prompts),
        }
        for suffix, title, meta, detail_rows, trend_data, related_entities in left_specs
    ]
    metric_cards = [
        {"label": "月度运费", "value": f"{plant['monthlyFreight']:.1f}万", "delta": f"{plant['mom']:+.1f}% 环比", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-metric-freight", drawer_type="metric", drawer_title="月度运费", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": "当前值", "value": f"{plant['monthlyFreight']:.1f}万"}, {"label": "同比", "value": f"{plant['yoy']:+.1f}%"}, {"label": "环比", "value": f"{plant['mom']:+.1f}%"}], trend_data=[period_chart], related_entities=[{"type": "plant", "label": plant["label"]}], suggested_questions=quick_prompts)},
        {"label": "运单量", "value": f"{plant['orderVolume']:,}", "delta": f"{plant['yoy']:+.1f}% 同比", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-metric-volume", drawer_type="metric", drawer_title="运单量", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": "当月运单量", "value": f"{plant['orderVolume']:,}"}, {"label": "同比", "value": f"{plant['yoy']:+.1f}%"}], trend_data=[period_chart], related_entities=[{"type": "plant", "label": plant["label"]}], suggested_questions=quick_prompts)},
        {"label": "单均运费", "value": f"¥{plant['avgFreight']:,}", "delta": f"{plant['anomalyLevel']} 异常等级", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-metric-unit", drawer_type="metric", drawer_title="单均运费", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": "单均运费", "value": f"¥{plant['avgFreight']:,}"}, {"label": "异常等级", "value": plant["anomalyLevel"]}], trend_data=[route_chart], related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:2]], suggested_questions=quick_prompts)},
        {"label": "装载率", "value": f"{plant['loadRate']}%", "delta": "当前工厂", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-metric-load", drawer_type="metric", drawer_title="装载率", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": "装载率", "value": f"{plant['loadRate']}%"}], trend_data=[period_chart], related_entities=[{"type": "plant", "label": plant["label"]}], suggested_questions=quick_prompts)},
    ]
    detail_sections = [
        {
            "title": "工厂核心结论",
            "items": summary_metrics + [{"label": "高成本线路TOP1", "value": routes[0]["routeLabel"]}, {"label": "主要拖累因素", "value": "高成本短驳 + 临时加价"}],
            "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-insight-core", drawer_type="insight", drawer_title="工厂核心结论", plant=plant, summary_metrics=summary_metrics, detail_rows=summary_metrics + [{"label": "高成本线路TOP1", "value": routes[0]["routeLabel"]}, {"label": "主要拖累因素", "value": "高成本短驳 + 临时加价"}], trend_data=[period_chart], related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:3]], suggested_questions=quick_prompts),
        }
    ]
    return {
        "leftPane": {"title": f"{plant['label']} {period} 查询记录", "items": left_items, "selectedId": left_items[0]["id"]},
        "centerPane": {
            "metricCards": metric_cards,
            "charts": [
                {**period_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-chart-period", drawer_type="chart", drawer_title="季度运费趋势", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": label, "value": f"{PERIOD_METRICS[label][plant['plantId']]['monthlyFreight']:.1f}万"} for label in PERIODS], trend_data=[period_chart], related_entities=[{"type": "plant", "label": plant["label"]}], suggested_questions=quick_prompts)},
                {**route_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-chart-routes", drawer_type="chart", drawer_title="重点线路成本分布", plant=plant, summary_metrics=summary_metrics, detail_rows=[{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']}"} for item in routes], trend_data=[route_chart], related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes], suggested_questions=quick_prompts)},
            ],
            "detailSections": detail_sections,
        },
        "quickPrompts": quick_prompts,
        "answerTemplates": {
            "default": {
                "summary": f"{period} {plant['label']}运输成本异常升高，主因更偏向单均运费抬升和高成本线路占比提高，而非单纯运单量增加。",
                "metricComparisons": [
                    f"{period} {plant['label']}当月运费{plant['monthlyFreight']:.1f}万，环比{plant['mom']:+.1f}%，说明当月成本压力继续上行。",
                    f"单均运费达到¥{plant['avgFreight']:,}，是当前工厂成本异常判断的关键指标。",
                ],
                "locationFindings": [
                    f"高成本线路集中在{routes[0]['routeLabel']}与{routes[1]['routeLabel']}，其中{routes[0]['routeLabel']}影响最大。",
                    f"{plant['label']}在五个工厂中属于成本波动更明显的一组。",
                ],
                "trendEvidence": [
                    f"季度趋势图显示{period}阶段成本显著上扬，环比{plant['mom']:+.1f}%，同比{plant['yoy']:+.1f}%。",
                    "高成本线路分布显示成本集中在线路结构前两位。",
                ],
                "causeBreakdown": [
                    "短驳/临时调度占比上升，推高单票成本。",
                    "高成本线路集中度升高，拉动整体平均成本。",
                    "装载效率没有同步改善到足以抵消单次运输价格上升。",
                ],
            }
        },
    }


def _build_alert_view(plant: dict[str, Any], period: str) -> dict[str, Any]:
    exceptions = EXCEPTIONS_BY_PERIOD[period][plant["plantId"]]
    primary = exceptions[0]
    quick_prompts = [
        f"{period} {plant['label']}有哪些高风险异常运单？",
        f"{period} {plant['label']}某条线路异常的主要原因是什么？",
        f"{period} {plant['label']}异常是否高于其他工厂？",
    ]
    chart_payload = {
        "title": "异常单月偏离对比",
        "type": "bar",
        "labels": ["基线均价", "实际费率", "异常金额"],
        "series": [{"name": "异常偏离", "color": "#18a999", "values": [float(primary["routeAvg"].replace("¥", "").replace("/吨", "").replace(",", "")), float(primary["rate"].replace("¥", "").replace("/吨", "").replace(",", "")), float(primary["amount"].replace("¥", ""))]}],
    }
    return {
        "leftPane": {
            "title": f"{plant['label']} {period} 异常运单",
            "items": [
                {
                    "id": item["id"],
                    "title": item["title"],
                    "meta": item["meta"],
                    "drawerPayload": _drawer_payload(drawer_id=item["id"], drawer_type="list", drawer_title=item["title"], plant=plant, summary_metrics=[{"label": "异常等级", "value": item["severity"]}, {"label": "异常金额", "value": item["amount"]}], detail_rows=[{"label": "工厂", "value": plant["label"]}, {"label": "承运商", "value": item["carrier"]}, {"label": "发货日期", "value": item["date"]}, {"label": "实际费率", "value": item["rate"]}, {"label": "线路均价", "value": item["routeAvg"]}], trend_data=[chart_payload], related_entities=[{"type": "route", "label": item["title"].split(" / ")[0]}], suggested_questions=quick_prompts),
                }
                for item in exceptions
            ],
            "selectedId": primary["id"],
        },
        "centerPane": {
            "metricCards": [
                {"label": "异常数量", "value": str(len(exceptions)), "delta": plant["anomalyLevel"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-count", drawer_type="metric", drawer_title="异常数量", plant=plant, summary_metrics=[{"label": "异常数量", "value": str(len(exceptions))}], detail_rows=[{"label": item["title"], "value": item["meta"]} for item in exceptions], trend_data=[], related_entities=[{"type": "exception", "label": item["title"]} for item in exceptions], suggested_questions=quick_prompts)},
                {"label": "高风险事件", "value": "1 单", "delta": primary["severity"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-risk", drawer_type="metric", drawer_title="高风险事件", plant=plant, summary_metrics=[{"label": "重点异常", "value": primary["title"]}], detail_rows=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}], trend_data=[], related_entities=[{"type": "exception", "label": primary["title"]}], suggested_questions=quick_prompts)},
                {"label": "异常金额", "value": primary["amount"], "delta": "重点排查", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-amount", drawer_type="metric", drawer_title="异常金额", plant=plant, summary_metrics=[{"label": "异常金额", "value": primary["amount"]}], detail_rows=[{"label": "实际费率", "value": primary["rate"]}, {"label": "线路均价", "value": primary["routeAvg"]}], trend_data=[], related_entities=[{"type": "route", "label": primary["title"].split(" / ")[0]}], suggested_questions=quick_prompts)},
                {"label": "线路均价", "value": primary["routeAvg"], "delta": primary["title"].split(" / ")[0], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-routeavg", drawer_type="metric", drawer_title="线路均价", plant=plant, summary_metrics=[{"label": "线路均价", "value": primary["routeAvg"]}], detail_rows=[{"label": "异常线路", "value": primary["title"].split(" / ")[0]}, {"label": "实际费率", "value": primary["rate"]}], trend_data=[], related_entities=[{"type": "route", "label": primary["title"].split(" / ")[0]}], suggested_questions=quick_prompts)},
            ],
            "charts": [{**chart_payload, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-chart", drawer_type="chart", drawer_title="异常单月偏离对比", plant=plant, summary_metrics=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}], detail_rows=[{"label": "基线均价", "value": primary["routeAvg"]}, {"label": "实际费率", "value": primary["rate"]}, {"label": "异常金额", "value": primary["amount"]}], trend_data=[chart_payload], related_entities=[{"type": "exception", "label": primary["title"]}], suggested_questions=quick_prompts)}],
            "detailSections": [{"title": "异常详情", "items": [{"label": "工厂", "value": plant["label"]}, {"label": "异常线路", "value": primary["title"].split(" / ")[0]}, {"label": "承运商", "value": primary["carrier"]}, {"label": "发货日期", "value": primary["date"]}], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-alert-detail", drawer_type="insight", drawer_title="异常详情", plant=plant, summary_metrics=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}], detail_rows=[{"label": "工厂", "value": plant["label"]}, {"label": "异常线路", "value": primary["title"].split(" / ")[0]}, {"label": "承运商", "value": primary["carrier"]}, {"label": "发货日期", "value": primary["date"]}, {"label": "实际费率", "value": primary["rate"]}, {"label": "线路均价", "value": primary["routeAvg"]}], trend_data=[chart_payload], related_entities=[{"type": "exception", "label": primary["title"]}], suggested_questions=quick_prompts)}],
        },
        "quickPrompts": quick_prompts,
        "answerTemplates": {
            "default": {
                "summary": f"{period} {plant['label']}当前异常主要集中在少数高倍率超标运单，说明成本异常与局部线路风险叠加有关。",
                "metricComparisons": [
                    f"当前重点异常单实际费率{primary['rate']}，显著高于线路均价{primary['routeAvg']}。",
                    f"{plant['label']}当前异常事件数量为{len(exceptions)}，已超过正常工厂的观察区间。",
                ],
                "locationFindings": [
                    f"重点异常集中在{primary['title'].split(' / ')[0]}，是当前最需要优先排查的线路。",
                    f"{plant['label']}属于异常集中工厂之一。",
                ],
                "trendEvidence": [
                    "单月偏离对比显示实际费率明显偏离基线均价。",
                    "异常金额与异常费率同时抬高，说明不是单一录入噪声。",
                ],
                "causeBreakdown": [
                    "局部线路临时加价或调度异常。",
                    "异常运单未被前置规则及时筛出。",
                    "工厂当月高风险线路占比上升。",
                ],
            }
        },
    }


def _build_carrier_view(plant: dict[str, Any], period: str) -> dict[str, Any]:
    carriers = CARRIERS_BY_PERIOD[period][plant["plantId"]]
    routes = ROUTES_BY_PERIOD[period][plant["plantId"]]
    primary = carriers[0]
    quick_prompts = [
        f"{period} {plant['label']}哪些承运商绩效下降最快？",
        f"{period} {plant['label']}某承运商低分的关键原因是什么？",
        f"{period} {plant['label']}哪些线路拖累了承运商表现？",
    ]
    carrier_chart = _carrier_chart(carriers)
    kpi_chart = {
        "title": "工厂服务 KPI 对比",
        "type": "bar",
        "labels": ["回单上传率", "对账准确率", "准时率"],
        "series": [{"name": primary["title"], "color": "#169f90", "values": [float(primary["returnRate"].replace("%", "")), float(primary["billingAccuracy"].replace("%", "")), float(primary["onTimeRate"].replace("%", ""))]}],
    }
    return {
        "leftPane": {
            "title": f"{plant['label']} {period} 承运商排名",
            "items": [
                {"id": item["id"], "title": item["title"], "meta": item["meta"], "drawerPayload": _drawer_payload(drawer_id=item["id"], drawer_type="list", drawer_title=item["title"], plant=plant, summary_metrics=[{"label": "综合评分", "value": item["score"]}, {"label": "异常率", "value": item["exceptionRate"]}], detail_rows=[{"label": "服务运单量", "value": item["volume"]}, {"label": "对账准确率", "value": item["billingAccuracy"]}, {"label": "准时率", "value": item["onTimeRate"]}], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)} for item in carriers
            ],
            "selectedId": primary["id"],
        },
        "centerPane": {
            "metricCards": [
                {"label": "综合评分", "value": primary["score"], "delta": primary["grade"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-score", drawer_type="metric", drawer_title="综合评分", plant=plant, summary_metrics=[{"label": "综合评分", "value": primary["score"]}, {"label": "等级", "value": primary["grade"]}], detail_rows=[{"label": "异常率", "value": primary["exceptionRate"]}, {"label": "对账准确率", "value": primary["billingAccuracy"]}], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                {"label": "服务运单量", "value": primary["volume"], "delta": plant["label"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-volume", drawer_type="metric", drawer_title="服务运单量", plant=plant, summary_metrics=[{"label": "服务运单量", "value": primary["volume"]}], detail_rows=[{"label": "工厂", "value": plant["label"]}], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                {"label": "异常率", "value": primary["exceptionRate"], "delta": "重点观察", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-exception", drawer_type="metric", drawer_title="异常率", plant=plant, summary_metrics=[{"label": "异常率", "value": primary["exceptionRate"]}], detail_rows=[{"label": "对账准确率", "value": primary["billingAccuracy"]}, {"label": "准时率", "value": primary["onTimeRate"]}], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]} for item in carriers], suggested_questions=quick_prompts)},
                {"label": "对账准确率", "value": primary["billingAccuracy"], "delta": "当前承运商", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-billing", drawer_type="metric", drawer_title="对账准确率", plant=plant, summary_metrics=[{"label": "对账准确率", "value": primary["billingAccuracy"]}], detail_rows=[{"label": "回单上传率", "value": primary["returnRate"]}, {"label": "准时率", "value": primary["onTimeRate"]}], trend_data=[kpi_chart], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
            ],
            "charts": [
                {**carrier_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-chart", drawer_type="chart", drawer_title="承运商异常率对比", plant=plant, summary_metrics=[{"label": "工厂", "value": plant["label"]}], detail_rows=[{"label": item["title"].split(" ", 1)[1], "value": item["exceptionRate"]} for item in carriers], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]} for item in carriers], suggested_questions=quick_prompts)},
                {**kpi_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-kpi", drawer_type="chart", drawer_title="工厂服务 KPI 对比", plant=plant, summary_metrics=[{"label": "回单上传率", "value": primary["returnRate"]}, {"label": "对账准确率", "value": primary["billingAccuracy"]}, {"label": "准时率", "value": primary["onTimeRate"]}], detail_rows=[{"label": "承运商", "value": primary["title"].split(" ", 1)[1]}], trend_data=[kpi_chart], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
            ],
            "detailSections": [
                {
                    "title": "Top 路线",
                    "items": [{"label": routes[0]["routeLabel"], "value": f"{routes[0]['share']} / 高成本影响"}, {"label": routes[1]["routeLabel"], "value": f"{routes[1]['share']} / 主要服务线"}, {"label": routes[2]["routeLabel"], "value": f"{routes[2]['share']} / 次级波动线"}],
                    "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-{period}-carrier-toproutes", drawer_type="insight", drawer_title="Top 路线", plant=plant, summary_metrics=[{"label": "工厂", "value": plant["label"]}], detail_rows=[{"label": route["routeLabel"], "value": f"占比 {route['share']} / 成本 {route['cost']}"} for route in routes[:3]], trend_data=[carrier_chart], related_entities=[{"type": "route", "label": route["routeLabel"]} for route in routes[:3]], suggested_questions=quick_prompts),
                }
            ],
        },
        "quickPrompts": quick_prompts,
        "answerTemplates": {
            "default": {
                "summary": f"{period} {plant['label']}的承运商表现出现分化，异常率和核心线路表现是拉开评分差距的关键因素。",
                "metricComparisons": [
                    f"{primary['title'].split(' ', 1)[1]}异常率为{primary['exceptionRate']}，已高于稳定工厂承运商常见水平。",
                    f"对账准确率{primary['billingAccuracy']}与回单上传率{primary['returnRate']}存在改善空间。",
                ],
                "locationFindings": [
                    f"{routes[0]['routeLabel']}是最拖累{plant['label']}承运商表现的核心线路。",
                    f"{plant['label']}更容易在高成本主干线路上放大承运商波动。",
                ],
                "trendEvidence": [
                    "异常率对比图显示主服务承运商的异常控制弱于理想状态。",
                    "KPI 对比中，准时率与对账准确率同时出现压力。",
                ],
                "causeBreakdown": [
                    "高成本线路上的服务波动放大了整体评分差异。",
                    "异常率和账单准确率的双重波动拉低综合评分。",
                    "工厂当月成本异常与承运商执行质量存在耦合。",
                ],
            }
        },
    }


def build_ai_prediction_workspace() -> dict[str, Any]:
    period_data = {
        period: {
            "plantBenchmarks": _benchmark_list(period),
            "viewsByAgent": {
                "insight": {item["plantId"]: _build_insight_view(item, period) for item in _benchmark_list(period)},
                "alert": {item["plantId"]: _build_alert_view(item, period) for item in _benchmark_list(period)},
                "carrier-performance": {item["plantId"]: _build_carrier_view(item, period) for item in _benchmark_list(period)},
            },
        }
        for period in PERIODS
    }
    return {
        "datasetVersion": DATASET_VERSION,
        "defaultPeriod": DEFAULT_PERIOD,
        "filterOptions": {
            "periods": PERIODS,
            "plants": PLANTS,
            "routesByPlant": {
                plant_id: [{"value": item["routeId"], "label": item["routeLabel"]} for item in routes]
                for plant_id, routes in ROUTES_BY_PERIOD[DEFAULT_PERIOD].items()
            },
            "suppliersByPlant": {
                plant_id: [{"value": item["id"], "label": item["title"].split(" ", 1)[1]} for item in carriers]
                for plant_id, carriers in CARRIERS_BY_PERIOD[DEFAULT_PERIOD].items()
            },
        },
        "plants": PLANTS,
        "plantBenchmarks": _benchmark_list(DEFAULT_PERIOD),
        "periodData": period_data,
        "defaultPlantByAgent": {"insight": "PLANT-001", "alert": "PLANT-002", "carrier-performance": "PLANT-005"},
        "agents": [
            {"key": "insight", "label": "数据洞察 Agent", "description": "围绕工厂成本、线路结构和同比/环比表现做分析。", "intro": "默认聚焦当前工厂的单月成本异常；只有明确要求时才跨工厂对比。", "viewsByPlant": period_data[DEFAULT_PERIOD]["viewsByAgent"]["insight"]},
            {"key": "alert", "label": "异常预警 Agent", "description": "聚焦当前工厂的异常运单、超标线路和风险定位。", "intro": "优先回答当前工厂的高风险异常；不会自动扩展到其他工厂。", "viewsByPlant": period_data[DEFAULT_PERIOD]["viewsByAgent"]["alert"]},
            {"key": "carrier-performance", "label": "承运商绩效 Agent", "description": "聚焦服务当前工厂的承运商排名、KPI 和表现波动。", "intro": "默认围绕当前工厂的服务承运商解释绩效变化，证据不足时直接提示信息不足。", "viewsByPlant": period_data[DEFAULT_PERIOD]["viewsByAgent"]["carrier-performance"]},
        ],
    }


def needs_ai_prediction_workspace_refresh(workspace: dict[str, Any]) -> bool:
    if not workspace:
        return True
    if workspace.get("datasetVersion") != DATASET_VERSION:
        return True
    if workspace.get("defaultPeriod") != DEFAULT_PERIOD:
        return True
    if len(workspace.get("filterOptions", {}).get("periods", [])) < 3:
        return True
    if "periodData" not in workspace:
        return True
    if any(len(routes) < 6 for routes in workspace.get("filterOptions", {}).get("routesByPlant", {}).values()):
        return True
    if any(len(suppliers) < 4 for suppliers in workspace.get("filterOptions", {}).get("suppliersByPlant", {}).values()):
        return True
    agents = workspace.get("agents", [])
    if not agents:
        return True
    for agent in agents:
        views_by_plant = agent.get("viewsByPlant")
        if not isinstance(views_by_plant, dict) or len(views_by_plant) < 5:
            return True
        first_view = next(iter(views_by_plant.values()), {})
        if len(first_view.get("leftPane", {}).get("items", [])) < 5:
            return True
    return False
