from __future__ import annotations

from typing import Any

from gtms_backbone import (
    ApprovalAction,
    BackboneService,
    ContractReference,
    FileKind,
    InvoiceInput,
    Role,
    SupplierReference,
    ToleranceRule,
    ToleranceScope,
    ToleranceType,
    UserContext,
)

from .state import SupplementalStateStore
from .i18n_seed_data import default_language_entries_catalog


DEFAULT_PASSWORD = "gtms123"


def default_suppliers() -> list[dict[str, Any]]:
    return [
        {
            "supplierId": "9080156",
            "name": "CARGO BASE Logistics Inc.",
            "address": "1500 Commerce Drive",
            "city": "Detroit",
            "province": "Michigan",
            "companyCode": "US001",
            "country": "USA",
            "effectiveDate": "2024-03-01",
            "currency": "USD",
            "descriptionEn": "Freight Forwarding and Logistics",
        },
        {
            "supplierId": "9080123",
            "name": "DOSG Rentals S.A.de C.V.",
            "address": "Av. Reforma 1000, Col. Juárez",
            "city": "Mexico City",
            "province": "CDMX",
            "companyCode": "MX001",
            "country": "Mexico",
            "effectiveDate": "2024-01-01",
            "currency": "USD",
            "descriptionEn": "Logistics and Transportation Services",
        },
        {
            "supplierId": "9080097",
            "name": "Tucker GmbH",
            "address": "Industriestraße 45",
            "city": "Munich",
            "province": "Bavaria",
            "companyCode": "DE001",
            "country": "Germany",
            "effectiveDate": "2024-02-01",
            "currency": "EUR",
            "descriptionEn": "Automotive Components Manufacturer",
        },
        {
            "supplierId": "9066666",
            "name": "Axes Computers S.R.O.",
            "address": "Prague Business Center, Building A",
            "city": "Prague",
            "province": "Prague",
            "companyCode": "CZ001",
            "country": "Czech Republic",
            "effectiveDate": "2024-01-15",
            "currency": "EUR",
            "descriptionEn": "IT Equipment and Services Provider",
        },
        {
            "supplierId": "9080221",
            "name": "Global Freight Partners Ltd.",
            "address": "88 Queen Street West",
            "city": "Toronto",
            "province": "Ontario",
            "companyCode": "CA001",
            "country": "Canada",
            "effectiveDate": "2024-01-20",
            "currency": "CAD",
            "descriptionEn": "International Shipping and Freight",
        },
    ]


def default_contracts() -> list[dict[str, Any]]:
    return [
        {
            "contractId": "CTR-2026-001",
            "routeId": "ROUTE-DET-MTR",
            "routeDesc": "Adient Derrama",
            "supplierId": "9080123",
            "logisticsStatus": "50",
            "purchasingGroup": "CO8",
            "description": "NA Regional Transport Contract 2026",
            "budgetStartDate": "2026-01-01",
            "budgetEndDate": "2026-12-31",
            "currency": "USD",
            "totalAmount": 2500000,
            "bu": "BU01",
            "region": "North America",
            "plantId": "PLANT-001",
            "rateBasis": "per_trip",
            "details": [
                {
                    "settlementPlant": "YFS001",
                    "materialGroup": "SEAT-01",
                    "supplierId": "9080123",
                    "supplierName": "DOSG Rentals S.A.de C.V.",
                    "shipper": "Adient Detroit",
                    "receiver": "Yanfeng Monterrey",
                    "originCountry": "USA",
                    "originCity": "Detroit",
                    "destCountry": "Mexico",
                    "destCity": "Monterrey",
                    "destZip": "64000",
                }
            ],
        },
        {
            "contractId": "CTR-2026-015",
            "routeId": "ROUTE-MEX-HOU",
            "routeDesc": "Mexico City → Houston",
            "supplierId": "9080156",
            "logisticsStatus": "40",
            "purchasingGroup": "CO9",
            "description": "Cross Border Linehaul Contract",
            "budgetStartDate": "2026-01-15",
            "budgetEndDate": "2026-12-31",
            "currency": "USD",
            "totalAmount": 1200000,
            "bu": "BU01",
            "region": "Mexico",
            "plantId": "PLANT-001",
            "rateBasis": "per_trip",
            "details": [
                {
                    "settlementPlant": "YFS003",
                    "materialGroup": "SEAT-03",
                    "supplierId": "9080156",
                    "supplierName": "CARGO BASE Logistics Inc.",
                    "shipper": "Yanfeng Mexico",
                    "receiver": "Houston Warehouse",
                    "originCountry": "Mexico",
                    "originCity": "Mexico City",
                    "destCountry": "USA",
                    "destCity": "Houston",
                    "destZip": "77001",
                }
            ],
        },
        {
            "contractId": "CTR-2026-032",
            "routeId": "ROUTE-SHA-DET",
            "routeDesc": "Magna Seating",
            "supplierId": "9080097",
            "logisticsStatus": "50",
            "purchasingGroup": "CO8",
            "description": "Intercontinental Expedited Service",
            "budgetStartDate": "2026-01-01",
            "budgetEndDate": "2026-12-31",
            "currency": "EUR",
            "totalAmount": 800000,
            "bu": "BU02",
            "region": "Europe",
            "plantId": "PLANT-002",
            "rateBasis": "per_trip",
            "details": [
                {
                    "settlementPlant": "YFS004",
                    "materialGroup": "SEAT-04",
                    "supplierId": "9080097",
                    "supplierName": "Tucker GmbH",
                    "shipper": "Shanghai Plant",
                    "receiver": "Detroit Plant",
                    "originCountry": "China",
                    "originCity": "Shanghai",
                    "destCountry": "USA",
                    "destCity": "Detroit",
                    "destZip": "48201",
                }
            ],
        },
        {
            "contractId": "CTR-2026-041",
            "routeId": "ROUTE-MEX-DET",
            "routeDesc": "Lear Corporation",
            "supplierId": "9066666",
            "logisticsStatus": "50",
            "purchasingGroup": "CO8",
            "description": "Lear Corporation Regional Contract",
            "budgetStartDate": "2026-01-01",
            "budgetEndDate": "2026-12-31",
            "currency": "EUR",
            "totalAmount": 920000,
            "bu": "BU02",
            "region": "Europe",
            "plantId": "PLANT-002",
            "rateBasis": "per_trip",
            "details": [
                {
                    "settlementPlant": "YFS005",
                    "materialGroup": "SEAT-05",
                    "supplierId": "9066666",
                    "supplierName": "Axes Computers S.R.O.",
                    "shipper": "Lear Mexico",
                    "receiver": "Detroit Distribution",
                    "originCountry": "Mexico",
                    "originCity": "Mexico City",
                    "destCountry": "USA",
                    "destCity": "Detroit",
                    "destZip": "48201",
                }
            ],
        },
    ]


def default_language_entries() -> list[dict[str, Any]]:
    return default_language_entries_catalog()


def _needs_language_entries_refresh(entries: list[dict[str, Any]]) -> bool:
    if not entries:
        return True
    keys = {str(item.get("key") or "") for item in entries}
    return "首页概览" not in keys or "GTMS运输管理系统" not in keys


def default_ai_tasks() -> list[dict[str, Any]]:
    return [
        {
            "taskId": "AIT-001",
            "title": "OCR invoice reconciliation",
            "status": "completed",
            "owner": "finance-1",
            "updatedAt": "2026-03-10 15:10:00",
            "summary": "Invoice OCR completed and matched against transport order.",
        },
        {
            "taskId": "AIT-002",
            "title": "Loading-rate anomaly review",
            "status": "in_progress",
            "owner": "plant-1",
            "updatedAt": "2026-03-11 10:24:00",
            "summary": "Pending manual confirmation for AI-recognized loading rate.",
        },
        {
            "taskId": "AIT-003",
            "title": "Approval escalation summary",
            "status": "queued",
            "owner": "procurement-1",
            "updatedAt": "2026-03-12 09:00:00",
            "summary": "Prepare exception summary for approvals exceeding tolerance.",
        },
    ]


def default_ai_prediction_workspace() -> dict[str, Any]:
    dataset_version = "2026-04-18-business-data-v2"
    plants = [
        {"value": "PLANT-001", "label": "上海座椅总成工厂", "region": "华东"},
        {"value": "PLANT-002", "label": "长沙内饰装配工厂", "region": "华中"},
        {"value": "PLANT-003", "label": "武汉仪表板工厂", "region": "华中"},
        {"value": "PLANT-004", "label": "郑州物流配套工厂", "region": "华北"},
        {"value": "PLANT-005", "label": "广州华南制造工厂", "region": "华南"},
    ]
    plant_benchmarks = [
        {"plantId": "PLANT-001", "label": "上海座椅总成工厂", "monthlyFreight": 2480.5, "yoy": 18.6, "mom": 12.4, "orderVolume": 23880, "avgFreight": 4730, "loadRate": 77, "anomalyLevel": "high"},
        {"plantId": "PLANT-002", "label": "长沙内饰装配工厂", "monthlyFreight": 1810.2, "yoy": 9.8, "mom": 6.1, "orderVolume": 21420, "avgFreight": 3980, "loadRate": 80, "anomalyLevel": "high"},
        {"plantId": "PLANT-003", "label": "武汉仪表板工厂", "monthlyFreight": 1325.4, "yoy": 1.9, "mom": -2.4, "orderVolume": 19260, "avgFreight": 3210, "loadRate": 85, "anomalyLevel": "low"},
        {"plantId": "PLANT-004", "label": "郑州物流配套工厂", "monthlyFreight": 1498.8, "yoy": 6.7, "mom": 4.5, "orderVolume": 17480, "avgFreight": 3560, "loadRate": 82, "anomalyLevel": "medium"},
        {"plantId": "PLANT-005", "label": "广州华南制造工厂", "monthlyFreight": 1716.3, "yoy": 11.2, "mom": 7.4, "orderVolume": 18890, "avgFreight": 3890, "loadRate": 79, "anomalyLevel": "medium-high"},
    ]
    plant_routes = {
        "PLANT-001": [
            {"routeId": "R-SH-SH", "routeLabel": "上海→上海", "cost": 960, "share": "38%", "status": "高成本"},
            {"routeId": "R-SH-SZ", "routeLabel": "上海→苏州", "cost": 640, "share": "24%", "status": "偏高"},
            {"routeId": "R-SH-WH", "routeLabel": "上海→武汉", "cost": 520, "share": "18%", "status": "观察"},
            {"routeId": "R-SH-CS", "routeLabel": "上海→长沙", "cost": 360, "share": "12%", "status": "稳定"},
            {"routeId": "R-SH-NB", "routeLabel": "上海→宁波", "cost": 318, "share": "9%", "status": "稳定"},
            {"routeId": "R-SH-HZ", "routeLabel": "上海→杭州", "cost": 276, "share": "7%", "status": "观察"},
        ],
        "PLANT-002": [
            {"routeId": "R-CS-CS", "routeLabel": "长沙→长沙", "cost": 760, "share": "34%", "status": "高成本"},
            {"routeId": "R-CS-WH", "routeLabel": "长沙→武汉", "cost": 510, "share": "23%", "status": "偏高"},
            {"routeId": "R-CS-GZ", "routeLabel": "长沙→广州", "cost": 430, "share": "17%", "status": "观察"},
            {"routeId": "R-CS-ZZ", "routeLabel": "长沙→郑州", "cost": 295, "share": "11%", "status": "稳定"},
            {"routeId": "R-CS-NC", "routeLabel": "长沙→南昌", "cost": 268, "share": "8%", "status": "稳定"},
            {"routeId": "R-CS-SY", "routeLabel": "长沙→邵阳", "cost": 236, "share": "7%", "status": "观察"},
        ],
        "PLANT-003": [
            {"routeId": "R-WH-WH", "routeLabel": "武汉→武汉", "cost": 410, "share": "27%", "status": "稳定"},
            {"routeId": "R-WH-ZZ", "routeLabel": "武汉→郑州", "cost": 360, "share": "20%", "status": "稳定"},
            {"routeId": "R-WH-SH", "routeLabel": "武汉→上海", "cost": 335, "share": "18%", "status": "观察"},
            {"routeId": "R-WH-GZ", "routeLabel": "武汉→广州", "cost": 298, "share": "14%", "status": "稳定"},
            {"routeId": "R-WH-HF", "routeLabel": "武汉→合肥", "cost": 246, "share": "11%", "status": "稳定"},
            {"routeId": "R-WH-CS", "routeLabel": "武汉→长沙", "cost": 225, "share": "10%", "status": "观察"},
        ],
        "PLANT-004": [
            {"routeId": "R-ZZ-XA", "routeLabel": "郑州→西安", "cost": 520, "share": "29%", "status": "偏高"},
            {"routeId": "R-ZZ-BJ", "routeLabel": "郑州→北京", "cost": 410, "share": "24%", "status": "观察"},
            {"routeId": "R-ZZ-SH", "routeLabel": "郑州→上海", "cost": 360, "share": "18%", "status": "稳定"},
            {"routeId": "R-ZZ-WH", "routeLabel": "郑州→武汉", "cost": 275, "share": "13%", "status": "稳定"},
            {"routeId": "R-ZZ-JN", "routeLabel": "郑州→济南", "cost": 248, "share": "9%", "status": "稳定"},
            {"routeId": "R-ZZ-TJ", "routeLabel": "郑州→天津", "cost": 221, "share": "7%", "status": "观察"},
        ],
        "PLANT-005": [
            {"routeId": "R-GZ-FS", "routeLabel": "广州→佛山", "cost": 610, "share": "33%", "status": "偏高"},
            {"routeId": "R-GZ-DG", "routeLabel": "广州→东莞", "cost": 470, "share": "22%", "status": "观察"},
            {"routeId": "R-GZ-CS", "routeLabel": "广州→长沙", "cost": 425, "share": "19%", "status": "观察"},
            {"routeId": "R-GZ-ZZ", "routeLabel": "广州→郑州", "cost": 350, "share": "15%", "status": "稳定"},
            {"routeId": "R-GZ-HZ", "routeLabel": "广州→惠州", "cost": 286, "share": "8%", "status": "稳定"},
            {"routeId": "R-GZ-ZH", "routeLabel": "广州→珠海", "cost": 264, "share": "6%", "status": "观察"},
        ],
    }
    plant_exceptions = {
        "PLANT-001": [
            {"id": "ALT-SH-001", "title": "上海→上海 / 运单 SH2406010021", "meta": "费用超标 +186.4%", "severity": "高风险", "amount": "¥82.4", "rate": "¥6,180/吨", "routeAvg": "¥3,920/吨", "date": "2026-03-18", "carrier": "东海干线物流"},
            {"id": "ALT-SH-002", "title": "上海→苏州 / 运单 SH2406010045", "meta": "费用超标 +92.8%", "severity": "中风险", "amount": "¥41.2", "rate": "¥4,880/吨", "routeAvg": "¥3,150/吨", "date": "2026-03-22", "carrier": "华东联运供应链"},
            {"id": "ALT-SH-003", "title": "上海→宁波 / 运单 SH2406010068", "meta": "临时加价 +63.5%", "severity": "中风险", "amount": "¥28.6", "rate": "¥4,260/吨", "routeAvg": "¥2,610/吨", "date": "2026-03-25", "carrier": "甬沪速运"},
            {"id": "ALT-SH-004", "title": "上海→杭州 / 运单 SH2406010074", "meta": "夜配异常 +41.9%", "severity": "观察", "amount": "¥16.8", "rate": "¥3,220/吨", "routeAvg": "¥2,270/吨", "date": "2026-03-27", "carrier": "杭申配送"},
        ],
        "PLANT-002": [
            {"id": "ALT-CS-001", "title": "长沙→长沙 / 运单 CS2406010110", "meta": "费用超标 +224.6%", "severity": "高风险", "amount": "¥105.6", "rate": "¥5,540/吨", "routeAvg": "¥2,980/吨", "date": "2026-03-14", "carrier": "湘捷同城物流"},
            {"id": "ALT-CS-002", "title": "长沙→武汉 / 运单 CS2406010131", "meta": "费用超标 +118.2%", "severity": "中风险", "amount": "¥56.8", "rate": "¥4,390/吨", "routeAvg": "¥2,970/吨", "date": "2026-03-21", "carrier": "中部快线运输"},
            {"id": "ALT-CS-003", "title": "长沙→南昌 / 运单 CS2406010138", "meta": "甩挂异常 +73.4%", "severity": "中风险", "amount": "¥33.5", "rate": "¥3,950/吨", "routeAvg": "¥2,280/吨", "date": "2026-03-23", "carrier": "赣湘联运"},
            {"id": "ALT-CS-004", "title": "长沙→邵阳 / 运单 CS2406010144", "meta": "低装载 +36.5%", "severity": "观察", "amount": "¥14.9", "rate": "¥2,980/吨", "routeAvg": "¥2,183/吨", "date": "2026-03-28", "carrier": "湘西南配送"},
        ],
        "PLANT-003": [
            {"id": "ALT-WH-001", "title": "武汉→上海 / 运单 WH2406010090", "meta": "费用超标 +28.4%", "severity": "观察", "amount": "¥12.3", "rate": "¥3,380/吨", "routeAvg": "¥2,980/吨", "date": "2026-03-12", "carrier": "长江联运"},
            {"id": "ALT-WH-002", "title": "武汉→合肥 / 运单 WH2406010104", "meta": "返程空驶 +19.6%", "severity": "观察", "amount": "¥8.7", "rate": "¥2,760/吨", "routeAvg": "¥2,308/吨", "date": "2026-03-18", "carrier": "皖鄂物流"},
            {"id": "ALT-WH-003", "title": "武汉→长沙 / 运单 WH2406010112", "meta": "加班配送 +24.1%", "severity": "观察", "amount": "¥9.4", "rate": "¥2,640/吨", "routeAvg": "¥2,127/吨", "date": "2026-03-26", "carrier": "江城快运"},
        ],
        "PLANT-004": [
            {"id": "ALT-ZZ-001", "title": "郑州→西安 / 运单 ZZ2406010049", "meta": "费用超标 +64.1%", "severity": "中风险", "amount": "¥25.1", "rate": "¥4,120/吨", "routeAvg": "¥3,040/吨", "date": "2026-03-17", "carrier": "豫陕干线物流"},
            {"id": "ALT-ZZ-002", "title": "郑州→北京 / 运单 ZZ2406010063", "meta": "待时费 +44.8%", "severity": "观察", "amount": "¥17.6", "rate": "¥3,620/吨", "routeAvg": "¥2,500/吨", "date": "2026-03-20", "carrier": "京豫专线"},
            {"id": "ALT-ZZ-003", "title": "郑州→济南 / 运单 ZZ2406010070", "meta": "回单异常 +31.2%", "severity": "观察", "amount": "¥11.3", "rate": "¥2,860/吨", "routeAvg": "¥2,180/吨", "date": "2026-03-29", "carrier": "鲁豫汽配物流"},
        ],
        "PLANT-005": [
            {"id": "ALT-GZ-001", "title": "广州→佛山 / 运单 GZ2406010088", "meta": "费用超标 +79.6%", "severity": "中风险", "amount": "¥31.6", "rate": "¥4,760/吨", "routeAvg": "¥3,180/吨", "date": "2026-03-19", "carrier": "华南配载服务"},
            {"id": "ALT-GZ-002", "title": "广州→东莞 / 运单 GZ2406010103", "meta": "费用超标 +51.8%", "severity": "观察", "amount": "¥18.9", "rate": "¥3,980/吨", "routeAvg": "¥2,880/吨", "date": "2026-03-23", "carrier": "岭南快运"},
            {"id": "ALT-GZ-003", "title": "广州→惠州 / 运单 GZ2406010109", "meta": "临配加急 +42.7%", "severity": "观察", "amount": "¥14.4", "rate": "¥3,360/吨", "routeAvg": "¥2,355/吨", "date": "2026-03-26", "carrier": "粤港直达"},
            {"id": "ALT-GZ-004", "title": "广州→珠海 / 运单 GZ2406010117", "meta": "装载不足 +38.9%", "severity": "观察", "amount": "¥13.7", "rate": "¥3,120/吨", "routeAvg": "¥2,246/吨", "date": "2026-03-30", "carrier": "珠三角协同物流"},
        ],
    }
    plant_carriers = {
        "PLANT-001": [
            {"id": "CAR-SH-001", "title": "#1 东海干线物流", "meta": "92.4 分 / A-", "score": "92.4 分", "grade": "A-", "volume": "6,820 单", "exceptionRate": "6.1%", "billingAccuracy": "97.4%", "returnRate": "96.8%", "onTimeRate": "94.9%"},
            {"id": "CAR-SH-002", "title": "#2 华东联运供应链", "meta": "89.8 分 / B+", "score": "89.8 分", "grade": "B+", "volume": "5,140 单", "exceptionRate": "7.8%", "billingAccuracy": "95.9%", "returnRate": "95.1%", "onTimeRate": "93.0%"},
            {"id": "CAR-SH-003", "title": "#3 甬沪速运", "meta": "87.6 分 / B", "score": "87.6 分", "grade": "B", "volume": "4,260 单", "exceptionRate": "8.9%", "billingAccuracy": "94.7%", "returnRate": "93.8%", "onTimeRate": "91.7%"},
            {"id": "CAR-SH-004", "title": "#4 杭申配送", "meta": "85.9 分 / B", "score": "85.9 分", "grade": "B", "volume": "3,980 单", "exceptionRate": "9.8%", "billingAccuracy": "93.2%", "returnRate": "92.6%", "onTimeRate": "90.9%"},
        ],
        "PLANT-002": [
            {"id": "CAR-CS-001", "title": "#1 湘捷同城物流", "meta": "90.6 分 / A-", "score": "90.6 分", "grade": "A-", "volume": "5,960 单", "exceptionRate": "8.4%", "billingAccuracy": "96.0%", "returnRate": "95.0%", "onTimeRate": "92.8%"},
            {"id": "CAR-CS-002", "title": "#2 中部快线运输", "meta": "88.3 分 / B+", "score": "88.3 分", "grade": "B+", "volume": "4,880 单", "exceptionRate": "9.6%", "billingAccuracy": "94.8%", "returnRate": "93.5%", "onTimeRate": "91.2%"},
            {"id": "CAR-CS-003", "title": "#3 赣湘联运", "meta": "86.7 分 / B", "score": "86.7 分", "grade": "B", "volume": "4,180 单", "exceptionRate": "10.4%", "billingAccuracy": "93.9%", "returnRate": "92.7%", "onTimeRate": "90.4%"},
            {"id": "CAR-CS-004", "title": "#4 湘西南配送", "meta": "85.2 分 / B", "score": "85.2 分", "grade": "B", "volume": "3,740 单", "exceptionRate": "11.1%", "billingAccuracy": "92.8%", "returnRate": "91.5%", "onTimeRate": "89.7%"},
        ],
        "PLANT-003": [
            {"id": "CAR-WH-001", "title": "#1 长江联运", "meta": "95.1 分 / A", "score": "95.1 分", "grade": "A", "volume": "6,240 单", "exceptionRate": "4.1%", "billingAccuracy": "98.2%", "returnRate": "97.6%", "onTimeRate": "96.3%"},
            {"id": "CAR-WH-002", "title": "#2 中原汽配物流", "meta": "93.6 分 / A", "score": "93.6 分", "grade": "A", "volume": "4,920 单", "exceptionRate": "4.8%", "billingAccuracy": "97.5%", "returnRate": "96.4%", "onTimeRate": "95.2%"},
            {"id": "CAR-WH-003", "title": "#3 皖鄂物流", "meta": "91.9 分 / A-", "score": "91.9 分", "grade": "A-", "volume": "4,180 单", "exceptionRate": "5.7%", "billingAccuracy": "96.7%", "returnRate": "95.6%", "onTimeRate": "93.9%"},
            {"id": "CAR-WH-004", "title": "#4 江城快运", "meta": "90.8 分 / A-", "score": "90.8 分", "grade": "A-", "volume": "3,860 单", "exceptionRate": "6.1%", "billingAccuracy": "95.9%", "returnRate": "94.8%", "onTimeRate": "93.2%"},
        ],
        "PLANT-004": [
            {"id": "CAR-ZZ-001", "title": "#1 豫陕干线物流", "meta": "91.4 分 / A-", "score": "91.4 分", "grade": "A-", "volume": "4,750 单", "exceptionRate": "6.7%", "billingAccuracy": "96.4%", "returnRate": "95.9%", "onTimeRate": "93.5%"},
            {"id": "CAR-ZZ-002", "title": "#2 中州配送服务", "meta": "89.9 分 / B+", "score": "89.9 分", "grade": "B+", "volume": "4,120 单", "exceptionRate": "7.4%", "billingAccuracy": "95.6%", "returnRate": "94.7%", "onTimeRate": "92.3%"},
            {"id": "CAR-ZZ-003", "title": "#3 京豫专线", "meta": "88.7 分 / B+", "score": "88.7 分", "grade": "B+", "volume": "3,940 单", "exceptionRate": "8.1%", "billingAccuracy": "94.8%", "returnRate": "94.1%", "onTimeRate": "91.5%"},
            {"id": "CAR-ZZ-004", "title": "#4 鲁豫汽配物流", "meta": "87.9 分 / B", "score": "87.9 分", "grade": "B", "volume": "3,580 单", "exceptionRate": "8.8%", "billingAccuracy": "94.1%", "returnRate": "93.4%", "onTimeRate": "90.8%"},
        ],
        "PLANT-005": [
            {"id": "CAR-GZ-001", "title": "#1 华南配载服务", "meta": "88.9 分 / B+", "score": "88.9 分", "grade": "B+", "volume": "5,280 单", "exceptionRate": "8.2%", "billingAccuracy": "95.1%", "returnRate": "94.2%", "onTimeRate": "92.0%"},
            {"id": "CAR-GZ-002", "title": "#2 岭南快运", "meta": "87.1 分 / B", "score": "87.1 分", "grade": "B", "volume": "4,660 单", "exceptionRate": "9.3%", "billingAccuracy": "94.0%", "returnRate": "93.6%", "onTimeRate": "90.8%"},
            {"id": "CAR-GZ-003", "title": "#3 粤港直达", "meta": "86.4 分 / B", "score": "86.4 分", "grade": "B", "volume": "4,120 单", "exceptionRate": "10.1%", "billingAccuracy": "93.5%", "returnRate": "92.9%", "onTimeRate": "90.1%"},
            {"id": "CAR-GZ-004", "title": "#4 珠三角协同物流", "meta": "85.8 分 / B", "score": "85.8 分", "grade": "B", "volume": "3,860 单", "exceptionRate": "10.6%", "billingAccuracy": "92.9%", "returnRate": "92.1%", "onTimeRate": "89.5%"},
        ],
    }

    def _period_chart(current: float, yoy: float, mom: float, title: str, color: str) -> dict[str, Any]:
        prev_year = round(current / (1 + yoy / 100), 1)
        prev_month = round(current / (1 + mom / 100), 1) if mom > -99 else current
        return {
            "title": title,
            "type": "bar",
            "labels": ["去年同期", "上月", "本月"],
            "series": [{"name": title, "color": color, "values": [prev_year, prev_month, current]}],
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

    def _build_insight_view(plant: dict[str, Any]) -> dict[str, Any]:
        routes = plant_routes[plant["plantId"]]
        quick_prompts = [
            f"为什么{plant['label']}本月运输成本突然升高？",
            f"{plant['label']}哪些线路拉高了整体成本？",
            f"和其他工厂对比，为什么{plant['label']}本月运输成本更高？",
        ]
        period_chart = _period_chart(plant["monthlyFreight"], plant["yoy"], plant["mom"], "单月运费对比", "#1bb7a6")
        route_chart = _route_chart(routes)
        summary_metrics = _plant_summary_items(plant)
        left_items = [
            {
                "id": f"REC-{plant['plantId']}-01",
                "title": f"{plant['label']} 本月成本分析",
                "meta": "今天 09:42",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"REC-{plant['plantId']}-01",
                    drawer_type="list",
                    drawer_title=f"{plant['label']} 本月成本分析",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']}"} for item in routes],
                    trend_data=[period_chart],
                    related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:3]],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "id": f"REC-{plant['plantId']}-02",
                "title": f"{plant['label']} 高成本线路复盘",
                "meta": "昨天 14:28",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"REC-{plant['plantId']}-02",
                    drawer_type="list",
                    drawer_title=f"{plant['label']} 高成本线路复盘",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 状态 {item['status']}"} for item in routes],
                    trend_data=[route_chart],
                    related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "id": f"REC-{plant['plantId']}-03",
                "title": f"{plant['label']} 环比波动说明",
                "meta": "今天 11:06",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"REC-{plant['plantId']}-03",
                    drawer_type="list",
                    drawer_title=f"{plant['label']} 环比波动说明",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": "环比", "value": f"{plant['mom']:+.1f}%"},
                        {"label": "同比", "value": f"{plant['yoy']:+.1f}%"},
                    ],
                    trend_data=[period_chart],
                    related_entities=[{"type": "plant", "label": plant["label"]}],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "id": f"REC-{plant['plantId']}-04",
                "title": f"{plant['label']} 装载率与单均运费联动",
                "meta": "本周 16:20",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"REC-{plant['plantId']}-04",
                    drawer_type="list",
                    drawer_title=f"{plant['label']} 装载率与单均运费联动",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": "装载率", "value": f"{plant['loadRate']}%"},
                        {"label": "单均运费", "value": f"¥{plant['avgFreight']:,}"},
                        {"label": "异常等级", "value": plant["anomalyLevel"]},
                    ],
                    trend_data=[period_chart, route_chart],
                    related_entities=[{"type": "plant", "label": plant["label"]}],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "id": f"REC-{plant['plantId']}-05",
                "title": f"{plant['label']} 成本结构拆解",
                "meta": "本周 09:05",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"REC-{plant['plantId']}-05",
                    drawer_type="list",
                    drawer_title=f"{plant['label']} 成本结构拆解",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']} / 状态 {item['status']}"}
                        for item in routes[:5]
                    ],
                    trend_data=[route_chart],
                    related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:5]],
                    suggested_questions=quick_prompts,
                ),
            },
        ]
        metric_cards = [
            {
                "label": "月度运费",
                "value": f"{plant['monthlyFreight']:.1f}万",
                "delta": f"{plant['mom']:+.1f}% 环比",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"{plant['plantId']}-metric-freight",
                    drawer_type="metric",
                    drawer_title="月度运费",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": "当前值", "value": f"{plant['monthlyFreight']:.1f}万"},
                        {"label": "同比", "value": f"{plant['yoy']:+.1f}%"},
                        {"label": "环比", "value": f"{plant['mom']:+.1f}%"},
                    ],
                    trend_data=[period_chart],
                    related_entities=[{"type": "plant", "label": plant["label"]}],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "label": "运单量",
                "value": f"{plant['orderVolume']:,}",
                "delta": f"{plant['yoy']:+.1f}% 同比",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"{plant['plantId']}-metric-volume",
                    drawer_type="metric",
                    drawer_title="运单量",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": "当月运单量", "value": f"{plant['orderVolume']:,}"},
                        {"label": "同比", "value": f"{plant['yoy']:+.1f}%"},
                    ],
                    trend_data=[],
                    related_entities=[{"type": "plant", "label": plant["label"]}],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "label": "单均运费",
                "value": f"¥{plant['avgFreight']:,}",
                "delta": f"{plant['anomalyLevel']} 异常等级",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"{plant['plantId']}-metric-unit",
                    drawer_type="metric",
                    drawer_title="单均运费",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[
                        {"label": "单均运费", "value": f"¥{plant['avgFreight']:,}"},
                        {"label": "异常等级", "value": plant["anomalyLevel"]},
                    ],
                    trend_data=[route_chart],
                    related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:2]],
                    suggested_questions=quick_prompts,
                ),
            },
            {
                "label": "装载率",
                "value": f"{plant['loadRate']}%",
                "delta": "当前工厂",
                "drawerPayload": _drawer_payload(
                    drawer_id=f"{plant['plantId']}-metric-load",
                    drawer_type="metric",
                    drawer_title="装载率",
                    plant=plant,
                    summary_metrics=summary_metrics,
                    detail_rows=[{"label": "装载率", "value": f"{plant['loadRate']}%"}],
                    trend_data=[],
                    related_entities=[{"type": "plant", "label": plant["label"]}],
                    suggested_questions=quick_prompts,
                ),
            },
        ]
        return {
            "leftPane": {"title": f"{plant['label']} 查询记录", "items": left_items, "selectedId": left_items[0]["id"]},
            "centerPane": {
                "metricCards": metric_cards,
                "charts": [
                    {
                        **period_chart,
                        "drawerPayload": _drawer_payload(
                            drawer_id=f"{plant['plantId']}-chart-period",
                            drawer_type="chart",
                            drawer_title="单月运费对比",
                            plant=plant,
                            summary_metrics=summary_metrics,
                            detail_rows=[
                                {"label": "去年同期", "value": "参见图表"},
                                {"label": "上月", "value": "参见图表"},
                                {"label": "本月", "value": f"{plant['monthlyFreight']:.1f}万"},
                            ],
                            trend_data=[period_chart],
                            related_entities=[{"type": "plant", "label": plant["label"]}],
                            suggested_questions=quick_prompts,
                        ),
                    },
                    {
                        **route_chart,
                        "drawerPayload": _drawer_payload(
                            drawer_id=f"{plant['plantId']}-chart-routes",
                            drawer_type="chart",
                            drawer_title="重点线路成本分布",
                            plant=plant,
                            summary_metrics=summary_metrics,
                            detail_rows=[{"label": item["routeLabel"], "value": f"成本 {item['cost']} / 占比 {item['share']}"} for item in routes],
                            trend_data=[route_chart],
                            related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes],
                            suggested_questions=quick_prompts,
                        ),
                    },
                ],
                "detailSections": [
                    {
                        "title": "工厂核心结论",
                        "items": summary_metrics + [
                            {"label": "高成本线路TOP1", "value": routes[0]["routeLabel"]},
                            {"label": "主要拖累因素", "value": "高成本短驳 + 临时加价"},
                        ],
                        "drawerPayload": _drawer_payload(
                            drawer_id=f"{plant['plantId']}-insight-core",
                            drawer_type="insight",
                            drawer_title="工厂核心结论",
                            plant=plant,
                            summary_metrics=summary_metrics,
                            detail_rows=summary_metrics + [
                                {"label": "高成本线路TOP1", "value": routes[0]["routeLabel"]},
                                {"label": "主要拖累因素", "value": "高成本短驳 + 临时加价"},
                            ],
                            trend_data=[period_chart],
                            related_entities=[{"type": "route", "label": item["routeLabel"]} for item in routes[:3]],
                            suggested_questions=quick_prompts,
                        ),
                    }
                ],
            },
            "quickPrompts": quick_prompts,
            "answerTemplates": {
                "default": {
                    "summary": f"{plant['label']}本月运输成本异常升高，主因更偏向单均运费抬升和高成本线路占比提高，而非单纯运单量增加。",
                    "metricComparisons": [
                        f"{plant['label']}当月运费{plant['monthlyFreight']:.1f}万，环比{plant['mom']:+.1f}%，说明本月成本压力继续上行。",
                        f"单均运费达到¥{plant['avgFreight']:,}，是当前工厂成本异常判断的关键指标。",
                    ],
                    "locationFindings": [
                        f"高成本线路集中在{routes[0]['routeLabel']}与{routes[1]['routeLabel']}，其中{routes[0]['routeLabel']}影响最大。",
                        f"{plant['label']}在五个工厂中属于成本波动更明显的一组。",
                    ],
                    "trendEvidence": [
                        f"单月对比图显示本月值高于上月与去年同期，环比{plant['mom']:+.1f}%，同比{plant['yoy']:+.1f}%。",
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


    def _build_alert_view(plant: dict[str, Any]) -> dict[str, Any]:
        exceptions = plant_exceptions[plant["plantId"]]
        primary = exceptions[0]
        quick_prompts = [
            f"{plant['label']}今天有哪些高风险异常运单？",
            f"{plant['label']}某条线路异常的主要原因是什么？",
            f"{plant['label']}异常是否高于其他工厂？",
        ]
        chart_payload = {
            "title": "异常单月偏离对比",
            "type": "bar",
            "labels": ["基线均价", "实际费率", "异常金额"],
            "series": [{"name": "异常偏离", "color": "#18a999", "values": [float(primary["routeAvg"].replace("¥", "").replace("/吨", "").replace(",", "")), float(primary["rate"].replace("¥", "").replace("/吨", "").replace(",", "")), float(primary["amount"].replace("¥", ""))]}],
        }
        return {
            "leftPane": {
                "title": f"{plant['label']} 异常运单",
                "items": [
                    {
                        "id": item["id"],
                        "title": item["title"],
                        "meta": item["meta"],
                        "drawerPayload": _drawer_payload(
                            drawer_id=item["id"],
                            drawer_type="list",
                            drawer_title=item["title"],
                            plant=plant,
                            summary_metrics=[{"label": "异常等级", "value": item["severity"]}, {"label": "异常金额", "value": item["amount"]}],
                            detail_rows=[{"label": "工厂", "value": plant["label"]}, {"label": "承运商", "value": item["carrier"]}, {"label": "发货日期", "value": item["date"]}, {"label": "实际费率", "value": item["rate"]}, {"label": "线路均价", "value": item["routeAvg"]}],
                            trend_data=[],
                            related_entities=[{"type": "route", "label": item["title"].split(" / ")[0]}],
                            suggested_questions=quick_prompts,
                        ),
                    }
                    for item in exceptions
                ],
                "selectedId": primary["id"],
            },
            "centerPane": {
                "metricCards": [
                    {"label": "异常数量", "value": str(len(exceptions)), "delta": plant["anomalyLevel"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-alert-count", drawer_type="metric", drawer_title="异常数量", plant=plant, summary_metrics=[{"label": "异常数量", "value": str(len(exceptions))}], detail_rows=[{"label": item["title"], "value": item["meta"]} for item in exceptions], trend_data=[], related_entities=[{"type": "exception", "label": item["title"]} for item in exceptions], suggested_questions=quick_prompts)},
                    {"label": "高风险事件", "value": "1 单" if exceptions else "0 单", "delta": primary["severity"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-alert-risk", drawer_type="metric", drawer_title="高风险事件", plant=plant, summary_metrics=[{"label": "重点异常", "value": primary["title"]}], detail_rows=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}], trend_data=[], related_entities=[{"type": "exception", "label": primary["title"]}], suggested_questions=quick_prompts)},
                    {"label": "异常金额", "value": primary["amount"], "delta": "重点排查", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-alert-amount", drawer_type="metric", drawer_title="异常金额", plant=plant, summary_metrics=[{"label": "异常金额", "value": primary["amount"]}], detail_rows=[{"label": "实际费率", "value": primary["rate"]}, {"label": "线路均价", "value": primary["routeAvg"]}], trend_data=[], related_entities=[{"type": "route", "label": primary["title"].split(" / ")[0]}], suggested_questions=quick_prompts)},
                    {"label": "线路均价", "value": primary["routeAvg"], "delta": primary["title"].split(" / ")[0], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-alert-routeavg", drawer_type="metric", drawer_title="线路均价", plant=plant, summary_metrics=[{"label": "线路均价", "value": primary["routeAvg"]}], detail_rows=[{"label": "异常线路", "value": primary["title"].split(" / ")[0]}, {"label": "实际费率", "value": primary["rate"]}], trend_data=[], related_entities=[{"type": "route", "label": primary["title"].split(" / ")[0]}], suggested_questions=quick_prompts)},
                ],
                "charts": [
                    {
                        **chart_payload,
                        "drawerPayload": _drawer_payload(
                            drawer_id=f"{plant['plantId']}-alert-chart",
                            drawer_type="chart",
                            drawer_title="异常单月偏离对比",
                            plant=plant,
                            summary_metrics=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}],
                            detail_rows=[{"label": "基线均价", "value": primary["routeAvg"]}, {"label": "实际费率", "value": primary["rate"]}, {"label": "异常金额", "value": primary["amount"]}],
                            trend_data=[chart_payload],
                            related_entities=[{"type": "exception", "label": primary["title"]}],
                            suggested_questions=quick_prompts,
                        ),
                    }
                ],
                "detailSections": [{
                    "title": "异常详情",
                    "items": [
                        {"label": "工厂", "value": plant["label"]},
                        {"label": "异常线路", "value": primary["title"].split(" / ")[0]},
                        {"label": "承运商", "value": primary["carrier"]},
                        {"label": "发货日期", "value": primary["date"]},
                    ],
                    "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-alert-detail", drawer_type="insight", drawer_title="异常详情", plant=plant, summary_metrics=[{"label": "异常等级", "value": primary["severity"]}, {"label": "异常金额", "value": primary["amount"]}], detail_rows=[{"label": "工厂", "value": plant["label"]}, {"label": "异常线路", "value": primary["title"].split(" / ")[0]}, {"label": "承运商", "value": primary["carrier"]}, {"label": "发货日期", "value": primary["date"]}, {"label": "实际费率", "value": primary["rate"]}, {"label": "线路均价", "value": primary["routeAvg"]}], trend_data=[], related_entities=[{"type": "exception", "label": primary["title"]}], suggested_questions=quick_prompts),
                }],
            },
            "quickPrompts": quick_prompts,
            "answerTemplates": {
                "default": {
                    "summary": f"{plant['label']}当前异常主要集中在少数高倍率超标运单，说明成本异常与局部线路风险叠加有关。",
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


    def _build_carrier_view(plant: dict[str, Any]) -> dict[str, Any]:
        carriers = plant_carriers[plant["plantId"]]
        primary = carriers[0]
        quick_prompts = [
            f"{plant['label']}哪些承运商绩效下降最快？",
            f"{plant['label']}某承运商低分的关键原因是什么？",
            f"{plant['label']}哪些线路拖累了承运商表现？",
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
                "title": f"{plant['label']} 承运商排名",
                "items": [
                    {
                        "id": item["id"],
                        "title": item["title"],
                        "meta": item["meta"],
                        "drawerPayload": _drawer_payload(
                            drawer_id=item["id"],
                            drawer_type="list",
                            drawer_title=item["title"],
                            plant=plant,
                            summary_metrics=[{"label": "综合评分", "value": item["score"]}, {"label": "异常率", "value": item["exceptionRate"]}],
                            detail_rows=[{"label": "服务运单量", "value": item["volume"]}, {"label": "对账准确率", "value": item["billingAccuracy"]}, {"label": "准时率", "value": item["onTimeRate"]}],
                            trend_data=[],
                            related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]}],
                            suggested_questions=quick_prompts,
                        ),
                    }
                    for item in carriers
                ],
                "selectedId": primary["id"],
            },
            "centerPane": {
                "metricCards": [
                    {"label": "综合评分", "value": primary["score"], "delta": primary["grade"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-score", drawer_type="metric", drawer_title="综合评分", plant=plant, summary_metrics=[{"label": "综合评分", "value": primary["score"]}, {"label": "等级", "value": primary["grade"]}], detail_rows=[{"label": "异常率", "value": primary["exceptionRate"]}, {"label": "对账准确率", "value": primary["billingAccuracy"]}], trend_data=[], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                    {"label": "服务运单量", "value": primary["volume"], "delta": plant["label"], "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-volume", drawer_type="metric", drawer_title="服务运单量", plant=plant, summary_metrics=[{"label": "服务运单量", "value": primary["volume"]}], detail_rows=[{"label": "工厂", "value": plant["label"]}], trend_data=[], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                    {"label": "异常率", "value": primary["exceptionRate"], "delta": "重点观察", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-exception", drawer_type="metric", drawer_title="异常率", plant=plant, summary_metrics=[{"label": "异常率", "value": primary["exceptionRate"]}], detail_rows=[{"label": "对账准确率", "value": primary["billingAccuracy"]}, {"label": "准时率", "value": primary["onTimeRate"]}], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]} for item in carriers], suggested_questions=quick_prompts)},
                    {"label": "对账准确率", "value": primary["billingAccuracy"], "delta": "当前承运商", "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-billing", drawer_type="metric", drawer_title="对账准确率", plant=plant, summary_metrics=[{"label": "对账准确率", "value": primary["billingAccuracy"]}], detail_rows=[{"label": "回单上传率", "value": primary["returnRate"]}, {"label": "准时率", "value": primary["onTimeRate"]}], trend_data=[], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                ],
                "charts": [
                    {**carrier_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-chart", drawer_type="chart", drawer_title="承运商异常率对比", plant=plant, summary_metrics=[{"label": "工厂", "value": plant["label"]}], detail_rows=[{"label": item["title"].split(" ", 1)[1], "value": item["exceptionRate"]} for item in carriers], trend_data=[carrier_chart], related_entities=[{"type": "carrier", "label": item["title"].split(" ", 1)[1]} for item in carriers], suggested_questions=quick_prompts)},
                    {**kpi_chart, "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-kpi", drawer_type="chart", drawer_title="工厂服务 KPI 对比", plant=plant, summary_metrics=[{"label": "回单上传率", "value": primary["returnRate"]}, {"label": "对账准确率", "value": primary["billingAccuracy"]}, {"label": "准时率", "value": primary["onTimeRate"]}], detail_rows=[{"label": "承运商", "value": primary["title"].split(" ", 1)[1]}], trend_data=[kpi_chart], related_entities=[{"type": "carrier", "label": primary["title"].split(" ", 1)[1]}], suggested_questions=quick_prompts)},
                ],
                "detailSections": [
                    {
                        "title": "Top 路线",
                        "items": [
                            {"label": plant_routes[plant["plantId"]][0]["routeLabel"], "value": f"{plant_routes[plant['plantId']][0]['share']} / 高成本影响"},
                            {"label": plant_routes[plant["plantId"]][1]["routeLabel"], "value": f"{plant_routes[plant['plantId']][1]['share']} / 主要服务线"},
                            {"label": plant_routes[plant["plantId"]][2]["routeLabel"], "value": f"{plant_routes[plant['plantId']][2]['share']} / 次级波动线"},
                        ],
                        "drawerPayload": _drawer_payload(drawer_id=f"{plant['plantId']}-carrier-toproutes", drawer_type="insight", drawer_title="Top 路线", plant=plant, summary_metrics=[{"label": "工厂", "value": plant["label"]}], detail_rows=[{"label": route["routeLabel"], "value": f"占比 {route['share']} / 成本 {route['cost']}"} for route in plant_routes[plant["plantId"]][:3]], trend_data=[], related_entities=[{"type": "route", "label": route["routeLabel"]} for route in plant_routes[plant["plantId"]][:3]], suggested_questions=quick_prompts),
                    }
                ],
            },
            "quickPrompts": quick_prompts,
            "answerTemplates": {
                "default": {
                    "summary": f"{plant['label']}的承运商表现出现分化，异常率和核心线路表现是拉开评分差距的关键因素。",
                    "metricComparisons": [
                        f"{primary['title'].split(' ', 1)[1]}异常率为{primary['exceptionRate']}，已高于稳定工厂承运商常见水平。",
                        f"对账准确率{primary['billingAccuracy']}与回单上传率{primary['returnRate']}存在改善空间。",
                    ],
                    "locationFindings": [
                        f"{plant_routes[plant['plantId']][0]['routeLabel']}是最拖累{plant['label']}承运商表现的核心线路。",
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


    return {
        "datasetVersion": dataset_version,
        "filterOptions": {
            "periods": ["2026-03"],
            "plants": plants,
            "routesByPlant": {
                plant_id: [{"value": item["routeId"], "label": item["routeLabel"]} for item in routes]
                for plant_id, routes in plant_routes.items()
            },
            "suppliersByPlant": {
                plant_id: [{"value": item["id"], "label": item["title"].split(" ", 1)[1]} for item in carriers]
                for plant_id, carriers in plant_carriers.items()
            },
        },
        "plants": plants,
        "plantBenchmarks": plant_benchmarks,
        "defaultPlantByAgent": {
            "insight": "PLANT-001",
            "alert": "PLANT-002",
            "carrier-performance": "PLANT-005",
        },
        "agents": [
            {
                "key": "insight",
                "label": "数据洞察 Agent",
                "description": "围绕工厂成本、线路结构和同比/环比表现做分析。",
                "intro": "默认聚焦当前工厂的单月成本异常；只有明确要求时才跨工厂对比。",
                "viewsByPlant": {item["plantId"]: _build_insight_view(item) for item in plant_benchmarks},
            },
            {
                "key": "alert",
                "label": "异常预警 Agent",
                "description": "聚焦当前工厂的异常运单、超标线路和风险定位。",
                "intro": "优先回答当前工厂的高风险异常；不会自动扩展到其他工厂。",
                "viewsByPlant": {item["plantId"]: _build_alert_view(item) for item in plant_benchmarks},
            },
            {
                "key": "carrier-performance",
                "label": "承运商绩效 Agent",
                "description": "聚焦服务当前工厂的承运商排名、KPI 和表现波动。",
                "intro": "默认围绕当前工厂的服务承运商解释绩效变化，证据不足时直接提示信息不足。",
                "viewsByPlant": {item["plantId"]: _build_carrier_view(item) for item in plant_benchmarks},
            },
        ],
    }


def _needs_ai_prediction_workspace_refresh(workspace: dict[str, Any]) -> bool:
    if not workspace:
        return True
    if workspace.get("datasetVersion") != "2026-04-18-business-data-v2":
        return True
    plants = workspace.get("plants")
    if not isinstance(plants, list) or len(plants) < 5:
        return True
    filter_options = workspace.get("filterOptions", {})
    if len(filter_options.get("plants", [])) < 5:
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
        if not first_view.get("leftPane", {}).get("items"):
            return True
        if "drawerPayload" not in first_view["leftPane"]["items"][0]:
            return True
    routes_by_plant = workspace.get("filterOptions", {}).get("routesByPlant", {})
    if any(len(routes) < 6 for routes in routes_by_plant.values()):
        return True
    suppliers_by_plant = workspace.get("filterOptions", {}).get("suppliersByPlant", {})
    if any(len(suppliers) < 4 for suppliers in suppliers_by_plant.values()):
        return True
    return False


from .ai_prediction_seed_data import (  # noqa: E402
    build_ai_prediction_workspace as _build_ai_prediction_workspace_override,
    needs_ai_prediction_workspace_refresh as _needs_ai_prediction_workspace_refresh_override,
)
from .ai_business_board_seed_data import (  # noqa: E402
    build_ai_business_board_workspace as _build_ai_business_board_workspace_override,
    needs_ai_business_board_workspace_refresh as _needs_ai_business_board_workspace_refresh_override,
)

default_ai_prediction_workspace = _build_ai_prediction_workspace_override
_needs_ai_prediction_workspace_refresh = _needs_ai_prediction_workspace_refresh_override
default_ai_business_board_workspace = _build_ai_business_board_workspace_override
_needs_ai_business_board_workspace_refresh = _needs_ai_business_board_workspace_refresh_override


def default_user_profiles() -> list[dict[str, Any]]:
    return [
        {
            "userId": "planner-1",
            "name": "John Doe",
            "email": "john.doe@yanfeng.com",
            "role": Role.LOGISTICS_PLANNER.value,
            "password": DEFAULT_PASSWORD,
            "status": "active",
            "department": "Logistics Planning",
        },
        {
            "userId": "finance-1",
            "name": "Jane Smith",
            "email": "jane.smith@yanfeng.com",
            "role": Role.FINANCE.value,
            "password": DEFAULT_PASSWORD,
            "status": "active",
            "department": "Finance",
        },
        {
            "userId": "procurement-1",
            "name": "Mike Wang",
            "email": "mike.wang@yanfeng.com",
            "role": Role.PROCUREMENT.value,
            "password": DEFAULT_PASSWORD,
            "status": "active",
            "department": "Procurement",
        },
        {
            "userId": "plant-1",
            "name": "Sarah Chen",
            "email": "sarah.chen@yanfeng.com",
            "role": Role.PLANT_LOGISTICS.value,
            "password": DEFAULT_PASSWORD,
            "status": "active",
            "department": "Plant Logistics",
        },
        {
            "userId": "admin-1",
            "name": "Admin User",
            "email": "admin@yanfeng.com",
            "role": Role.ADMIN.value,
            "password": DEFAULT_PASSWORD,
            "status": "active",
            "department": "IT",
        },
    ]


def default_order_specs() -> list[dict[str, Any]]:
    return [
        {
            "order_id": "8160202602200007A",
            "trip_no": "8160202602200007A",
            "contract_id": "CTR-2026-001",
            "supplier_id": "9080123",
            "planned_quantity": 500,
            "requested_currency": "USD",
            "pickup_date": "2026-03-12",
            "extras": {
                "orderType": "OUT",
                "carrierId": "9080123",
                "carrierName": "DOSG Rentals S.A.de C.V.",
                "requesterEmail": "john.doe@yanfeng.com",
                "routeDesc": "Adient Derrama",
                "fromCity": "Detroit",
                "toCity": "Monterrey",
                "trailerType": "53ft",
                "direction": "Outbound",
                "pickupDate": "2026-03-12",
                "createTime": "2026-03-10 09:30:00",
                "deliveryQty": 480,
                "packagingType": "Pallets",
                "workflowStage": "approved",
                "invoiceAmount": 512.0,
            },
        },
        {
            "order_id": "8160202602210008B",
            "trip_no": "8160202602210008B",
            "contract_id": "CTR-2026-032",
            "supplier_id": "9080097",
            "planned_quantity": 300,
            "requested_currency": "EUR",
            "pickup_date": "2026-03-13",
            "extras": {
                "orderType": "OUT",
                "carrierId": "9080097",
                "carrierName": "Tucker GmbH",
                "requesterEmail": "jane.smith@yanfeng.com",
                "routeDesc": "Magna Seating",
                "fromCity": "Shanghai",
                "toCity": "Detroit",
                "trailerType": "40ft",
                "direction": "Inbound",
                "pickupDate": "2026-03-13",
                "createTime": "2026-03-11 14:20:00",
                "deliveryQty": 278,
                "packagingType": "Cartons",
                "workflowStage": "approval_pending",
                "invoiceAmount": 420.0,
            },
        },
        {
            "order_id": "8160202602190006C",
            "trip_no": "8160202602190006C",
            "contract_id": "CTR-2026-041",
            "supplier_id": "9066666",
            "planned_quantity": 750,
            "requested_currency": "EUR",
            "pickup_date": "2026-03-08",
            "extras": {
                "orderType": "IN",
                "carrierId": "9066666",
                "carrierName": "Axes Computers S.R.O.",
                "requesterEmail": "mike.wang@yanfeng.com",
                "routeDesc": "Lear Corporation",
                "fromCity": "Mexico City",
                "toCity": "Detroit",
                "trailerType": "53ft",
                "direction": "Outbound",
                "pickupDate": "2026-03-08",
                "createTime": "2026-03-06 10:15:00",
                "deliveryQty": 745,
                "packagingType": "Rolls",
                "workflowStage": "loading_confirmed",
                "invoiceAmount": 0.0,
            },
        },
        {
            "order_id": "8160202602180005D",
            "trip_no": "8160202602180005D",
            "contract_id": "CTR-2026-001",
            "supplier_id": "9080123",
            "planned_quantity": 420,
            "requested_currency": "USD",
            "pickup_date": "2026-03-05",
            "extras": {
                "orderType": "OUT",
                "carrierId": "9080123",
                "carrierName": "DOSG Rentals S.A.de C.V.",
                "requesterEmail": "sarah.chen@yanfeng.com",
                "routeDesc": "Adient Derrama",
                "fromCity": "Detroit",
                "toCity": "Monterrey",
                "trailerType": "53ft",
                "direction": "Outbound",
                "pickupDate": "2026-03-05",
                "createTime": "2026-03-03 16:45:00",
                "deliveryQty": 0,
                "packagingType": "Bulk",
                "workflowStage": "created",
                "invoiceAmount": 0.0,
            },
        },
        {
            "order_id": "8160202602170004E",
            "trip_no": "8160202602170004E",
            "contract_id": "CTR-2026-015",
            "supplier_id": "9080156",
            "planned_quantity": 200,
            "requested_currency": "USD",
            "pickup_date": "2026-03-04",
            "extras": {
                "orderType": "OUT",
                "carrierId": "9080156",
                "carrierName": "CARGO BASE Logistics Inc.",
                "requesterEmail": "tom.liu@yanfeng.com",
                "routeDesc": "Mexico City → Houston",
                "fromCity": "Mexico City",
                "toCity": "Houston",
                "trailerType": "48ft",
                "direction": "Inbound",
                "pickupDate": "2026-03-04",
                "createTime": "2026-03-02 11:30:00",
                "deliveryQty": 190,
                "packagingType": "Pallets",
                "workflowStage": "tolerance_checked",
                "invoiceAmount": 310.0,
            },
        },
    ]


def ensure_seeded(service: BackboneService, store: SupplementalStateStore) -> None:
    store.ensure_defaults(
        {
            "suppliers": default_suppliers(),
            "contracts": default_contracts(),
            "user_profiles": default_user_profiles(),
            "language_entries": default_language_entries(),
            "ai_tasks": default_ai_tasks(),
            "ai_prediction_workspace": default_ai_prediction_workspace(),
            "ai_business_board_workspace": default_ai_business_board_workspace(),
            "order_extras": {},
        }
    )
    if _needs_ai_prediction_workspace_refresh(store.get_ai_prediction_workspace()):
        store.upsert_ai_prediction_workspace(default_ai_prediction_workspace())
    if _needs_ai_business_board_workspace_refresh(store.get_ai_business_board_workspace()):
        store.upsert_ai_business_board_workspace(default_ai_business_board_workspace())
    if _needs_language_entries_refresh(store.get_language_entries()):
        store.upsert_language_entries(default_language_entries())

    if not service.users:
        for profile in store.get_user_profiles():
            role = Role(profile["role"])
            kwargs: dict[str, Any] = {
                "user_id": profile["userId"],
                "role": role,
            }
            if role is Role.ADMIN:
                service.register_user_context(UserContext(**kwargs))
                continue
            allowed_plants = {"PLANT-001", "PLANT-002", "PLANT-003", "PLANT-004", "PLANT-005"}
            allowed_bu = {"BU01", "BU02"}
            allowed_suppliers = {supplier["supplierId"] for supplier in store.get_suppliers()}
            approval_groups = frozenset()
            if role is Role.FINANCE:
                approval_groups = frozenset({"finance"})
            elif role is Role.PROCUREMENT:
                approval_groups = frozenset({"procurement"})
            service.register_user_context(
                UserContext(
                    **kwargs,
                    allowed_plants=frozenset(allowed_plants),
                    allowed_bu=frozenset(allowed_bu),
                    allowed_suppliers=frozenset(allowed_suppliers),
                    approval_groups=approval_groups,
                )
            )

    if not service.suppliers:
        for supplier in store.get_suppliers():
            service.register_supplier_reference(
                SupplierReference(
                    supplier_id=supplier["supplierId"],
                    version=1,
                    effective_date=supplier["effectiveDate"],
                    quality_status="approved",
                    default_currency=supplier["currency"],
                )
            )

    if not service.contracts:
        for contract in store.get_contracts():
            service.register_contract_reference(
                ContractReference(
                    contract_id=contract["contractId"],
                    version=1,
                    route_id=contract["routeId"],
                    supplier_id=contract["supplierId"],
                    plant_id=contract["plantId"],
                    business_unit=contract["bu"],
                    effective_date=contract["budgetStartDate"],
                    currency_basis=contract["currency"],
                    rate_basis=contract["rateBasis"],
                )
            )

    if not service.tolerance_rules:
        for rule_id, scope_value, threshold in (
            ("TOL-ROUTE-DET", "ROUTE-DET-MTR", 10.0),
            ("TOL-ROUTE-MEX", "ROUTE-MEX-HOU", 8.0),
            ("TOL-GLOBAL", "GLOBAL", 5.0),
        ):
            scope = ToleranceScope.GLOBAL if scope_value == "GLOBAL" else ToleranceScope.ROUTE
            service.register_tolerance_rule(
                ToleranceRule(
                    rule_id=rule_id,
                    scope=scope,
                    scope_value=scope_value,
                    tolerance_type=ToleranceType.PERCENTAGE,
                    threshold_value=threshold,
                    priority=1,
                )
            )

    if service.orders:
        return

    planner = service.users["planner-1"]
    finance = service.users["finance-1"]
    procurement = service.users["procurement-1"]
    plant = service.users["plant-1"]

    for spec in default_order_specs():
        contract = service.contracts[spec["contract_id"]]
        order = service.create_order(
            planner,
            order_input=_order_input_from_spec(spec, contract["contractId"] if isinstance(contract, dict) else None),
            contract_id=spec["contract_id"],
            supplier_id=spec["supplier_id"],
        )
        store.set_order_extra(order.order_id, spec["extras"])
        stage = spec["extras"]["workflowStage"]
        if stage == "created":
            continue

        file_record, job = service.create_file_and_job(
            plant,
            kind=FileKind.LOADING_RATE,
            owner_entity_id=order.order_id,
            filename=f"{order.order_id}-loading.png",
            provider="cv-stub",
            callback_key=f"cb-load-{order.order_id}",
        )
        record = service.begin_loading_rate_record(order.order_id, file_record.file_id, job.job_id)
        service.complete_loading_rate_job(record.record_id, ai_result=max(65, min(98, order.planned_quantity // 6)), callback_key=f"cb-load-{order.order_id}")
        service.confirm_loading_rate(
            plant,
            record.record_id,
            confirmed_result=max(65, min(98, order.planned_quantity // 6)),
            expected_version=1,
        )
        if stage == "loading_confirmed":
            continue

        invoice_file, invoice_job = service.create_file_and_job(
            finance,
            kind=FileKind.INVOICE,
            owner_entity_id=order.order_id,
            filename=f"{order.order_id}-invoice.pdf",
            provider="ocr-stub",
            callback_key=f"cb-invoice-{order.order_id}",
        )
        invoice = service.begin_invoice(
            InvoiceInput(
                invoice_id=f"INV-{order.order_id[-5:]}",
                order_id=order.order_id,
                amount_total=float(spec["extras"]["invoiceAmount"] or order.planned_quantity),
                currency=order.requested_currency,
            ),
            invoice_file.file_id,
            invoice_job.job_id,
        )
        service.parse_invoice_job(
            invoice.invoice_id,
            parsed_payload={
                "invoiceNo": invoice.invoice_id,
                "invoiceDate": spec["extras"]["pickupDate"],
                "vendorName": spec["extras"]["carrierName"],
                "currency": order.requested_currency,
                "totalAmount": float(spec["extras"]["invoiceAmount"] or order.planned_quantity),
            },
            callback_key=f"cb-invoice-{order.order_id}",
        )
        service.match_invoice(invoice.invoice_id)
        service.evaluate_tolerance(invoice.invoice_id)
        if stage == "tolerance_checked":
            continue

        approval = service.submit_approval(finance, invoice.invoice_id)
        if stage == "approval_pending":
            continue
        service.decide_approval(
            finance,
            approval.approval_id,
            action=ApprovalAction.TRANSFER,
            transfer_to="procurement-1",
            note="Routing to procurement for final approval",
            expected_version=1,
        )
        service.decide_approval(
            procurement,
            approval.approval_id,
            action=ApprovalAction.APPROVE,
            note="Approved during seed bootstrap",
            expected_version=2,
        )


def _order_input_from_spec(spec: dict[str, Any], _: str | None = None):
    contract = next(item for item in default_contracts() if item["contractId"] == spec["contract_id"])
    from gtms_backbone import OrderInput

    return OrderInput(
        order_id=spec["order_id"],
        trip_no=spec["trip_no"],
        plant_id=contract["plantId"],
        business_unit=contract["bu"],
        route_id=contract["routeId"],
        supplier_id=spec["supplier_id"],
        requested_currency=spec["requested_currency"],
        planned_quantity=spec["planned_quantity"],
    )


def user_profile_map(store: SupplementalStateStore) -> dict[str, dict[str, Any]]:
    return {profile["userId"]: profile for profile in store.get_user_profiles()}
