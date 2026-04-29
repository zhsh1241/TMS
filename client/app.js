const SESSION_KEY = "gtms_demo_session";
const UI_KEY = "gtms_demo_ui";
const AI_PREDICTION_AGENT_KEYS = ["insight", "alert", "carrier-performance"];
const AI_PREDICTION_DEFAULT_PLANT = {
  insight: "PLANT-001",
  alert: "PLANT-002",
  "carrier-performance": "PLANT-005",
};

const state = {
  session: loadSession(),
  ui: loadUi(),
  bootstrap: null,
  masterDataViews: {},
  orderView: { filters: {} },
  loadingRateView: { filters: {} },
  invoiceView: { filters: {} },
  approvalView: { filters: {} },
  aiTaskView: { filters: {} },
  aiBusinessBoardView: {
    filters: { period: "2026-03", plantId: "PLANT-001", domain: "cost-insight" },
    sessionId: "",
    boardRevision: 0,
    draftQuestion: "",
    conversation: [],
    recentChanges: [],
    isLoading: false,
    lastData: null,
  },
  aiPredictionView: {
    activeAgent: "insight",
    byAgent: {},
  },
  aiPredictionModal: {
    open: false,
    payload: null,
    activeTab: "summary",
  },
  routingRecommendationView: {
    filters: {},
    selectedOrderIds: [],
    dynamicParams: { trafficIndex: "1.02", carrierAvailableCapacity: "{}", vehicleCapacityByType: "{}" },
    currentRecommendation: null,
    currentAudit: [],
  },
};

function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
  } catch {
    return null;
  }
}

function saveSession(session) {
  state.session = session;
  localStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

function loadUi() {
  try {
    return { sidebarCollapsed: false, language: "zh-CN", ...(JSON.parse(localStorage.getItem(UI_KEY) || "null") || {}) };
  } catch {
    return { sidebarCollapsed: false, language: "zh-CN" };
  }
}

function saveUi() {
  localStorage.setItem(UI_KEY, JSON.stringify(state.ui));
}

function toggleSidebar() {
  state.ui.sidebarCollapsed = !state.ui.sidebarCollapsed;
  saveUi();
  render();
}

function clearSession() {
  state.session = null;
  state.bootstrap = null;
  localStorage.removeItem(SESSION_KEY);
}

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");
  if (state.session?.user?.userId) {
    headers.set("X-GTMS-User", state.session.user.userId);
  }
  const response = await fetch(path, {
    ...options,
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({ detail: "Request failed" }));
    throw new Error(payload.detail || "Request failed");
  }
  return response.json();
}

async function ensureBootstrap() {
  if (!state.session) return null;
  if (!state.bootstrap) {
    state.bootstrap = await api("/api/bootstrap");
  }
  return state.bootstrap;
}

function navigate(path) {
  history.pushState({}, "", path);
  render();
}

function setApp(html) {
  document.getElementById("app").innerHTML = html;
  translateRenderedUi(document.getElementById("app"));
}

function initials(name = "") {
  return (name || "GT")
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || "")
    .join("") || "GT";
}

const DISPLAY_TEXT = {
  Completed: "已完成",
  "In Approval": "审批中",
  Accepted: "已接收",
  Pending: "待处理",
  "Pending Review": "待复核",
  "For Settlement": "待结算",
  Exception: "异常",
  Outbound: "出厂",
  Inbound: "入厂",
  approved: "已批准",
  rejected: "已驳回",
  routed: "流转中",
  transferred: "已转交",
  queued: "排队中",
  in_progress: "进行中",
  completed: "已完成",
  recognized: "已识别",
  manual_review_required: "请人工处理",
  confirmed: "已确认",
  processing: "处理中",
  tolerance_checked: "已完成校验",
  submitted_for_approval: "已提交审批",
  within_tolerance: "容差内",
  exceeds_tolerance: "超出容差",
  pending: "待处理",
  active: "启用",
  inactive: "停用",
  finance: "财务",
  procurement: "采购",
  logistics_planner: "物流计划员",
  plant_logistics: "工厂物流",
  admin: "管理员",
  material_manager: "物料经理",
  percentage: "百分比",
  fixed: "固定值",
  route: "路线",
  supplier: "供应商",
  plant: "工厂",
  global: "全局",
  root_cause_analysis: "根因分析",
  trend_forecast: "趋势预测",
  anomaly_drilldown: "异常钻取",
  kpi_review: "KPI复盘",
  auto: "自动路由",
  manual: "手动指定",
};

const UI_TEXT_FALLBACKS = {
  "en-US": {
    "AI业务看板": "AI Business Board",
    "AI 看板助手": "AI Board Assistant",
    "AI看板助手": "AI Board Assistant",
    "在明确业务范围内，用自然语言生成并迭代 GTMS 业务看板。": "Use natural language within an explicit business scope to generate and iterate GTMS business boards.",
    "业务域": "Business Domain",
    "当前看板上下文": "Current Board Context",
    "看板结构": "Board Structure",
    "最近变更": "Recent Changes",
    "先在右侧输入需求，模型会为你生成页面。": "Enter your request on the right and the model will generate the page.",
    "请描述你想要生成或调整的业务看板": "Describe the business board you want to generate or adjust",
    "业务看板": "Business Board",
    "当前范围": "Current Scope",
    "当前筛选范围": "Current Filter Scope",
    "暂无变更": "No changes yet",
    "尚未生成模块": "No modules generated yet",
    "暂无明细": "No details available",
    "暂无数据": "No data available",
    "暂无关联对象": "No related entities",
    "暂无趋势数据": "No trend data",
    "暂无分析建议": "No analysis suggestions",
    "继续分析：": "Continue analysis:",
    "摘要": "Summary",
    "关联对象": "Related Entities",
    "数据明细": "Data Details",
    "趋势与关联": "Trends & Relations",
    "分析明细": "Analysis Details",
    "明细数据": "Detail Data",
    "Drilldown": "Drilldown",
    "记录列表": "Record List",
    "当前工厂": "Current Plant",
    "正在分析...": "Analyzing...",
    "正在生成业务看板...": "Generating business board...",
    "生成中...": "Generating...",
    "生成看板": "Generate Board",
    "业务用户": "Business User",
    "当前为降级回答：模型服务不可用或未配置，已回退到本地模板分析。": "Fallback response: model service is unavailable or not configured, so local template analysis is being used.",
    "当前证据不足：系统已阻止模型做高风险推断，请补充更多明细或趋势数据。": "Insufficient evidence: the system blocked high-risk inference. Please provide more detail or trend data.",
    "当前证据不足：系统已阻止高风险推断，请缩小范围或补充更明确的问题。": "Insufficient evidence: the system blocked high-risk inference. Please narrow the scope or provide a clearer question.",
    "推荐中心": "Recommendation Center",
    "多运单拼车排线推荐，先保交付时效，再比较单位运输成本；首版保留人工确认决策。": "Multi-order consolidation and route recommendations prioritize delivery commitments before unit-cost comparison; the first release keeps manual confirmation.",
    "生成推荐": "Generate Recommendation",
    "刷新审计": "Refresh Audit",
    "动态参数": "Dynamic Parameters",
    "关键字": "Keyword",
    "状态": "Status",
    "方向": "Direction",
    "运单选择": "Order Selection",
    "候选方案": "Candidates",
    "尚未生成推荐": "No recommendation generated yet",
    "已生成执行单：": "Execution document generated:",
    "采纳": "Accept",
    "Override": "Override",
    "暂无推荐，请先选择运单并生成推荐。": "No recommendation yet. Select orders and generate a recommendation first.",
    "审计记录": "Audit Records",
    "暂无审计记录": "No audit records",
    "执行单与派车单": "Execution Documents & Dispatch Sheets",
    "统一执行编组模板": "Unified Execution Grouping Template",
    "执行编组": "Execution Grouping",
    "查看采纳路径推荐后生成的执行单、来源推荐与挂靠原运单。": "View execution documents generated after accepting routing recommendations, including source recommendations and attached orders.",
    "执行单列表": "Execution Document List",
    "详情查看": "Detail View",
    "首版仅提供只读详情，展示溯源、关联运单与执行段。": "The first release provides read-only details showing traceability, related orders, and execution legs.",
    "执行单摘要": "Execution Summary",
    "执行段": "Execution Legs",
    "运单号 / 承运商 / 路线": "Order No. / Carrier / Route",
    "运单详情": "Order Details",
    "按统一创建模板录入运单基础信息、承运关系与执行计划。": "Enter order basics, carrier relationship, and execution plan with the unified creation template.",
    "创建后会立即进入运单、装载率、发票与审批后续流程。": "After creation, the order immediately enters loading-rate, invoice, and approval follow-up workflows.",
    "业务快照": "Business Snapshot",
    "活动轨迹": "Activity Timeline",
    "暂无活动": "No activity yet",
    "识别上传": "Recognition Upload",
    "上传图片": "Upload Image",
    "上传并识别": "Upload and Recognize",
    "查看证据": "View Evidence",
    "识别摘要": "Recognition Summary",
    "识别结果": "Recognition Result",
    "校验结果": "Validation Result",
    "校验与审批": "Validation & Approval",
    "尚未提交审批": "Not submitted for approval",
    "发票上传": "Invoice Upload",
    "上传并解析": "Upload and Parse",
    "审批号": "Approval ID",
    "审批状态": "Approval Status",
    "当前环节": "Current Step",
    "差异金额": "Difference Amount",
    "已处理": "Processed",
    "批准": "Approve",
    "转交": "Transfer",
    "任务标题": "Task Title",
    "任务状态": "Task Status",
    "负责人": "Owner",
    "更新时间": "Updated At",
    "业务详情": "Business Details",
    "返回列表": "Back to List",
    "提交审批": "Submit for Approval",
    "识别列表": "Recognition List",
    "结算列表": "Settlement List",
    "审批列表": "Approval List",
    "任务列表": "Task List",
    "基础信息": "Basic Information",
    "合同与承运": "Contract & Carrier",
    "路线与时间": "Route & Timing",
    "运单号": "Order No.",
    "计划量": "Planned Quantity",
    "业务单元": "Business Unit",
    "合同": "Contract",
    "供应商": "Supplier",
    "承运商名称": "Carrier Name",
    "币种": "Currency",
    "路线ID": "Route ID",
    "路线描述": "Route Description",
    "运输方向": "Transport Direction",
    "提货日期": "Pickup Date",
    "起始城市": "Origin City",
    "目的城市": "Destination City",
    "包装类型": "Packaging Type",
    "拖车类型": "Trailer Type",
    "关联运单": "Related Order",
    "总金额": "Total Amount",
    "业务快照": "Business Snapshot",
    "识别上传": "Recognition Upload",
    "发票上传": "Invoice Upload",
    "当前环节": "Current Step",
    "审批号": "Approval ID",
    "审批状态": "Approval Status",
    "记录列表": "Record List",
    "结算列表": "Settlement List",
    "发票详情": "Invoice Details",
    "动作": "Action",
    "操作者": "Operator",
    "名称": "Name",
    "值": "Value",
    "字段": "Field",
    "类型": "Type",
    "说明": "Description",
    "日期": "Date",
    "时间": "Time",
    "明细": "Details",
    "承运商": "Carrier",
    "路线": "Route",
    "状态与组织": "Status & Organization",
    "财务与期间": "Finance & Period",
    "说明信息": "Notes",
    "区域": "Region",
    "国家": "Country",
    "城市": "City",
    "省州": "Province/State",
    "公司代码": "Company Code",
    "生效日期": "Effective Date",
    "生效期间": "Effective Window",
    "对账准确率": "Billing Accuracy",
    "准时率": "On-time Rate",
    "回单上传率": "POD Upload Rate",
    "异常率": "Exception Rate",
    "异常金额": "Exception Amount",
    "异常等级": "Exception Level",
    "单位成本": "Unit Cost",
    "利用率": "Utilization",
    "来源推荐": "Source Recommendation",
    "来源候选": "Source Candidate",
    "创建时间": "Created At",
    "创建人": "Created By",
    "执行单号": "Execution Document No.",
    "执行段": "Execution Leg",
    "记录编号": "Record ID",
    "AI结果": "AI Result",
    "置信度": "Confidence",
    "可视化证据": "Visual Evidence",
    "确认结果": "Confirmation Result",
    "发票号": "Invoice No.",
    "总金额": "Total Amount",
    "OCR状态": "OCR Status",
    "校验状态": "Validation Status",
    "动作": "Action",
    "操作者": "Actor",
    "Business Board": "Business Board",
    "Session": "Session",
    "Revision": "Revision",
    "Application Error": "Application Error",
    "当前仍在 Ralph 执行中，但页面渲染失败。": "Ralph is still running, but page rendering failed."
  },
  "es-ES": {
    "AI业务看板": "Tablero de Negocio IA",
    "AI 看板助手": "Asistente IA del tablero",
    "AI看板助手": "Asistente IA del tablero",
    "在明确业务范围内，用自然语言生成并迭代 GTMS 业务看板。": "Use lenguaje natural dentro de un alcance de negocio explícito para generar e iterar tableros GTMS.",
    "业务域": "Dominio de negocio",
    "当前看板上下文": "Contexto actual del tablero",
    "看板结构": "Estructura del tablero",
    "最近变更": "Cambios recientes",
    "先在右侧输入需求，模型会为你生成页面。": "Escriba su solicitud a la derecha y el modelo generará la página.",
    "请描述你想要生成或调整的业务看板": "Describa el tablero de negocio que desea generar o ajustar",
    "业务看板": "Tablero de negocio",
    "当前范围": "Alcance actual",
    "当前筛选范围": "Rango de filtros actual",
    "暂无变更": "Sin cambios aún",
    "尚未生成模块": "Aún no hay módulos",
    "暂无明细": "Sin detalles",
    "暂无数据": "Sin datos",
    "暂无关联对象": "Sin entidades relacionadas",
    "暂无趋势数据": "Sin datos de tendencia",
    "暂无分析建议": "Sin sugerencias de análisis",
    "继续分析：": "Continuar análisis:",
    "摘要": "Resumen",
    "关联对象": "Entidades relacionadas",
    "数据明细": "Detalle de datos",
    "趋势与关联": "Tendencias y relaciones",
    "分析明细": "Detalle del análisis",
    "明细数据": "Datos detallados",
    "Drilldown": "Exploración",
    "记录列表": "Lista de registros",
    "当前工厂": "Planta actual",
    "正在分析...": "Analizando...",
    "正在生成业务看板...": "Generando tablero...",
    "生成中...": "Generando...",
    "生成看板": "Generar tablero",
    "业务用户": "Usuario de negocio",
    "当前为降级回答：模型服务不可用或未配置，已回退到本地模板分析。": "Respuesta degradada: el servicio del modelo no está disponible o no está configurado; se usa análisis local por plantilla.",
    "当前证据不足：系统已阻止模型做高风险推断，请补充更多明细或趋势数据。": "Evidencia insuficiente: el sistema bloqueó inferencias de alto riesgo. Agregue más detalle o datos de tendencia.",
    "当前证据不足：系统已阻止高风险推断，请缩小范围或补充更明确的问题。": "Evidencia insuficiente: el sistema bloqueó inferencias de alto riesgo. Reduzca el alcance o haga una pregunta más clara.",
    "推荐中心": "Centro de recomendaciones",
    "多运单拼车排线推荐，先保交付时效，再比较单位运输成本；首版保留人工确认决策。": "Las recomendaciones de consolidación y rutas priorizan el cumplimiento antes de comparar el costo unitario; la primera versión mantiene confirmación manual.",
    "生成推荐": "Generar recomendación",
    "刷新审计": "Actualizar auditoría",
    "动态参数": "Parámetros dinámicos",
    "关键字": "Palabra clave",
    "状态": "Estado",
    "方向": "Dirección",
    "运单选择": "Selección de órdenes",
    "候选方案": "Candidatos",
    "尚未生成推荐": "Aún no se ha generado recomendación",
    "已生成执行单：": "Documento de ejecución generado:",
    "采纳": "Aceptar",
    "Override": "Anular",
    "暂无推荐，请先选择运单并生成推荐。": "Sin recomendación. Seleccione órdenes y genere una recomendación primero.",
    "审计记录": "Registros de auditoría",
    "暂无审计记录": "Sin registros de auditoría",
    "执行单与派车单": "Documentos de ejecución y despacho",
    "统一执行编组模板": "Plantilla unificada de agrupación de ejecución",
    "执行编组": "Agrupación de ejecución",
    "查看采纳路径推荐后生成的执行单、来源推荐与挂靠原运单。": "Ver documentos de ejecución generados al aceptar recomendaciones, incluyendo origen y órdenes asociadas.",
    "执行单列表": "Lista de documentos de ejecución",
    "详情查看": "Vista de detalle",
    "首版仅提供只读详情，展示溯源、关联运单与执行段。": "La primera versión solo ofrece detalle de lectura, mostrando trazabilidad, órdenes relacionadas y tramos.",
    "执行单摘要": "Resumen de ejecución",
    "执行段": "Tramos de ejecución",
    "运单号 / 承运商 / 路线": "N.º orden / Transportista / Ruta",
    "运单详情": "Detalle de la orden",
    "按统一创建模板录入运单基础信息、承运关系与执行计划。": "Introduzca datos básicos, relación del transportista y plan de ejecución con la plantilla unificada.",
    "创建后会立即进入运单、装载率、发票与审批后续流程。": "Tras la creación, la orden entra de inmediato en los flujos de carga, facturas y aprobaciones.",
    "业务快照": "Instantánea del negocio",
    "活动轨迹": "Historial de actividad",
    "暂无活动": "Sin actividad",
    "识别上传": "Carga de reconocimiento",
    "上传图片": "Subir imagen",
    "上传并识别": "Subir y reconocer",
    "查看证据": "Ver evidencia",
    "识别摘要": "Resumen de reconocimiento",
    "识别结果": "Resultado del reconocimiento",
    "校验结果": "Resultado de validación",
    "校验与审批": "Validación y aprobación",
    "尚未提交审批": "Aún no enviado a aprobación",
    "发票上传": "Carga de factura",
    "上传并解析": "Subir y analizar",
    "审批号": "ID de aprobación",
    "审批状态": "Estado de aprobación",
    "当前环节": "Paso actual",
    "差异金额": "Monto de diferencia",
    "已处理": "Procesado",
    "批准": "Aprobar",
    "转交": "Transferir",
    "任务标题": "Título de tarea",
    "任务状态": "Estado de tarea",
    "负责人": "Responsable",
    "更新时间": "Actualizado",
    "业务详情": "Detalle del negocio",
    "返回列表": "Volver a la lista",
    "提交审批": "Enviar a aprobación",
    "识别列表": "Lista de reconocimiento",
    "结算列表": "Lista de liquidación",
    "审批列表": "Lista de aprobaciones",
    "任务列表": "Lista de tareas",
    "基础信息": "Información básica",
    "合同与承运": "Contrato y transportista",
    "路线与时间": "Ruta y tiempo",
    "运单号": "N.º de orden",
    "计划量": "Cantidad planificada",
    "业务单元": "Unidad de negocio",
    "合同": "Contrato",
    "供应商": "Proveedor",
    "承运商名称": "Nombre del transportista",
    "币种": "Moneda",
    "路线ID": "ID de ruta",
    "路线描述": "Descripción de la ruta",
    "运输方向": "Dirección de transporte",
    "提货日期": "Fecha de recogida",
    "起始城市": "Ciudad de origen",
    "目的城市": "Ciudad destino",
    "包装类型": "Tipo de embalaje",
    "拖车类型": "Tipo de remolque",
    "关联运单": "Orden relacionada",
    "总金额": "Monto total",
    "业务快照": "Instantánea del negocio",
    "识别上传": "Carga de reconocimiento",
    "发票上传": "Carga de factura",
    "当前环节": "Paso actual",
    "审批号": "ID de aprobación",
    "审批状态": "Estado de aprobación",
    "记录列表": "Lista de registros",
    "结算列表": "Lista de liquidación",
    "发票详情": "Detalle de factura",
    "动作": "Acción",
    "操作者": "Operador",
    "名称": "Nombre",
    "值": "Valor",
    "字段": "Campo",
    "类型": "Tipo",
    "说明": "Descripción",
    "日期": "Fecha",
    "时间": "Hora",
    "明细": "Detalle",
    "承运商": "Transportista",
    "路线": "Ruta",
    "状态与组织": "Estado y organización",
    "财务与期间": "Finanzas y periodo",
    "说明信息": "Notas",
    "区域": "Región",
    "国家": "País",
    "城市": "Ciudad",
    "省州": "Provincia/Estado",
    "公司代码": "Código de empresa",
    "生效日期": "Fecha efectiva",
    "生效期间": "Ventana efectiva",
    "对账准确率": "Precisión de facturación",
    "准时率": "Puntualidad",
    "回单上传率": "Tasa de POD",
    "异常率": "Tasa de excepciones",
    "异常金额": "Monto de excepción",
    "异常等级": "Nivel de excepción",
    "单位成本": "Costo unitario",
    "利用率": "Utilización",
    "来源推荐": "Recomendación origen",
    "来源候选": "Candidato origen",
    "创建时间": "Creado",
    "创建人": "Creado por",
    "执行单号": "N.º documento de ejecución",
    "执行段": "Tramo de ejecución",
    "记录编号": "ID de registro",
    "AI结果": "Resultado IA",
    "置信度": "Confianza",
    "可视化证据": "Evidencia visual",
    "确认结果": "Resultado de confirmación",
    "发票号": "N.º factura",
    "总金额": "Monto total",
    "OCR状态": "Estado OCR",
    "校验状态": "Estado de validación",
    "动作": "Acción",
    "操作者": "Operador",
    "Business Board": "Tablero de negocio",
    "Session": "Sesión",
    "Revision": "Revisión",
    "Application Error": "Error de la aplicación",
    "当前仍在 Ralph 执行中，但页面渲染失败。": "Ralph sigue ejecutándose, pero el renderizado de la página falló."
  },
};

function currentLanguage() {
  return state.ui?.language || state.bootstrap?.i18n?.defaultLanguage || "zh-CN";
}

function translationCatalog() {
  return state.bootstrap?.i18n?.translations || {};
}

function t(key, fallback = "") {
  const lang = currentLanguage();
  const catalog = translationCatalog();
  return catalog?.[lang]?.[key] ?? UI_TEXT_FALLBACKS?.[lang]?.[key] ?? catalog?.["zh-CN"]?.[key] ?? fallback ?? key;
}

function tr(value) {
  if (value === null || value === undefined || value === "") return "";
  return t(String(value), String(value));
}

function translateRuntimeUiText(value) {
  const raw = String(value || "").trim();
  if (!raw || currentLanguage() === "zh-CN") return null;
  let match = raw.match(/^当前\s+(\d+)\s+条$/);
  if (match) {
    return currentLanguage() === "en-US" ? `Current ${match[1]} items` : `Actual ${match[1]} registros`;
  }
  match = raw.match(/^已选择\s+(\d+)\s+条$/);
  if (match) {
    return currentLanguage() === "en-US" ? `Selected ${match[1]} items` : `Seleccionado ${match[1]} registros`;
  }
  match = raw.match(/^(\d+)\s+条$/);
  if (match) {
    return currentLanguage() === "en-US" ? `${match[1]} items` : `${match[1]} registros`;
  }
  match = raw.match(/^(\d+)\s+个候选$/);
  if (match) {
    return currentLanguage() === "en-US" ? `${match[1]} candidates` : `${match[1]} candidatos`;
  }
  match = raw.match(/^Revision\s+(\d+)$/);
  if (match) {
    return currentLanguage() === "en-US" ? `Revision ${match[1]}` : `Revisión ${match[1]}`;
  }
  return null;
}

function translateRenderedUi(root = document.getElementById("app")) {
  if (!root || currentLanguage() === "zh-CN") return;
  const skipTags = new Set(["SCRIPT", "STYLE", "TEXTAREA", "PRE", "CODE"]);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const textNodes = [];
  while (walker.nextNode()) {
    textNodes.push(walker.currentNode);
  }
  textNodes.forEach((node) => {
    if (!node.parentElement || skipTags.has(node.parentElement.tagName)) return;
    const text = node.nodeValue || "";
    const trimmed = text.trim();
    if (!trimmed) return;
    const translated = translateRuntimeUiText(trimmed) || tr(trimmed);
    if (translated && translated !== trimmed) {
      node.nodeValue = text.replace(trimmed, translated);
    }
  });
  root.querySelectorAll("*").forEach((element) => {
    ["placeholder", "title", "aria-label"].forEach((attr) => {
      const value = element.getAttribute(attr);
      if (!value) return;
      const translated = translateRuntimeUiText(value) || tr(value);
      if (translated && translated !== value) {
        element.setAttribute(attr, translated);
      }
    });
  });
}

function setLanguage(language) {
  state.ui.language = language || "zh-CN";
  saveUi();
}

function displayText(value) {
  if (value === null || value === undefined || value === "") return "";
  return tr(DISPLAY_TEXT[String(value)] || String(value));
}

function displayAiPredictionSkill(value) {
  return displayText(value) || "--";
}

function aiPredictionSkillBadgeClass(value) {
  const raw = String(value || "").trim();
  const map = {
    root_cause_analysis: "root-cause-analysis",
    trend_forecast: "trend-forecast",
    anomaly_drilldown: "anomaly-drilldown",
    kpi_review: "kpi-review",
  };
  return map[raw] || "unknown";
}

function badge(text) {
  const raw = String(text || "");
  const value = raw.toLowerCase();
  const shown = displayText(raw);
  const kind =
    value.includes("approve") || value.includes("complete") || value.includes("success")
      ? "success"
      : value.includes("reject") || value.includes("failed") || value.includes("exception")
        ? "danger"
        : value.includes("pending") || value.includes("review")
          ? "warning"
          : value.includes("approval") || value.includes("transit") || value.includes("progress")
            ? "primary"
            : shown.includes("已完成") || shown.includes("已批准") || shown.includes("已确认")
              ? "success"
              : shown.includes("驳回") || shown.includes("异常")
                ? "danger"
                : shown.includes("待") || shown.includes("复核") || shown.includes("排队")
                  ? "warning"
                  : shown.includes("审批") || shown.includes("流转") || shown.includes("进行")
                    ? "primary"
                    : "neutral";
  return `<span class="pill ${kind}">${shown}</span>`;
}

function table(headers, rows) {
  if (!rows.length) {
    return `<div class="empty">暂无数据</div>`;
  }
  return `
    <div class="table-wrap">
      <table>
        <thead><tr>${headers.map((item) => `<th>${item}</th>`).join("")}</tr></thead>
        <tbody>${rows.map((row) => `<tr>${row.map((cell) => `<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody>
      </table>
    </div>
  `;
}

const masterDataConfigs = {
  "/contracts": {
    route: "/contracts",
    apiPath: "/api/contracts",
    exportPath: "/api/contracts/export",
    idField: "contractId",
    title: "合同管理",
    subtitle: "维护合同主数据与结算基础信息。",
    createLabel: "新增合同",
    exportLabel: "导出结果",
    summary: "统一维护合同基础字段、结算区间与供应商绑定关系。",
    queryFields: [
      { name: "q", label: "关键字", type: "text", placeholder: "合同号 / 描述 / 路线" },
      { name: "region", label: "区域", type: "select", metaKey: "regions" },
      { name: "currency", label: "币种", type: "select", metaKey: "currencies" },
    ],
    formFields: [
      { name: "contractId", label: "合同编号", required: true },
      { name: "description", label: "描述", required: true },
      { name: "routeId", label: "路线ID", required: true },
      { name: "routeDesc", label: "路线描述", required: true },
      { name: "supplierId", label: "供应商编号", required: true },
      { name: "currency", label: "币种", required: true },
      { name: "region", label: "区域", required: true },
      { name: "budgetStartDate", label: "开始日期", type: "date", required: true },
      { name: "budgetEndDate", label: "结束日期", type: "date", required: true },
      { name: "totalAmount", label: "总金额", type: "number", step: "0.01", required: true },
      { name: "bu", label: "业务单元", required: true },
      { name: "plantId", label: "工厂", required: true },
      { name: "rateBasis", label: "计费基准", required: true },
    ],
    formGroups: [
      { title: "基础信息", fields: ["contractId", "description"] },
      { title: "路线与供应商", fields: ["routeId", "routeDesc", "supplierId", "region"] },
      { title: "财务与期间", fields: ["currency", "budgetStartDate", "budgetEndDate", "totalAmount", "bu", "plantId", "rateBasis"] },
    ],
    columns: [
      { label: "合同编号", key: "contractId" },
      { label: "描述", key: "description" },
      { label: "路线", key: "routeDesc" },
      { label: "供应商", key: "supplierId" },
      { label: "区域", key: "region" },
      { label: "币种", key: "currency" },
      { label: "生效期间", key: "effectiveWindow", renderHtml: (item) => `<div class="cell-wrap cell-wrap-sm">${escapeHtml(`${item.budgetStartDate} ~ ${item.budgetEndDate}`)}</div>` },
    ],
    moreActions(item) {
      return [
        { label: "复制合同号", action: "copy", value: item.contractId },
        { label: "复制路线", action: "copy", value: item.routeDesc },
      ];
    },
    toPayload(formData) {
      return { ...formData, totalAmount: Number(formData.totalAmount || 0), logisticsStatus: "50", purchasingGroup: "CO8", details: [] };
    },
  },
  "/suppliers": {
    route: "/suppliers",
    apiPath: "/api/suppliers",
    exportPath: "/api/suppliers/export",
    idField: "supplierId",
    title: "供应商管理",
    subtitle: "维护供应商主数据与合作基础信息。",
    createLabel: "新增供应商",
    exportLabel: "导出结果",
    summary: "统一维护供应商识别、地域归属与结算基础字段。",
    queryFields: [
      { name: "q", label: "关键字", type: "text", placeholder: "供应商号 / 名称 / 城市" },
      { name: "country", label: "国家", type: "select", metaKey: "countries" },
      { name: "currency", label: "币种", type: "select", metaKey: "currencies" },
    ],
    formFields: [
      { name: "supplierId", label: "供应商编号", required: true },
      { name: "name", label: "名称", required: true },
      { name: "country", label: "国家", required: true },
      { name: "city", label: "城市", required: true },
      { name: "province", label: "省州" },
      { name: "companyCode", label: "公司代码" },
      { name: "effectiveDate", label: "生效日期", type: "date", required: true },
      { name: "currency", label: "币种", required: true },
      { name: "descriptionEn", label: "描述", required: true },
      { name: "address", label: "地址", type: "textarea" },
    ],
    formGroups: [
      { title: "基础信息", fields: ["supplierId", "name", "descriptionEn"] },
      { title: "地域与结算", fields: ["country", "city", "province", "currency", "effectiveDate", "companyCode"] },
      { title: "说明信息", fields: ["address"] },
    ],
    columns: [
      { label: "供应商编号", key: "supplierId" },
      { label: "名称", key: "name" },
      { label: "国家", key: "country" },
      { label: "城市", key: "city" },
      { label: "币种", key: "currency" },
      { label: "生效日期", key: "effectiveDate" },
    ],
    moreActions(item) {
      return [
        { label: "复制供应商号", action: "copy", value: item.supplierId },
        { label: "复制名称", action: "copy", value: item.name },
      ];
    },
  },
  "/users": {
    route: "/users",
    apiPath: "/api/users",
    exportPath: "/api/users/export",
    idField: "userId",
    title: "用户管理",
    subtitle: "维护账号主数据与角色分配信息。",
    createLabel: "新增用户",
    exportLabel: "导出结果",
    summary: "统一维护账号标识、角色分配与组织状态信息。",
    queryFields: [
      { name: "q", label: "关键字", type: "text", placeholder: "用户ID / 姓名 / 邮箱" },
      { name: "role", label: "角色", type: "select", metaKey: "roles" },
      { name: "status", label: "状态", type: "select", metaKey: "statuses" },
    ],
    formFields: [
      { name: "userId", label: "用户编号", required: true },
      { name: "name", label: "姓名", required: true },
      { name: "email", label: "邮箱", required: true },
      { name: "role", label: "角色", type: "select", options: ["admin", "logistics_planner", "plant_logistics", "finance", "procurement"], required: true, displayType: "role" },
      { name: "status", label: "状态", type: "select", options: ["active", "inactive"], required: true, displayType: "status" },
      { name: "department", label: "部门", required: true },
      { name: "password", label: "密码", type: "password" },
    ],
    formGroups: [
      { title: "基础信息", fields: ["userId", "name", "department"] },
      { title: "账号与角色", fields: ["email", "password", "role"] },
      { title: "状态与组织", fields: ["status"] },
    ],
    columns: [
      { label: "用户编号", key: "userId" },
      { label: "姓名", key: "name" },
      { label: "邮箱", key: "email" },
      { label: "角色", key: "role", render: (item) => displayText(item.role) },
      { label: "状态", key: "status", render: (item) => displayText(item.status) },
      { label: "部门", key: "department" },
    ],
    toPayload(formData, mode) {
      const payload = { ...formData };
      if (mode === "edit" && !payload.password) {
        delete payload.password;
      }
      return payload;
    },
    moreActions(item) {
      return [
        { label: "重置密码", action: "reset-password", value: item.userId },
        { label: "复制邮箱", action: "copy", value: item.email },
      ];
    },
  },
  "/settings/language": {
    route: "/settings/language",
    apiPath: "/api/settings/language",
    exportPath: "/api/settings/language/export",
    idField: "id",
    title: "语言管理",
    subtitle: "维护多语言文案与界面翻译项。",
    createLabel: "新增语言项",
    exportLabel: "导出结果",
    summary: "统一维护翻译键、语言版本与界面文案内容。",
    queryFields: [
      { name: "q", label: "关键字", type: "text", placeholder: "键 / 描述 / 值" },
      { name: "language", label: "语言", type: "select", metaKey: "languages" },
    ],
    formFields: [
      { name: "key", label: "键", required: true },
      { name: "language", label: "语言", type: "select", options: ["zh-CN", "en-US", "es-ES"], required: true },
      { name: "description", label: "描述", required: true },
      { name: "value", label: "值", required: true, type: "textarea" },
    ],
    formGroups: [
      { title: "基础信息", fields: ["key", "language", "description"] },
      { title: "文案内容", fields: ["value"] },
    ],
    columns: [
      { label: "键", key: "key" },
      { label: "语言", key: "language" },
      { label: "描述", key: "description" },
      { label: "值", key: "value", renderHtml: (item) => `<div class="cell-wrap cell-wrap-md">${escapeHtml(item.value ?? "")}</div>` },
    ],
    moreActions(item) {
      return [
        { label: "复制键", action: "copy", value: item.key },
        { label: "复制值", action: "copy", value: item.value },
      ];
    },
  },
  "/settings/tolerance-rules": {
    route: "/settings/tolerance-rules",
    apiPath: "/api/settings/tolerance-rules",
    exportPath: "/api/settings/tolerance-rules/export",
    idField: "ruleId",
    title: "容差规则管理",
    subtitle: "维护容差规则与例外判定基础配置。",
    createLabel: "新增规则",
    exportLabel: "导出结果",
    summary: "统一维护作用域、阈值类型与例外判定配置。",
    queryFields: [
      { name: "q", label: "关键字", type: "text", placeholder: "规则号 / 作用对象" },
      { name: "scope", label: "作用域", type: "select", metaKey: "scopes" },
      { name: "thresholdType", label: "阈值类型", type: "select", metaKey: "thresholdTypes" },
    ],
    formFields: [
      { name: "ruleId", label: "规则编号", required: true },
      { name: "scope", label: "作用域", type: "select", options: ["route", "supplier", "plant", "global"], required: true, displayType: "scope" },
      { name: "scopeValue", label: "作用对象", required: true },
      { name: "thresholdValue", label: "阈值", type: "number", step: "0.01", required: true },
      { name: "thresholdType", label: "阈值类型", type: "select", options: ["percentage", "fixed"], required: true, displayType: "thresholdType" },
      { name: "priority", label: "优先级", type: "number", step: "1", required: true },
    ],
    formGroups: [
      { title: "基础信息", fields: ["ruleId", "scope", "scopeValue"] },
      { title: "阈值配置", fields: ["thresholdType", "thresholdValue", "priority"] },
    ],
    columns: [
      { label: "规则编号", key: "ruleId" },
      { label: "作用域", key: "scope", render: (item) => displayText(item.scope) },
      { label: "作用对象", key: "scopeValue" },
      { label: "类型", key: "thresholdType", render: (item) => displayText(item.thresholdType) },
      { label: "阈值", key: "thresholdValue" },
      { label: "优先级", key: "priority" },
    ],
    moreActions(item) {
      return [
        { label: "复制规则号", action: "copy", value: item.ruleId },
        { label: "复制作用对象", action: "copy", value: item.scopeValue },
      ];
    },
    toPayload(formData) {
      return {
        ...formData,
        thresholdValue: Number(formData.thresholdValue || 0),
        priority: Number(formData.priority || 1),
      };
    },
  },
};

const orderPageConfig = {
  title: "运单管理",
  subtitle: "维护运单主任务、执行状态与运输计划。",
  createTitle: "运单创建",
  detailTitle: "运单详情",
};

const loadingRatePageConfig = {
  title: "装载率管理",
  subtitle: "维护识别记录、装载确认与人工复核进度。",
};

const invoicePageConfig = {
  title: "发票管理",
  subtitle: "维护发票识别结果、校验状态与审批提交进度。",
  detailTitle: "发票详情",
};

const approvalPageConfig = {
  title: "审批管理",
  subtitle: "维护审批流转、异常差异与处理动作进度。",
};

const aiTaskPageConfig = {
  title: "AI任务管理",
  subtitle: "维护任务状态、负责人分配与执行摘要。",
};

const aiPredictionPageConfig = {
  title: "AI辅助预测",
  subtitle: "统一 Agent 工作台，支持数据洞察、异常预警与承运商绩效分析。",
};

const aiBusinessBoardPageConfig = {
  title: "AI业务看板",
  subtitle: "在明确业务范围内，用自然语言生成并迭代 GTMS 业务看板。",
};

const aiPredictionAgentOptions = [
  { key: "insight", label: "数据洞察 Agent" },
  { key: "alert", label: "异常预警 Agent" },
  { key: "carrier-performance", label: "承运商绩效 Agent" },
];

const routingRecommendationPageConfig = {
  title: "路径推荐",
  subtitle: "维护多运单拼车排线推荐、人工决策与审计结果。",
};

const executionDocumentPageConfig = {
  title: "执行单管理",
  subtitle: "查看采纳推荐后生成的执行单与挂靠原运单。",
  detailTitle: "执行单详情",
};

function getRoutingRecommendationView() {
  return state.routingRecommendationView || {
    filters: {},
    selectedOrderIds: [],
    dynamicParams: { trafficIndex: "1.02", carrierAvailableCapacity: "{}", vehicleCapacityByType: "{}" },
    currentRecommendation: null,
    currentAudit: [],
  };
}

function getAiPredictionView() {
  if (!state.aiPredictionView?.byAgent) {
    state.aiPredictionView = {
      activeAgent: state.aiPredictionView?.activeAgent || state.aiPredictionView?.agent || "insight",
      byAgent: {},
    };
  }
  AI_PREDICTION_AGENT_KEYS.forEach((agentKey) => {
    if (!state.aiPredictionView.byAgent[agentKey]) {
      state.aiPredictionView.byAgent[agentKey] = createDefaultAiPredictionAgentState(agentKey);
    }
  });
  return state.aiPredictionView;
}

function createDefaultAiBusinessBoardView() {
  return {
    filters: { period: "2026-03", plantId: "PLANT-001", domain: "cost-insight" },
    sessionId: "",
    boardRevision: 0,
    draftQuestion: "",
    conversation: [],
    recentChanges: [],
    isLoading: false,
    lastData: null,
  };
}

function getAiBusinessBoardView() {
  if (!state.aiBusinessBoardView?.filters) {
    state.aiBusinessBoardView = createDefaultAiBusinessBoardView();
  }
  return state.aiBusinessBoardView;
}

function updateAiBusinessBoardView(patch) {
  const current = getAiBusinessBoardView();
  state.aiBusinessBoardView = {
    ...current,
    ...patch,
    filters: {
      ...(current.filters || {}),
      ...(patch.filters || {}),
    },
    conversation: patch.conversation ?? current.conversation ?? [],
    recentChanges: patch.recentChanges ?? current.recentChanges ?? [],
    lastData: Object.prototype.hasOwnProperty.call(patch, "lastData") ? patch.lastData : current.lastData,
  };
}

function createDefaultAiPredictionAgentState(agentKey) {
  return {
    selectedPlantId: AI_PREDICTION_DEFAULT_PLANT[agentKey],
    filters: { period: "2026-03", plantId: AI_PREDICTION_DEFAULT_PLANT[agentKey] },
    selectedRecordId: "",
    draftQuestion: "",
    conversation: [],
    isLoading: false,
    lastData: null,
  };
}

function updateAiPredictionView(patch) {
  const current = getAiPredictionView();
  state.aiPredictionView = { ...current, ...patch, byAgent: { ...(current.byAgent || {}), ...(patch.byAgent || {}) } };
}

function getAiPredictionAgentState(agentKey = "") {
  const view = getAiPredictionView();
  const key = agentKey || view.activeAgent || "insight";
  return view.byAgent[key];
}

function updateAiPredictionAgentState(agentKey, patch) {
  const current = getAiPredictionAgentState(agentKey);
  updateAiPredictionView({
    byAgent: {
      [agentKey]: {
        ...current,
        ...patch,
        selectedPlantId: patch.selectedPlantId ?? patch.filters?.plantId ?? current.selectedPlantId,
        filters: {
          ...(current.filters || {}),
          ...(patch.filters || {}),
        },
        conversation: patch.conversation ?? current.conversation ?? [],
      },
    },
  });
}

function getAiPredictionModal() {
  return state.aiPredictionModal || { open: false, payload: null, activeTab: "summary" };
}

function openAiPredictionModal(payload, activeTab = "summary") {
  state.aiPredictionModal = { open: true, payload, activeTab };
}

function closeAiPredictionModal() {
  state.aiPredictionModal = { open: false, payload: null, activeTab: "summary" };
}

function aiPredictionApplyCurrentFilters(activeAgent = "", options = {}) {
  const agentKey = activeAgent || document.getElementById("ai-prediction-agent-select")?.value || getAiPredictionView().activeAgent || "insight";
  const currentState = getAiPredictionAgentState(agentKey);
  const nextPlantId = document.getElementById("ai-prediction-plant-filter")?.value || "";
  const nextPlantLabel = document.getElementById("ai-prediction-plant-filter")?.selectedOptions?.[0]?.text || "当前工厂";
  const nextPeriod = document.getElementById("ai-prediction-period-filter")?.value || "";
  const plantChanged = nextPlantId && nextPlantId !== currentState.filters?.plantId;
  const keepContextNotice = options.keepContextNotice !== false;
  updateAiPredictionAgentState(agentKey, {
    selectedRecordId: "",
    filters: {
      period: nextPeriod,
      plantId: nextPlantId,
    },
    conversation: plantChanged && keepContextNotice && currentState.conversation?.length
      ? [...currentState.conversation, { role: "assistant", content: `已切换到${nextPlantLabel}上下文，请继续提问。`, source: "context-switch" }]
      : currentState.conversation,
  });
}

function aiBusinessBoardApplyCurrentFilters() {
  updateAiBusinessBoardView({
    filters: {
      period: document.getElementById("ai-business-board-period-filter")?.value || "2026-03",
      plantId: document.getElementById("ai-business-board-plant-filter")?.value || "PLANT-001",
      domain: document.getElementById("ai-business-board-domain-filter")?.value || "cost-insight",
    },
    sessionId: "",
    boardRevision: 0,
    conversation: [],
    recentChanges: [],
    lastData: null,
  });
}

function setAiPredictionModalTab(tab) {
  const current = getAiPredictionModal();
  state.aiPredictionModal = { ...current, activeTab: tab };
}

function findAiPredictionDrawerPayload(data, kind, id) {
  if (!data) return null;
  if (kind === "left") {
    return (data.leftPane?.items || []).find((item) => String(item.id) === String(id))?.drawerPayload || null;
  }
  if (kind === "metric") {
    return (data.centerPane?.metricCards || [])[Number(id)]?.drawerPayload || null;
  }
  if (kind === "chart") {
    return (data.centerPane?.charts || [])[Number(id)]?.drawerPayload || null;
  }
  if (kind === "section") {
    return (data.centerPane?.detailSections || [])[Number(id)]?.drawerPayload || null;
  }
  return null;
}

const AI_PREDICTION_DETAIL_LABELS = {
  label: "字段",
  value: "值",
  routeLabel: "线路",
  cost: "成本",
  share: "占比",
  status: "状态",
  title: "名称",
  meta: "摘要",
  severity: "异常等级",
  amount: "异常金额",
  rate: "实际费率",
  routeAvg: "线路均价",
  carrier: "承运商",
  date: "日期",
  score: "综合评分",
  grade: "等级",
  volume: "运单量",
  exceptionRate: "异常率",
  billingAccuracy: "对账准确率",
  returnRate: "回单上传率",
  onTimeRate: "准时率",
  type: "类型",
};

function aiPredictionDetailHeader(key) {
  return AI_PREDICTION_DETAIL_LABELS[key] || key;
}

function aiPredictionDetailCellClass(key, value) {
  const raw = String(value ?? "");
  const classes = [];
  if (/(status|severity|grade|anomalyLevel)/i.test(key)) classes.push("is-status");
  if (/(cost|amount|rate|avg|score|volume)/i.test(key) || /¥|万|单|%/.test(raw)) classes.push("is-numeric");
  if (/¥|万/.test(raw) || /(cost|amount|rate|avg)/i.test(key)) classes.push("is-currency");
  if (/%/.test(raw) || /(yoy|mom|share|exceptionRate|billingAccuracy|returnRate|onTimeRate)/i.test(key)) classes.push("is-percentage");
  return classes.join(" ");
}

function aiPredictionStatusTone(value) {
  const raw = String(value ?? "").toLowerCase();
  if (raw.includes("高风险") || raw.includes("high") || raw.includes("异常") || raw.includes("b")) return "danger";
  if (raw.includes("中风险") || raw.includes("观察") || raw.includes("medium")) return "warning";
  if (raw.includes("a") || raw.includes("稳定") || raw.includes("low")) return "success";
  return "neutral";
}

function renderAiPredictionDetailCell(key, value) {
  const shown = String(value ?? "--");
  const cellClass = aiPredictionDetailCellClass(key, shown);
  if (cellClass.includes("is-status")) {
    return `<td class="${cellClass}"><span class="ai-prediction-status-chip ${aiPredictionStatusTone(shown)}">${escapeHtml(shown)}</span></td>`;
  }
  return `<td class="${cellClass}">${escapeHtml(shown)}</td>`;
}

function renderAiPredictionDetailTable(rows = []) {
  if (!rows.length) return `<div class="empty">暂无明细</div>`;
  const keys = Array.from(
    rows.reduce((set, row) => {
      Object.keys(row || {}).forEach((key) => set.add(key));
      return set;
    }, new Set()),
  );
  return `
    <div class="ai-prediction-detail-table-wrap">
      <table class="ai-prediction-detail-table">
        <thead><tr>${keys.map((key) => `<th class="${aiPredictionDetailCellClass(key, key)}">${escapeHtml(aiPredictionDetailHeader(key))}</th>`).join("")}</tr></thead>
        <tbody>
          ${rows.map((row) => `<tr>${keys.map((key) => renderAiPredictionDetailCell(key, row?.[key] ?? "--")).join("")}</tr>`).join("")}
        </tbody>
      </table>
    </div>
  `;
}

function renderAiPredictionModal(payload, activeTab = "summary") {
  if (!payload) return "";
  const summaryTab = activeTab === "summary";
  return `
    <div class="ai-prediction-modal-backdrop" id="ai-prediction-modal-close"></div>
    <section class="ai-prediction-modal" role="dialog" aria-modal="true" aria-label="${escapeHtml(payload.drawerTitle || "分析明细")}">
      <div class="ai-prediction-modal-head">
        <div>
          <span class="master-page-kicker">Drilldown</span>
          <h3>${escapeHtml(payload.drawerTitle || "明细数据")}</h3>
          <p>${escapeHtml(payload.plantContext || "")}</p>
        </div>
        <button class="btn ghost" id="ai-prediction-modal-dismiss" type="button">关闭</button>
      </div>
      <div class="ai-prediction-modal-tabs-shell">
        <div class="ai-prediction-modal-tabs">
          <button class="ai-prediction-modal-tab ${summaryTab ? "active" : ""}" id="ai-prediction-modal-tab-summary" data-ai-prediction-modal-tab="summary" type="button">摘要</button>
          <button class="ai-prediction-modal-tab ${!summaryTab ? "active" : ""}" id="ai-prediction-modal-tab-detail" data-ai-prediction-modal-tab="detail" type="button">明细</button>
        </div>
      </div>
      <div class="ai-prediction-modal-body">
        ${summaryTab ? `
          <section class="drawer-group">
            <div class="drawer-group-title">摘要</div>
            <div class="ai-prediction-summary-grid">
              ${(payload.summaryMetrics || []).map((item) => `
                <div class="ai-prediction-summary-card">
                  <span class="small muted">${escapeHtml(item.label)}</span>
                  <strong>${escapeHtml(item.value)}</strong>
                </div>
              `).join("")}
            </div>
          </section>
          <section class="drawer-group">
            <div class="drawer-group-title">关联对象</div>
            <div class="badge-bar">
              ${(payload.relatedEntities || []).map((item) => `<span class="pill neutral">${escapeHtml(item.type)} · ${escapeHtml(item.label)}</span>`).join("") || '<span class="small muted">暂无关联对象</span>'}
            </div>
          </section>
        ` : `
          <section class="drawer-group">
            <div class="drawer-group-title">数据明细</div>
            ${renderAiPredictionDetailTable(payload.detailRows || [])}
          </section>
          <section class="drawer-group">
            <div class="drawer-group-title">趋势与关联</div>
            <div class="list">
              ${(payload.trendData || []).map((item) => `<div class="list-item"><strong>${escapeHtml(item.title || "趋势")}</strong><p class="small muted">${escapeHtml((item.labels || []).join(" / "))}</p></div>`).join("") || '<div class="empty">暂无趋势数据</div>'}
            </div>
          </section>
        `}
      </div>
      <div class="ai-prediction-modal-footer">
        <div class="quick-prompt-grid modal-footer-prompts">
          ${(payload.suggestedQuestions || []).map((item) => `<button class="btn secondary" data-ai-prediction-modal-ask="${escapeHtml(item)}" type="button">继续分析：${escapeHtml(item)}</button>`).join("") || '<div class="empty">暂无分析建议</div>'}
        </div>
      </div>
    </section>
  `;
}

function aiBusinessBoardPatchLabel(value = "") {
  const labels = {
    update_board_meta: "更新看板摘要",
    upsert_module: "更新模块",
    remove_module: "移除模块",
    append_followup_note: "补充追问说明",
  };
  return labels[value] || value || "更新";
}

function groupAiBusinessBoardModules(modules = [], sectionPlan = []) {
  const groups = [];
  const byName = new Map();
  modules.forEach((module) => {
    const name = String(module.group || "看板模块");
    if (!byName.has(name)) {
      const planned = (sectionPlan || []).find((item) => item.group === name) || {};
      const bucket = {
        name,
        zone: planned.zone || "main",
        columnSpan: Number(planned.columnSpan || 2),
        emphasis: planned.emphasis || "medium",
        order: Number(planned.order || 99),
        aboveFold: Boolean(planned.aboveFold),
        defaultCollapsed: Boolean(planned.defaultCollapsed),
        modules: [],
      };
      byName.set(name, bucket);
      groups.push(bucket);
    }
    byName.get(name).modules.push(module);
  });
  groups.forEach((group) => {
    group.modules.sort((a, b) => Number(a.order || 99) - Number(b.order || 99));
  });
  return groups.sort((a, b) => (a.order - b.order) || a.name.localeCompare(b.name));
}

function renderAiBusinessBoardModuleHeader(module, fallbackTitle) {
  return `
    <div class="section-title business-board-module-head">
      <div>
        <h3>${escapeHtml(module.title || fallbackTitle)}</h3>
        ${module.description ? `<p class="small muted business-board-module-description">${escapeHtml(module.description)}</p>` : ""}
      </div>
      ${module.badge ? `<span class="pill neutral business-board-module-badge">${escapeHtml(module.badge)}</span>` : ""}
    </div>
  `;
}

function renderAiBusinessBoardModuleBody(module) {
  if (module.type === "scope_notice") {
    return `
      <div class="badge-bar">
        ${(module.items || []).map((item) => `<span class="pill neutral">${escapeHtml(item.label || "")} · ${escapeHtml(item.value || "")}</span>`).join("")}
      </div>
      <div class="notice business-board-notice">${escapeHtml(module.notice || "")}</div>
    `;
  }
  if (module.type === "metric_group") {
    return `
      <div class="dashboard-overview">
        ${(module.items || []).map((item) => `
          <div class="overview-card">
            <div class="overview-card-head"><span class="small muted">${escapeHtml(item.label || "")}</span></div>
            <strong>${escapeHtml(item.value || "--")}</strong>
            <p>${escapeHtml(item.delta || "")}</p>
          </div>
        `).join("")}
      </div>
    `;
  }
  if (module.type === "table") {
    return renderAiPredictionDetailTable(module.rows || []);
  }
  if (module.type === "chart") {
    return `
      <div class="business-board-chart-stack">
        ${(module.charts || []).map((chart) => `<section class="card business-board-chart-card">${aiPredictionChart(chart)}</section>`).join("")}
      </div>
    `;
  }
  if (module.type === "insight_list") {
    return `
      <div class="detail-grid">
        ${(module.items || []).map((item) => `<div class="detail-item"><span class="small muted">${escapeHtml(item.label || "")}</span><strong>${escapeHtml(item.value || "--")}</strong></div>`).join("")}
      </div>
    `;
  }
  if (module.type === "ai_summary") {
    return `
      <div class="business-board-summary">
        <p>${escapeHtml(module.summary || "")}</p>
        ${(module.sections || []).map((section) => `
          <div class="business-board-summary-section">
            <strong>${escapeHtml(section.title || "")}</strong>
            <ul>
              ${(section.items || []).map((item) => `<li>${escapeHtml(item || "")}</li>`).join("")}
            </ul>
          </div>
        `).join("")}
        <div class="quick-prompt-grid business-board-followups">
          ${(module.suggestedQuestions || []).map((item) => `<button class="btn secondary" data-ai-business-board-prompt="${escapeHtml(item)}" type="button">${escapeHtml(item)}</button>`).join("")}
        </div>
      </div>
    `;
  }
  return `<div class="empty">暂不支持渲染该模块类型</div>`;
}

function renderAiBusinessBoardModule(module) {
  const spanClass = Number(module.layoutSpan || 1) > 1 ? "span-2" : "";
  const priorityClass = `priority-${escapeHtml(String(module.visualPriority || "primary"))}`;
  const variantClass = `variant-${escapeHtml(String(module.renderVariant || "default"))}`;
  const body = renderAiBusinessBoardModuleBody(module);
  const header = renderAiBusinessBoardModuleHeader(module, module.type === "scope_notice" ? "当前范围" : "模块");
  if (module.defaultCollapsed) {
    return `
      <section class="card business-board-module ${spanClass} ${priorityClass} ${variantClass}">
        <details class="business-board-collapsible">
          <summary>${header}</summary>
          <div class="business-board-collapsible-body">${body}</div>
        </details>
      </section>
    `;
  }
  return `
    <section class="card business-board-module ${spanClass} ${priorityClass} ${variantClass}">
      ${header}
      ${body}
    </section>
  `;
}

function renderAiBusinessBoardGroup(group, boardLayout) {
  const groupBody = `
    <div class="business-board-module-grid is-${escapeHtml(boardLayout.canvasVariant || "two-column")} density-${escapeHtml(boardLayout.density || "comfortable")}">
      ${group.modules.map((module) => renderAiBusinessBoardModule(module)).join("")}
    </div>
  `;
  const groupHead = `
    <div class="business-board-group-head">
      <span class="small muted">${escapeHtml(group.name)}</span>
      ${group.aboveFold ? '<span class="pill primary business-board-group-badge">首屏优先</span>' : ''}
      ${group.defaultCollapsed ? '<span class="pill neutral business-board-group-badge">默认折叠</span>' : ''}
    </div>
  `;
  if (group.defaultCollapsed) {
    return `
      <section class="business-board-group zone-${escapeHtml(group.zone || "main")} emphasis-${escapeHtml(group.emphasis || "medium")} section-span-${Number(group.columnSpan || 2)}">
        <details class="business-board-group-collapsible">
          <summary>${groupHead}</summary>
          <div class="business-board-group-collapsible-body">${groupBody}</div>
        </details>
      </section>
    `;
  }
  return `
    <section class="business-board-group zone-${escapeHtml(group.zone || "main")} emphasis-${escapeHtml(group.emphasis || "medium")} section-span-${Number(group.columnSpan || 2)}">
      ${groupHead}
      ${groupBody}
    </section>
  `;
}

async function renderAiBusinessBoardPage() {
  const view = getAiBusinessBoardView();
  const data = view.isLoading && view.lastData
    ? view.lastData
    : await api(`/api/ai-business-board${buildQueryString({ sessionId: view.sessionId || "", ...(view.filters || {}) })}`);
  view.lastData = data;
  view.sessionId = view.sessionId || data.session?.sessionId || "";
  view.boardRevision = Number(data.session?.boardRevision || view.boardRevision || 0);
  const conversation = view.conversation?.length ? view.conversation : (data.rightPane?.conversation || []);
  const loadingConversation = view.isLoading ? [...conversation, { role: "assistant", content: "正在生成业务看板...", source: "loading", isLoading: true }] : conversation;
  const recentChanges = view.recentChanges?.length ? view.recentChanges : (data.leftPane?.recentChanges || []);
  const board = data.centerPane?.board || { modules: [] };
  const boardLayout = board.layout || { canvasVariant: "two-column", density: "comfortable" };
  const moduleGroups = groupAiBusinessBoardModules(board.modules || [], boardLayout.sections || []);
  const boardTemplate = board.template || {};
  const hasBoard = Boolean((board.modules || []).length);
  return shell(
    aiBusinessBoardPageConfig.title,
    aiBusinessBoardPageConfig.subtitle,
    `
      <div class="content-grid">
        <section class="card ai-prediction-inline-note">
          <span class="small muted">${tr("在明确业务范围内，用自然语言生成并迭代 GTMS 业务看板。")}</span>
        </section>
        <section class="card ai-prediction-filter-card">
          <div class="form-grid ai-business-board-filter-grid">
            <div class="field">
              <label>${tr("时间范围")}</label>
              <select class="ai-prediction-select" id="ai-business-board-period-filter" ${view.isLoading ? "disabled" : ""}>
                ${(data.meta?.filterOptions?.periods || []).map((item) => `<option value="${escapeHtml(item)}" ${(view.filters?.period || data.filters?.period) === item ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>${tr("工厂")}</label>
              <select class="ai-prediction-select" id="ai-business-board-plant-filter" ${view.isLoading ? "disabled" : ""}>
                ${(data.meta?.filterOptions?.plants || []).map((item) => `<option value="${escapeHtml(item.value)}" ${(view.filters?.plantId || data.filters?.plantId) === item.value ? "selected" : ""}>${escapeHtml(item.label)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>${tr("业务域")}</label>
              <select class="ai-prediction-select" id="ai-business-board-domain-filter" ${view.isLoading ? "disabled" : ""}>
                ${(data.meta?.filterOptions?.domains || []).map((item) => `<option value="${escapeHtml(item.value)}" ${(view.filters?.domain || data.filters?.domain) === item.value ? "selected" : ""}>${escapeHtml(item.label)}</option>`).join("")}
              </select>
            </div>
            <div class="button-row ai-prediction-filter-actions">
              <button class="btn ghost" id="ai-business-board-reset-btn" type="button" ${view.isLoading ? "disabled" : ""}>${tr("重置")}</button>
            </div>
          </div>
        </section>
        <section class="agent-workbench">
          <aside class="card agent-sidebar-list">
            <div class="section-title">
              <h3>${escapeHtml(data.leftPane?.title || "当前看板上下文")}</h3>
              <span class="small muted">Revision ${Number(view.boardRevision || data.session?.boardRevision || 0)}</span>
            </div>
            <div class="badge-bar business-board-scope-bar">
              ${(data.leftPane?.scopeItems || []).map((item) => `<span class="pill neutral">${escapeHtml(item.label || "")} · ${escapeHtml(item.value || "")}</span>`).join("")}
            </div>
            ${hasBoard ? `
              <section class="business-board-sidebar-section">
                <strong>${tr("看板结构")}</strong>
                <div class="list">
                  ${(data.leftPane?.outline || []).map((item) => `<div class="list-item business-board-outline-item"><strong>${escapeHtml(item.title || "")}</strong><span class="small muted">${escapeHtml(item.type || "")}</span></div>`).join("") || '<div class="empty">尚未生成模块</div>'}
                </div>
              </section>
              <section class="business-board-sidebar-section">
                <strong>${tr("最近变更")}</strong>
                <div class="list">
                  ${recentChanges.map((item) => `<div class="list-item business-board-patch-item"><strong>${escapeHtml(aiBusinessBoardPatchLabel(item.op))}</strong><span class="small muted">${escapeHtml(item.reason || "")}</span></div>`).join("") || '<div class="empty">暂无变更</div>'}
                </div>
              </section>
            ` : `
              <section class="business-board-sidebar-section">
                <div class="empty business-board-prelaunch-empty">${tr("先在右侧输入需求，模型会为你生成页面。")}</div>
              </section>
            `}
          </aside>
          <div class="agent-main-panel ai-business-board-canvas">
            ${hasBoard ? `
              <section class="card business-board-hero-card">
                <div class="section-title">
                  <div>
                    <span class="master-page-kicker">Business Board</span>
                    <h3>${escapeHtml(board.title || "业务看板")}</h3>
                    <div class="badge-bar business-board-template-row">
                      ${boardTemplate.label ? `<span class="pill primary business-board-template-chip">${escapeHtml(boardTemplate.label)}</span>` : ""}
                      ${boardTemplate.reason ? `<span class="small muted business-board-template-reason">${escapeHtml(boardTemplate.reason)}</span>` : ""}
                    </div>
                  </div>
                  <span class="small muted">Session ${escapeHtml(view.sessionId || data.session?.sessionId || "--")}</span>
                </div>
                <p class="business-board-summary-copy">${escapeHtml(board.summary || "")}</p>
              </section>
              <div class="business-board-section-grid is-${escapeHtml(boardLayout.canvasVariant || "two-column")} density-${escapeHtml(boardLayout.density || "comfortable")}">
              ${moduleGroups.map((group) => renderAiBusinessBoardGroup(group, boardLayout)).join("")}
              </div>
            ` : `
              <section class="card business-board-empty-state">
                <div class="business-board-empty-canvas"></div>
              </section>
            `}
          </div>
          <aside class="card agent-chat-panel">
            <div class="section-title">
              <h3>${tr("AI 看板助手")}</h3>
              <span class="small muted">${escapeHtml((data.currentPlant || {}).label || data.filters?.plantId || "")}</span>
            </div>
            <div class="notice">${escapeHtml(data.rightPane?.intro || "")}</div>
            <div class="quick-prompt-grid">
              ${(data.rightPane?.quickPrompts || []).map((item) => `<button class="btn secondary" data-ai-business-board-prompt="${escapeHtml(item)}" type="button" ${view.isLoading ? "disabled" : ""}>${escapeHtml(item)}</button>`).join("")}
            </div>
            <div class="agent-conversation">
              ${loadingConversation.map((item) => `
                <div class="agent-message ${item.role === "assistant" ? "assistant" : "user"}">
                  <div class="agent-message-title"><strong>${item.role === "assistant" ? "AI看板助手" : "业务用户"}</strong></div>
                  <p>${escapeHtml(item.content || "")}</p>
                  ${item.role === "assistant" && (item.source || item.provider || item.modelVersion) ? `
                    <div class="agent-message-meta">
                      <span>source：${escapeHtml(item.source || "--")}</span>
                      <span>provider：${escapeHtml(item.provider || "--")}</span>
                      <span>modelVersion：${escapeHtml(item.modelVersion || "--")}</span>
                    </div>
                  ` : ""}
                  ${item.role === "assistant" && item.source === "guardrail" ? `<div class="agent-fallback-warning">当前证据不足：系统已阻止高风险推断，请缩小范围或补充更明确的问题。</div>` : ""}
                </div>
              `).join("")}
            </div>
            <div class="field">
              <label>${tr("输入您的问题")}</label>
              <textarea id="ai-business-board-question-input" placeholder="${tr("请描述你想要生成或调整的业务看板")}" ${view.isLoading ? "disabled" : ""}>${escapeHtml(view.draftQuestion || "")}</textarea>
            </div>
            <div class="button-row">
              <button class="btn primary" id="ai-business-board-ask-btn" type="button" ${view.isLoading ? "disabled" : ""}>${view.isLoading ? tr("生成中...") : tr("生成看板")}</button>
            </div>
          </aside>
        </section>
      </div>
    `,
  );
}

function updateRoutingRecommendationView(patch) {
  state.routingRecommendationView = {
    ...getRoutingRecommendationView(),
    ...patch,
    dynamicParams: {
      ...getRoutingRecommendationView().dynamicParams,
      ...(patch.dynamicParams || {}),
    },
  };
}

function aiPredictionChart(chart) {
  const primarySeries = (chart.series || [])[0] || {};
  const points = (primarySeries.points || primarySeries.values || []).map((value) => Number(value || 0));
  return trendChart({
    title: chart.title || "趋势分析",
    labels: chart.labels || [],
    series: (chart.series || []).map((item) => ({
      name: item.name,
      color: item.color,
      points: (item.points || item.values || []).map((value) => Number(value || 0)),
    })),
    summary: {
      highlight: chart.title || "--",
      total: points.reduce((sum, value) => sum + value, 0),
    },
  });
}

function loginPage(error = "") {
  return `
    <div class="login-shell">
      <section class="login-hero">
        <div class="brand-mark">G</div>
        <div>
          <h1 class="hero-title">${tr("GTMS运输管理系统")}</h1>
          <p class="hero-subtitle">${tr("首页原型对齐")}</p>
        </div>
      </section>
      <section class="login-panel">
        <div class="login-card feature-card">
          <h2>${tr("欢迎登录")}</h2>
          <p class="muted">${tr("密码")}：<code>gtms123</code></p>
          ${error ? `<div class="notice" style="margin-top:16px;">${error}</div>` : ""}
          <form id="login-form" class="form-grid single" style="margin-top:22px;">
            <div class="field">
              <label>${tr("用户名 / 邮箱")}</label>
              <input name="username" value="john.doe@yanfeng.com" />
            </div>
            <div class="field">
              <label>${tr("密码")}</label>
              <input name="password" type="password" value="gtms123" />
            </div>
            <div class="button-row"><button class="btn primary" type="submit">${tr("登录系统")}</button></div>
          </form>
          <div class="panel" style="margin-top:18px;">
            <strong>${tr("示例账号")}</strong>
            <p class="small muted" style="margin-top:10px;">planner-1 / finance-1 / procurement-1 / plant-1 / admin-1</p>
          </div>
        </div>
      </section>
    </div>
  `;
}

function shell(title, subtitle, content) {
  const user = state.bootstrap?.currentUser || state.session?.user || {};
  const path = location.pathname;
  const collapsed = Boolean(state.ui?.sidebarCollapsed);
  const languages = state.bootstrap?.i18n?.languages || ["zh-CN", "en-US", "es-ES"];
  const navGroups = [
    { title: "运营中心", links: [["/dashboard", "仪表板", "仪"], ["/orders", "运单", "运"], ["/loading-rate", "装载率", "装"], ["/invoices", "发票", "票"], ["/approvals", "审批", "审"]] },
    { title: "智能调度", links: [["/ai-business-board", "AI业务看板", "板"], ["/ai-prediction", "AI预测", "AI"], ["/routing-recommendations", "路径推荐", "推"], ["/execution-documents", "执行单", "执"]] },
    { title: "主数据与设置", links: [["/contracts", "合同", "合"], ["/suppliers", "供应商", "供"], ["/users", "用户", "用"], ["/settings/language", "语言", "语"], ["/settings/tolerance-rules", "容差规则", "容"], ["/ai-tasks", "AI任务", "AI"]] },
  ];
  return `
    <div class="app-shell">
      <aside class="sidebar ${collapsed ? "collapsed" : ""}">
        <div class="brand">
          <div class="brand-mark">G</div>
          <div class="brand-copy">
            <h1>${tr("GTMS运输管理系统")}</h1>
            <p>${tr("首页原型对齐")}</p>
          </div>
        </div>
        <button class="btn ghost sidebar-toggle" id="sidebar-toggle" type="button" aria-label="${collapsed ? tr("查询") : tr("关闭")}">
          <span>${collapsed ? "»" : "«"}</span>
          <span class="sidebar-toggle-label">${collapsed ? "»" : "«"}</span>
        </button>
        ${navGroups.map((group) => `
          <div class="nav-group">
            <p class="nav-title">${tr(group.title)}</p>
            ${group.links.map(([href, label, short]) => `<a class="nav-link ${path === href ? "active" : ""}" href="${href}" data-route="${href}">
              <span class="nav-link-main">
                <span class="nav-link-short">${short}</span>
                <span class="nav-link-label">${tr(label)}</span>
              </span>
              <span class="nav-link-trailing">›</span>
            </a>`).join("")}
          </div>
        `).join("")}
      </aside>
      <main class="main">
        <div class="topbar">
          <div><h2>${tr(title)}</h2><p>${tr(subtitle)}</p></div>
          <div class="topbar-actions topbar-control-group topbar-control-strip">
            <div class="topbar-language-card topbar-language-inline topbar-tool-chip">
              <label class="small muted topbar-language-label" for="language-switch">${tr("语言")}</label>
              <select id="language-switch" class="topbar-select">
                ${languages.map((item) => `<option value="${item}" ${currentLanguage() === item ? "selected" : ""}>${item}</option>`).join("")}
              </select>
            </div>
            <div class="user-chip topbar-tool-chip">
              <div class="avatar">${initials(user.name)}</div>
              <div class="user-chip-copy"><strong>${user.name || ""}</strong><div class="small muted">${displayText(user.role || "")}</div></div>
            </div>
            <button class="btn ghost topbar-action-btn topbar-logout-chip" id="logout-btn">${tr("退出")}</button>
          </div>
        </div>
        ${content}
      </main>
    </div>
  `;
}

function section(title, body, extra = "") {
  return `<section class="card"><div class="section-title"><h3>${tr(title)}</h3>${extra}</div>${body}</section>`;
}

function overviewCards(cards) {
  return `
    <section class="dashboard-overview">
      ${cards.map((card) => `
        <div class="overview-card">
          <div class="overview-card-head">
            <span class="pill ${card.tone || "primary"}">${card.label}</span>
            <span class="small muted">${card.delta || ""}</span>
          </div>
          <strong>${card.value}</strong>
          <p>${card.helper || ""}</p>
        </div>
      `).join("")}
    </section>
  `;
}

function trendChart(trend) {
  const width = 560;
  const height = 240;
  const padding = 36;
  const series = trend.series || [];
  const labels = trend.labels || [];
  const allPoints = series.flatMap((item) => item.points || []);
  const maxValue = Math.max(1, ...allPoints);
  const innerWidth = width - padding * 2;
  const innerHeight = height - padding * 2;

  const pointX = (index) => padding + (labels.length <= 1 ? innerWidth / 2 : (innerWidth / (labels.length - 1)) * index);
  const pointY = (value) => padding + innerHeight - (value / maxValue) * innerHeight;

  const gridLines = Array.from({ length: 4 }, (_, index) => {
    const value = Math.round((maxValue / 4) * (index + 1));
    const y = pointY(value);
    return `<g><line x1="${padding}" y1="${y}" x2="${width - padding}" y2="${y}" class="chart-grid-line"></line><text x="8" y="${y + 4}" class="chart-grid-text">${value}</text></g>`;
  }).join("");

  const lineSeries = series.map((item) => {
    const points = (item.points || []).map((value, index) => `${pointX(index)},${pointY(value)}`).join(" ");
    return `
      <polyline fill="none" stroke="${item.color || "#1842b4"}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" points="${points}"></polyline>
      ${(item.points || []).map((value, index) => `<circle cx="${pointX(index)}" cy="${pointY(value)}" r="4" fill="${item.color || "#1842b4"}"></circle>`).join("")}
    `;
  }).join("");

  return `
    <div class="trend-card">
      <div class="trend-meta">
        <div>
          <strong>${trend.summary?.highlight || "--"}</strong>
          <p class="small muted">峰值日期 · 总量 ${trend.summary?.total ?? 0}</p>
        </div>
        <div class="chart-legend">
          ${series.map((item) => `<span><i style="background:${item.color || "#1842b4"}"></i>${item.name}</span>`).join("")}
        </div>
      </div>
      <svg viewBox="0 0 ${width} ${height}" class="trend-chart" role="img" aria-label="${trend.title}">
        ${gridLines}
        <line x1="${padding}" y1="${height - padding}" x2="${width - padding}" y2="${height - padding}" class="chart-axis"></line>
        ${lineSeries}
        ${labels.map((label, index) => `<text x="${pointX(index)}" y="${height - 10}" text-anchor="middle" class="chart-label">${label.length > 5 ? label.slice(5) : label}</text>`).join("")}
      </svg>
    </div>
  `;
}

function recentDataList(recentData) {
  return `
    <div class="recent-data-list">
      ${recentData.items.map((item) => `
        <a class="recent-data-item" href="${item.route}" data-route="${item.route}">
          <div class="recent-data-copy">
            <span class="small muted">${item.eyebrow}</span>
            <strong>${item.title}</strong>
            <p>${item.meta}</p>
            <span class="small muted">${item.detail}</span>
          </div>
          <div class="recent-data-side">
            ${badge(item.statusLabel)}
            <span class="small muted">${item.value || ""}</span>
          </div>
        </a>
      `).join("")}
    </div>
  `;
}

function getMasterDataView(route) {
  if (!state.masterDataViews[route]) {
    state.masterDataViews[route] = { filters: {}, editingId: null };
  }
  return state.masterDataViews[route];
}

function updateMasterDataView(route, patch) {
  const current = getMasterDataView(route);
  state.masterDataViews[route] = { ...current, ...patch, filters: { ...current.filters, ...(patch.filters || {}) } };
}

function updateOrderView(patch) {
  state.orderView = { ...state.orderView, ...patch, filters: { ...(state.orderView.filters || {}), ...(patch.filters || {}) } };
}

function updateLoadingRateView(patch) {
  state.loadingRateView = { ...state.loadingRateView, ...patch, filters: { ...(state.loadingRateView.filters || {}), ...(patch.filters || {}) } };
}

function updateInvoiceView(patch) {
  state.invoiceView = { ...state.invoiceView, ...patch, filters: { ...(state.invoiceView.filters || {}), ...(patch.filters || {}) } };
}

function updateApprovalView(patch) {
  state.approvalView = { ...state.approvalView, ...patch, filters: { ...(state.approvalView.filters || {}), ...(patch.filters || {}) } };
}

function updateAiTaskView(patch) {
  state.aiTaskView = { ...state.aiTaskView, ...patch, filters: { ...(state.aiTaskView.filters || {}), ...(patch.filters || {}) } };
}

async function copyText(value) {
  const text = String(value || "");
  if (navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  window.prompt("复制以下内容", text);
}

function buildQueryString(filters = {}) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      params.set(key, value);
    }
  });
  const query = params.toString();
  return query ? `?${query}` : "";
}

async function downloadExportFile(url, filename) {
  const response = await fetch(url, {
    headers: state.session?.user?.userId ? { "X-GTMS-User": state.session.user.userId } : {},
  });
  if (!response.ok) {
    throw new Error("导出失败");
  }
  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(objectUrl);
}

function resolveFieldOptions(field, data) {
  if (field.options) return field.options;
  if (field.metaKey) return data?.meta?.filters?.[field.metaKey] || [];
  return [];
}

function optionValue(option) {
  return typeof option === "object" ? option.value : option;
}

function optionLabel(option, displayType = "") {
  const raw = typeof option === "object" ? option.label ?? option.value : option;
  return displayType ? displayText(raw) : tr(raw);
}

function renderMasterDataField(field, value, data, disabled = false) {
  const safeValue = escapeHtml(value ?? "");
  if (field.type === "select") {
    const options = resolveFieldOptions(field, data);
    return `
      <div class="field">
        <label>${tr(field.label)}</label>
        <select name="${field.name}" ${disabled ? "disabled" : ""}>
          <option value="">${tr("请选择")}</option>
          ${options.map((option) => `<option value="${escapeHtml(optionValue(option))}" ${String(optionValue(option)) === String(value ?? "") ? "selected" : ""}>${escapeHtml(optionLabel(option, field.displayType))}</option>`).join("")}
        </select>
      </div>
    `;
  }
  if (field.type === "textarea") {
    return `
      <div class="field field-span-2">
        <label>${tr(field.label)}</label>
        <textarea name="${field.name}" ${disabled ? "disabled" : ""}>${safeValue}</textarea>
      </div>
    `;
  }
  return `
    <div class="field">
      <label>${tr(field.label)}</label>
      <input
        name="${field.name}"
        type="${field.type || "text"}"
        value="${safeValue}"
        ${field.placeholder ? `placeholder="${escapeHtml(tr(field.placeholder))}"` : ""}
        ${field.step ? `step="${field.step}"` : ""}
        ${field.required ? "required" : ""}
        ${disabled ? "disabled" : ""}
      />
    </div>
  `;
}

function renderMasterFormBody(config, draft, data, editingItem) {
  if (!config.formGroups?.length) {
    return `<form id="master-form" class="form-grid">
      ${config.formFields.map((field) => renderMasterDataField(field, draft[field.name] || "", data, Boolean(editingItem && field.name === config.idField))).join("")}
    </form>`;
  }
  return `
    <form id="master-form" class="content-grid">
      ${config.formGroups.map((group) => `
        <section class="drawer-group">
          <div class="drawer-group-title">${tr(group.title)}</div>
          <div class="form-grid">
            ${group.fields.map((fieldName) => {
              const field = config.formFields.find((item) => item.name === fieldName);
              return field ? renderMasterDataField(field, draft[field.name] || "", data, Boolean(editingItem && field.name === config.idField)) : "";
            }).join("")}
          </div>
        </section>
      `).join("")}
    </form>
  `;
}

function renderMasterColumnCell(column, item) {
  if (column.renderHtml) {
    return column.renderHtml(item);
  }
  const value = column.render ? column.render(item) : item[column.key] ?? "";
  return escapeHtml(tr(value));
}

function renderMasterMoreMenu(config, item, isOpen) {
  const actions = config.moreActions ? config.moreActions(item) : [];
  return `
    <div class="more-menu-wrap">
      <button class="btn ghost" type="button" data-master-more="${item[config.idField]}">更多</button>
      ${isOpen ? `
        <div class="more-menu">
          ${actions.map((action) => `<button class="more-menu-item" type="button" data-master-action="${action.action}" data-master-value="${escapeHtml(action.value || "")}">${tr(action.label)}</button>`).join("")}
        </div>
      ` : ""}
    </div>
  `;
}

function renderMasterDataPageContent(config, data) {
  const view = getMasterDataView(config.route);
  const editingItem =
    view.editingId && view.editingId !== "__new__"
      ? data.items.find((item) => String(item[config.idField]) === String(view.editingId))
      : null;
  const draft = view.editingId === "__new__" ? {} : editingItem || {};
  const modeLabel = view.editingId === "__new__" ? tr("新增记录") : editingItem ? `${tr("新增 / 编辑")} ${draft[config.idField]}` : tr("新增 / 编辑");
  const filters = view.filters || {};
  const drawerOpen = Boolean(view.editingId);
  return `
    <div class="content-grid master-page-shell">
      <section class="card master-page-header">
        <div>
          <span class="master-page-kicker">${tr("管理列表")}</span>
          <h3>${tr(config.title)}</h3>
          <p>${tr(config.subtitle)}</p>
          <p class="master-page-summary">${tr(config.summary || "统一字段维护、查询筛选与结果导出。")}</p>
        </div>
        <div class="button-row master-page-actions">
          <button class="btn ghost" id="master-export-btn" type="button">${tr(config.exportLabel || "导出当前结果")}</button>
          <button class="btn primary" id="master-add-btn" type="button">${tr(config.createLabel || "新增记录")}</button>
        </div>
      </section>
      <section class="card master-filter-card">
        <div class="section-title">
          <h3>${tr("查询筛选")}</h3>
          <div class="button-row" style="margin-top:0;">
            <button class="btn secondary" id="master-search-btn" type="button">${tr("查询")}</button>
            <button class="btn ghost" id="master-reset-btn" type="button">${tr("重置")}</button>
          </div>
        </div>
        <form id="master-search-form" class="form-grid">
          ${config.queryFields.map((field) => renderMasterDataField(field, filters[field.name] || "", data)).join("")}
        </form>
      </section>
      <section class="card master-table-card">
        <div class="section-title">
          <h3>${tr("管理列表")}</h3>
          <span class="small muted">当前 ${data.items.length} 条</span>
        </div>
        ${table(
          [...config.columns.map((column) => tr(column.label)), tr("操作")],
          data.items.map((item) => [
            ...config.columns.map((column) => renderMasterColumnCell(column, item)),
            `<div class="button-row master-row-actions">
              <button class="btn secondary" type="button" data-master-edit="${item[config.idField]}">编辑</button>
              ${renderMasterMoreMenu(config, item, String(view.openMenuId || "") === String(item[config.idField]))}
            </div>`,
          ]),
        )}
      </section>
      ${drawerOpen ? `
        <div class="drawer-backdrop" id="master-drawer-backdrop"></div>
        <aside class="drawer-panel">
          <div class="drawer-panel-head">
            <div>
              <span class="master-page-kicker">维护表单</span>
              <h3>${modeLabel}</h3>
              <p>${tr("使用统一后台模板维护当前页面数据。")}</p>
            </div>
            <button class="btn ghost" id="master-cancel-btn" type="button">${tr("关闭")}</button>
          </div>
          ${renderMasterFormBody(config, draft, data, editingItem)}
          <div class="button-row drawer-panel-actions">
            <button class="btn ghost" id="master-drawer-reset-btn" type="button">${tr("重置表单")}</button>
            <button class="btn primary" id="master-save-btn" type="button">${view.editingId === "__new__" ? tr("创建记录") : tr("保存变更")}</button>
          </div>
        </aside>
      ` : ""}
    </div>
  `;
}

async function renderMasterDataPage(config) {
  const view = getMasterDataView(config.route);
  const data = await api(`${config.apiPath}${buildQueryString(view.filters)}`);
  return shell("主数据与设置", "统一后台管理模板", renderMasterDataPageContent(config, data));
}

async function renderDashboard() {
  const data = await api("/api/dashboard");
  return shell(
    "首页概览",
    "按原型首页节奏重组概览、最近数据与趋势图。",
    `
      <div class="content-grid">
        ${section("概览", overviewCards(data.overview || data.cards || []))}
        <div class="dashboard-main-grid">
          ${section("最近数据", `
            <p class="section-copy">${data.recentData?.description || ""}</p>
            ${recentDataList(data.recentData || { items: [] })}
          `, `<button class="btn ghost" data-route="/orders">查看运单</button>`)}
          ${section("趋势图", `
            <p class="section-copy">${data.trend?.description || ""}</p>
            ${trendChart(data.trend || { labels: [], series: [], summary: {} })}
          `)}
        </div>
        ${section("概览补充", `
          <div class="badge-bar">${Object.entries(data.statusBreakdown || {}).map(([label, count]) => `<span class="pill neutral">${displayText(label)}：${count}</span>`).join("")}</div>
          <div class="dashboard-support-grid">
            <div class="panel">
              <strong>${tr("AI任务进度")}</strong>
              <div class="list" style="margin-top:12px;">${(data.aiTasks || []).map((task) => `<div class="list-item"><strong>${task.title}</strong><p class="small muted">${task.summary}</p><div style="margin-top:10px;">${badge(task.status)}</div></div>`).join("")}</div>
            </div>
            <div class="panel">
              <strong>${tr("最新活动")}</strong>
              <div class="timeline" style="margin-top:12px;">${(data.recentActivities || []).slice(0, 6).map((item) => `<div class="timeline-item"><div class="timeline-dot"></div><div><strong>${item.action}</strong><p class="small muted">${item.user} · ${item.time} · ${item.entityType}:${item.entityId}</p></div></div>`).join("")}</div>
            </div>
          </div>
        `)}
      </div>
    `,
  );
}

async function renderOrders() {
  const filters = state.orderView.filters || {};
  const data = await api(`/api/orders${buildQueryString(filters)}`);
  return shell(
    "运单与执行",
    "统一订单执行模板",
    `
      <div class="content-grid operations-page-shell">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("运营列表")}</span>
            <h3>${orderPageConfig.title}</h3>
            <p>${orderPageConfig.subtitle}</p>
            <p class="master-page-summary">${tr("统一查看运单状态、运输方向、提货时间与执行明细。")}</p>
          </div>
          <div class="button-row master-page-actions">
            <button class="btn primary" data-route="/orders/new">${tr("新建运单")}</button>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>查询筛选</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="order-search-btn" type="button">查询</button>
              <button class="btn ghost" id="order-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>关键字</label>
              <input id="order-search" value="${escapeHtml(filters.q || "")}" placeholder="运单号 / 承运商 / 路线" />
            </div>
            <div class="field">
              <label>业务状态</label>
              <select id="order-status-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.statuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.status === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>运输方向</label>
              <select id="order-direction-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.directions || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.direction === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>运单列表</h3>
            <span class="small muted">当前 ${data.items.length} 条</span>
          </div>
          ${table(["运单号", "业务状态", "承运商", "路线", "运输方向", "提货日期", "计划量", "操作"], data.items.map((item) => [
            `<a href="/orders/${item.orderId}" data-route="/orders/${item.orderId}">${item.tripNo}</a>`,
            badge(item.statusLabel),
            item.carrierName,
            item.routeDesc,
            displayText(item.direction),
            item.pickupDate,
            item.plannedQty,
            `<div class="button-row master-row-actions"><button class="btn secondary" data-route="/orders/${item.orderId}">详情</button></div>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderOrderCreate() {
  const meta = await api("/api/orders/meta");
  return shell(
    "运单与执行",
    "统一订单执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("维护表单")}</span>
            <h3>${orderPageConfig.createTitle}</h3>
            <p>${tr("按统一创建模板录入运单基础信息、承运关系与执行计划。")}</p>
            <p class="master-page-summary">${tr("创建后会立即进入运单、装载率、发票与审批后续流程。")}</p>
          </div>
          <div class="button-row master-page-actions">
            <button class="btn ghost" data-route="/orders">${tr("返回列表")}</button>
          </div>
        </section>
        ${section("基础信息", `
          <form id="order-create-form" class="content-grid" style="margin-top:8px;">
            <section class="drawer-group">
              <div class="drawer-group-title">基础信息</div>
              <div class="form-grid">
                <div class="field"><label>运单号</label><input name="tripNo" value="TRIP-${Date.now().toString().slice(-6)}" /></div>
                <div class="field"><label>计划量</label><input name="plannedQty" type="number" value="100" /></div>
                <div class="field"><label>业务单元</label><input name="businessUnit" value="${meta.contracts[0]?.bu || "BU01"}" /></div>
                <div class="field"><label>工厂</label><input name="plantId" value="${meta.contracts[0]?.plantId || "PLANT-001"}" /></div>
              </div>
            </section>
            <section class="drawer-group">
              <div class="drawer-group-title">合同与承运</div>
              <div class="form-grid">
                <div class="field"><label>合同</label><select name="contractId">${meta.contracts.map((item) => `<option value="${item.contractId}">${item.contractId} · ${item.routeDesc}</option>`).join("")}</select></div>
                <div class="field"><label>供应商</label><select name="supplierId">${meta.suppliers.map((item) => `<option value="${item.supplierId}">${item.name}</option>`).join("")}</select></div>
                <div class="field"><label>承运商名称</label><input name="carrierName" value="${meta.suppliers[0]?.name || ""}" /></div>
                <div class="field"><label>币种</label><input name="currency" value="${meta.contracts[0]?.currency || "USD"}" /></div>
              </div>
            </section>
            <section class="drawer-group">
              <div class="drawer-group-title">路线与时间</div>
              <div class="form-grid">
                <div class="field"><label>路线ID</label><input name="routeId" value="${meta.contracts[0]?.routeId || ""}" /></div>
                <div class="field"><label>路线描述</label><input name="routeDesc" value="${meta.contracts[0]?.routeDesc || ""}" /></div>
                <div class="field"><label>提货日期</label><input name="pickupDate" type="date" /></div>
                <div class="field"><label>运输方向</label><select name="direction">${meta.directions.map((item) => `<option value="${item}">${displayText(item)}</option>`).join("")}</select></div>
                <div class="field"><label>起始城市</label><input name="fromCity" value="Detroit" /></div>
                <div class="field"><label>目的城市</label><input name="toCity" value="Monterrey" /></div>
              </div>
            </section>
            <section class="drawer-group">
              <div class="drawer-group-title">装运信息</div>
              <div class="form-grid">
                <div class="field"><label>拖车类型</label><select name="trailerType">${meta.trailerTypes.map((item) => `<option>${item}</option>`).join("")}</select></div>
                <div class="field"><label>包装类型</label><select name="packagingType">${meta.packagingTypes.map((item) => `<option>${item}</option>`).join("")}</select></div>
              </div>
            </section>
            <div class="button-row">
              <button class="btn secondary" type="button" data-route="/orders">取消</button>
              <button class="btn primary" type="submit">创建运单</button>
            </div>
          </form>
        `)}
      </div>
    `,
  );
}

async function renderOrderDetail(orderId) {
  const [detail, activities] = await Promise.all([api(`/api/orders/${orderId}`), api(`/api/orders/${orderId}/activities`)]);
  const item = detail.item;
  return shell(
    "运单与执行",
    "统一订单执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("业务详情")}</span>
            <h3>${orderPageConfig.detailTitle}</h3>
            <p>${tr("查看运单执行状态、运输计划与业务快照。")}</p>
            <div class="badge-bar" style="margin-top:12px;">${badge(item.statusLabel)}</div>
          </div>
          <div class="button-row master-page-actions">
            <button class="btn ghost" data-route="/orders">${tr("返回列表")}</button>
          </div>
        </section>
        <div class="split-grid">
          ${section("业务快照", `
            <div class="detail-grid">
              ${[
                ["承运商", item.carrierName],
                ["路线", item.routeDesc],
                ["运输方向", displayText(item.direction)],
                ["提货日期", item.pickupDate],
                ["计划量", item.plannedQty],
                ["确认装载率", item.confirmedLoadingRate ?? "--"],
              ].map(([label, value]) => `<div class="detail-item"><span class="small muted">${label}</span><strong>${value}</strong></div>`).join("")}
            </div>
            <div class="panel"><strong>业务快照</strong><pre style="white-space:pre-wrap;word-break:break-word;">${escapeHtml(JSON.stringify(item.snapshot, null, 2))}</pre></div>
          `)}
          ${section("活动轨迹", activities.items.length ? `<div class="timeline">${activities.items.map((activity) => `<div class="timeline-item"><div class="timeline-dot"></div><div><strong>${activity.action}</strong><p class="small muted">${activity.user} · ${activity.time}</p></div></div>`).join("")}</div>` : `<div class="empty">暂无活动</div>`)}
        </div>
      </div>
    `,
  );
}

async function renderLoadingRates() {
  const filters = state.loadingRateView.filters || {};
  const [records, orders] = await Promise.all([api(`/api/loading-rates${buildQueryString(filters)}`), api("/api/orders")]);
  return shell(
    "装载率与识别",
    "统一识别执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("识别列表")}</span>
            <h3>${loadingRatePageConfig.title}</h3>
            <p>${loadingRatePageConfig.subtitle}</p>
            <p class="master-page-summary">${tr("统一查看识别记录、业务状态、关联运单与人工确认进度。")}</p>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>查询筛选</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="loading-search-btn" type="button">查询</button>
              <button class="btn ghost" id="loading-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>关联运单</label>
              <select id="loading-order-filter">
                <option value="">请选择</option>
                ${(records.meta?.filters?.orders || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.orderId === item ? "selected" : ""}>${item}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>业务状态</label>
              <select id="loading-status-filter">
                <option value="">请选择</option>
                ${(records.meta?.filters?.statuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.status === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
          </div>
        </section>
        ${section("识别上传", `
          <form id="loading-upload-form" class="form-grid">
            <div class="field"><label>关联运单</label><select name="orderId">${orders.items.map((item) => `<option value="${item.orderId}">${item.tripNo} · ${item.routeDesc}</option>`).join("")}</select></div>
            <div class="field"><label>上传图片</label><input name="imageFile" type="file" accept="image/*" /></div>
            <div class="button-row" style="margin-top:22px;"><button class="btn primary" type="submit">上传并识别</button></div>
          </form>
        `)}
        <section class="card master-table-card">
          <div class="section-title">
            <h3>记录列表</h3>
            <span class="small muted">当前 ${records.items.length} 条</span>
          </div>
          ${table(["记录编号", "关联运单", "AI结果", "置信度", "可视化证据", "确认结果", "业务状态", "操作"], records.items.map((item) => [
            item.id,
            item.orderId,
            item.aiResult ?? "--",
            item.confidence ?? "--",
            item.visualEvidence?.summary
              ? `<div class="cell-wrap cell-wrap-md">
                  <div>${escapeHtml(item.visualEvidence.summary)}</div>
                  ${item.visualEvidence.previewDataUrl ? `<div style="margin-top:8px;"><a href="${item.visualEvidence.previewDataUrl}" target="_blank" rel="noreferrer">查看证据</a></div>` : ""}
                </div>`
              : item.manualReviewReason
                ? `<span class="small muted">${escapeHtml(item.manualReviewReason)}</span>`
                : "--",
            item.confirmedResult ?? "--",
            badge(item.status),
            item.status === "recognized"
              ? `<div class="button-row master-row-actions"><button class="btn secondary" data-confirm-loading="${item.id}" data-version="${item.version}" data-result="${item.aiResult || 80}">确认</button></div>`
              : item.status === "manual_review_required"
                ? `<span class="small muted">请人工处理</span>`
              : `<span class="small muted">已处理</span>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderInvoices() {
  const filters = state.invoiceView.filters || {};
  const [invoices, orders] = await Promise.all([api(`/api/invoices${buildQueryString(filters)}`), api("/api/orders")]);
  return shell(
    "发票与结算",
    "统一发票执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("结算列表")}</span>
            <h3>${invoicePageConfig.title}</h3>
            <p>${invoicePageConfig.subtitle}</p>
            <p class="master-page-summary">${tr("统一查看识别状态、校验结果、金额与审批提交进度。")}</p>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>查询筛选</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="invoice-search-btn" type="button">查询</button>
              <button class="btn ghost" id="invoice-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>OCR状态</label>
              <select id="invoice-ocr-filter">
                <option value="">请选择</option>
                ${(invoices.meta?.filters?.ocrStatuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.ocrStatus === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>校验状态</label>
              <select id="invoice-verify-filter">
                <option value="">请选择</option>
                ${(invoices.meta?.filters?.verifyStatuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.verifyStatus === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
          </div>
        </section>
        ${section("发票上传", `
          <form id="invoice-upload-form" class="form-grid">
            <div class="field"><label>关联运单</label><select name="orderId">${orders.items.map((item) => `<option value="${item.orderId}">${item.tripNo}</option>`).join("")}</select></div>
            <div class="field"><label>总金额</label><input name="amountTotal" type="number" step="0.01" value="200" /></div>
            <div class="field"><label>币种</label><input name="currency" value="USD" /></div>
            <div class="button-row" style="margin-top:22px;"><button class="btn primary" type="submit">上传并解析</button></div>
          </form>
        `)}
        <section class="card master-table-card">
          <div class="section-title">
            <h3>发票列表</h3>
            <span class="small muted">当前 ${invoices.items.length} 条</span>
          </div>
          ${table(["发票号", "关联运单", "金额", "OCR状态", "校验状态", "操作"], invoices.items.map((item) => [
            `<a href="/invoices/${item.invoiceId}" data-route="/invoices/${item.invoiceId}">${item.invoiceId}</a>`,
            item.orderId,
            `${item.currency} ${item.totalAmount}`,
            badge(item.ocrStatus),
            badge(item.verifyStatus),
            `<div class="button-row master-row-actions"><button class="btn ghost" data-route="/invoices/${item.invoiceId}">详情</button>${!item.approval ? `<button class="btn secondary" data-submit-approval="${item.invoiceId}">提交审批</button>` : ""}</div>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderInvoiceDetail(invoiceId) {
  const data = await api(`/api/invoices/${invoiceId}`);
  const item = data.item;
  return shell(
    "发票与结算",
    "统一发票执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("业务详情")}</span>
            <h3>${invoicePageConfig.detailTitle}</h3>
            <p>${tr("查看识别结果、校验状态与审批提交信息。")}</p>
            <p class="master-page-summary">${tr("统一展示发票金额、OCR结果、校验结论与审批快照。")}</p>
          </div>
          <div class="button-row master-page-actions"><button class="btn secondary" data-route="/invoices">${tr("返回列表")}</button>${!item.approval ? `<button class="btn primary" data-submit-approval="${item.invoiceId}">${tr("提交审批")}</button>` : ""}</div>
        </section>
        <div class="split-grid">
          ${section("识别摘要", `
            <div class="detail-grid">
              ${[
                ["关联运单", item.orderId],
                ["金额", `${item.currency} ${item.totalAmount}`],
                ["OCR状态", item.ocrStatus],
                ["校验状态", item.verifyStatus],
                ["承运商", item.order.carrierName],
                ["路线", item.order.routeDesc],
              ].map(([label, value]) => `<div class="detail-item"><span class="small muted">${label}</span><strong>${value}</strong></div>`).join("")}
            </div>
            <div class="panel"><strong>识别结果</strong><pre style="white-space:pre-wrap;word-break:break-word;">${escapeHtml(JSON.stringify(item.parsedPayload, null, 2))}</pre></div>
          `)}
          ${section("校验与审批", `
            <div class="panel"><strong>校验结果</strong><pre style="white-space:pre-wrap;word-break:break-word;">${escapeHtml(JSON.stringify(item.toleranceDecision, null, 2))}</pre></div>
            <div class="panel"><strong>审批信息</strong>${item.approval ? `<pre style="white-space:pre-wrap;word-break:break-word;">${escapeHtml(JSON.stringify(item.approval, null, 2))}</pre>` : `<p class="muted">尚未提交审批</p>`}</div>
          `)}
        </div>
      </div>
    `,
  );
}

async function renderApprovals() {
  const filters = state.approvalView.filters || {};
  const data = await api(`/api/approvals${buildQueryString(filters)}`);
  return shell(
    "审批与流转",
    "统一审批执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("审批列表")}</span>
            <h3>${approvalPageConfig.title}</h3>
            <p>${approvalPageConfig.subtitle}</p>
            <p class="master-page-summary">${tr("统一查看审批状态、当前环节、差异金额与动作处理进度。")}</p>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>查询筛选</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="approval-search-btn" type="button">查询</button>
              <button class="btn ghost" id="approval-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>审批状态</label>
              <select id="approval-status-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.statuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.status === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>当前环节</label>
              <select id="approval-step-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.steps || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.step === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>审批列表</h3>
            <span class="small muted">当前 ${data.items.length} 条</span>
          </div>
          ${table(["审批号", "关联运单", "当前环节", "差异金额", "审批状态", "操作"], data.items.map((item) => [
            item.id,
            item.orderId,
            displayText(item.currentStep),
            `${item.currency} ${item.amount} / diff ${item.toleranceDiff}`,
            badge(item.status),
            item.status === "approved" || item.status === "rejected"
              ? `<span class="small muted">已处理</span>`
              : `<div class="button-row master-row-actions">
                  <button class="btn primary" data-approval-action="${item.id}" data-action="approve" data-version="${item.version}">批准</button>
                  <button class="btn danger" data-approval-action="${item.id}" data-action="reject" data-version="${item.version}">驳回</button>
                  <button class="btn secondary" data-approval-action="${item.id}" data-action="transfer" data-version="${item.version}">转交</button>
                </div>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderContractsPage() {
  return renderMasterDataPage(masterDataConfigs["/contracts"]);
}

async function renderSuppliersPage() {
  return renderMasterDataPage(masterDataConfigs["/suppliers"]);
}

async function renderUsersPage() {
  return renderMasterDataPage(masterDataConfigs["/users"]);
}

async function renderLanguageSettings() {
  return renderMasterDataPage(masterDataConfigs["/settings/language"]);
}

async function renderToleranceSettings() {
  return renderMasterDataPage(masterDataConfigs["/settings/tolerance-rules"]);
}

async function renderAiTasks() {
  const filters = state.aiTaskView.filters || {};
  const data = await api(`/api/ai-tasks${buildQueryString(filters)}`);
  return shell(
    "AI任务与摘要",
    "统一任务执行模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">${tr("任务列表")}</span>
            <h3>${aiTaskPageConfig.title}</h3>
            <p>${aiTaskPageConfig.subtitle}</p>
            <p class="master-page-summary">${tr("统一查看任务状态、负责人、更新时间与执行摘要。")}</p>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>${tr("任务筛选")}</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="ai-task-search-btn" type="button">查询</button>
              <button class="btn ghost" id="ai-task-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>任务状态</label>
              <select id="ai-task-status-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.statuses || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.status === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>负责人</label>
              <select id="ai-task-owner-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.owners || []).map((item) => `<option value="${escapeHtml(item)}" ${filters.owner === item ? "selected" : ""}>${item}</option>`).join("")}
              </select>
            </div>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>任务列表</h3>
            <span class="small muted">当前 ${data.items.length} 条</span>
          </div>
          ${table(["任务标题", "负责人", "任务状态", "更新时间", "摘要"], data.items.map((item) => [
            item.title,
            item.owner,
            badge(item.status),
            item.updatedAt,
            `<div class="cell-wrap cell-wrap-md">${escapeHtml(item.summary)}</div>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderAiPredictionPage() {
  const view = getAiPredictionView();
  const activeAgent = view.activeAgent || "insight";
  const agentState = getAiPredictionAgentState(activeAgent);
  const data = agentState.isLoading && agentState.lastData
    ? agentState.lastData
    : await api(`/api/ai-prediction${buildQueryString({ agent: activeAgent, ...(agentState.filters || {}) })}`);
  agentState.lastData = data;
  const recordItems = data.leftPane?.items || [];
  const selectedRecordId = recordItems.some((item) => item.id === agentState.selectedRecordId)
    ? agentState.selectedRecordId
    : data.leftPane?.selectedId || recordItems[0]?.id || "";
  const conversation = agentState.conversation?.length ? agentState.conversation : (data.rightPane?.conversation || []);
  const loadingConversation = agentState.isLoading ? [...conversation, { role: "assistant", content: "正在分析...", source: "loading", isLoading: true }] : conversation;
  return shell(
    aiPredictionPageConfig.title,
    aiPredictionPageConfig.subtitle,
    `
      <div class="content-grid">
        <section class="card ai-prediction-inline-note">
          <span class="small muted">${tr("统一 Agent 工作台，支持数据洞察、异常预警与承运商绩效分析。")}</span>
        </section>
        <section class="card ai-prediction-filter-card">
          <div class="form-grid ai-prediction-filter-grid">
            <div class="field">
              <label>${tr("手动选择 Agent")}</label>
              <select class="ai-prediction-select" id="ai-prediction-agent-select" ${agentState.isLoading ? "disabled" : ""}>
                ${(data.agents || []).map((item) => `<option value="${escapeHtml(item.key)}" ${item.key === activeAgent ? "selected" : ""}>${escapeHtml(item.label)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>${tr("时间范围")}</label>
              <select class="ai-prediction-select" id="ai-prediction-period-filter" ${agentState.isLoading ? "disabled" : ""}>
                <option value="">${tr("请选择")}</option>
                ${(data.meta?.filterOptions?.periods || []).map((item) => `<option value="${escapeHtml(item)}" ${(agentState.filters?.period || data.filters?.period) === item ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>${tr("工厂")}</label>
              <select class="ai-prediction-select" id="ai-prediction-plant-filter" ${agentState.isLoading ? "disabled" : ""}>
                <option value="">${tr("请选择")}</option>
                ${(data.meta?.filterOptions?.plants || []).map((item) => `<option value="${escapeHtml(item.value)}" ${(agentState.filters?.plantId || data.filters?.plantId) === item.value ? "selected" : ""}>${escapeHtml(item.label)}</option>`).join("")}
              </select>
            </div>
            <div class="button-row ai-prediction-filter-actions">
              <button class="btn ghost" id="ai-prediction-reset-btn" type="button" ${agentState.isLoading ? "disabled" : ""}>${tr("重置")}</button>
            </div>
          </div>
        </section>
        <section class="agent-workbench">
          <aside class="card agent-sidebar-list">
            <div class="section-title">
              <h3>${escapeHtml(data.leftPane?.title || "记录列表")}</h3>
              <span class="small muted">当前 ${recordItems.length} 条</span>
            </div>
            <div class="list">
              ${recordItems.map((item) => `
                <button
                  class="agent-list-item ${selectedRecordId === item.id ? "active" : ""}"
                  data-ai-prediction-record="${escapeHtml(item.id)}"
                  data-ai-prediction-drawer-kind="left"
                  data-ai-prediction-drawer-id="${escapeHtml(item.id)}"
                  type="button"
                  ${agentState.isLoading ? "disabled" : ""}
                >
                  <strong>${escapeHtml(item.title)}</strong>
                  <span class="small muted">${escapeHtml(item.meta || "")}</span>
                </button>
              `).join("")}
            </div>
          </aside>
          <div class="agent-main-panel">
            <section class="card">
              <div class="section-title">
                <h3>${escapeHtml(data.agent?.label || "")}</h3>
                <span class="small muted">${escapeHtml(data.agent?.description || "")}</span>
              </div>
              <div class="dashboard-overview">
                ${(data.centerPane?.metricCards || []).map((item, index) => `
                  <button class="overview-card ai-prediction-card" data-ai-prediction-drawer-kind="metric" data-ai-prediction-drawer-id="${index}" type="button">
                    <div class="overview-card-head">
                      <span class="small muted">${escapeHtml(item.label)}</span>
                    </div>
                    <strong>${escapeHtml(item.value)}</strong>
                    <p>${escapeHtml(item.delta || "")}</p>
                  </button>
                `).join("")}
              </div>
            </section>
            ${(data.centerPane?.charts || []).map((chart, index) => `<section class="card ai-prediction-card" data-ai-prediction-drawer-kind="chart" data-ai-prediction-drawer-id="${index}" role="button" tabindex="0">${aiPredictionChart(chart)}</section>`).join("")}
            ${(data.centerPane?.detailSections || []).map((sectionItem, index) => `
              <section class="card ai-prediction-card" data-ai-prediction-drawer-kind="section" data-ai-prediction-drawer-id="${index}" role="button" tabindex="0">
                <div class="section-title"><h3>${escapeHtml(sectionItem.title)}</h3></div>
                <div class="detail-grid">
                  ${(sectionItem.items || []).map((item) => `<div class="detail-item"><span class="small muted">${escapeHtml(item.label)}</span><strong>${escapeHtml(item.value)}</strong></div>`).join("")}
                </div>
              </section>
            `).join("")}
          </div>
          <aside class="card agent-chat-panel">
            <div class="section-title">
              <h3>AI 助手</h3>
              <span class="small muted">${escapeHtml(data.agent?.label || "")}</span>
            </div>
            <div class="notice">${escapeHtml(data.rightPane?.intro || "")}</div>
            <div class="quick-prompt-grid">
              ${(data.rightPane?.quickPrompts || []).map((item) => `<button class="btn secondary quick-prompt-btn" data-ai-prediction-prompt="${escapeHtml(item)}" type="button" ${agentState.isLoading ? "disabled" : ""}>${escapeHtml(item)}</button>`).join("")}
            </div>
            <div class="agent-conversation">
              ${loadingConversation.map((item) => `
                <div class="agent-message ${item.role === "assistant" ? "assistant" : "user"}">
                  <div class="agent-message-title">
                    <strong>${item.role === "assistant" ? "Agent" : "业务用户"}</strong>
                    ${item.role === "assistant" && item.skill ? `<span class="agent-skill-badge ${aiPredictionSkillBadgeClass(item.skill)}">${escapeHtml(displayAiPredictionSkill(item.skill))}</span>` : ""}
                  </div>
                  <p>${escapeHtml(item.content)}</p>
                  ${item.role === "assistant" && (item.provider || item.modelVersion || item.source) ? `
                    <div class="agent-message-meta">
                      <span>当前Skill：${escapeHtml(displayAiPredictionSkill(item.skill))}</span>
                      <span>路由方式：${escapeHtml(displayText(item.skillRouteMode) || "--")}</span>
                      <span>LLM来源：${escapeHtml(item.provider || "--")}</span>
                      <span>modelVersion：${escapeHtml(item.modelVersion || "--")}</span>
                      <span>source：${escapeHtml(item.source || "--")}</span>
                    </div>
                  ` : ""}
                  ${item.role === "assistant" && item.source === "fallback" ? `<div class="agent-fallback-warning">当前为降级回答：模型服务不可用或未配置，已回退到本地模板分析。</div>` : ""}
                  ${item.role === "assistant" && item.source === "guardrail" ? `<div class="agent-fallback-warning">当前证据不足：系统已阻止模型做高风险推断，请补充更多明细或趋势数据。</div>` : ""}
                </div>
              `).join("")}
            </div>
            <div class="field">
              <label>${tr("输入您的问题")}</label>
              <textarea id="ai-prediction-question-input" placeholder="${tr("输入您的问题")}" ${agentState.isLoading ? "disabled" : ""}>${escapeHtml(agentState.draftQuestion || "")}</textarea>
            </div>
            <div class="button-row">
              <button class="btn primary" id="ai-prediction-ask-btn" type="button" ${agentState.isLoading ? "disabled" : ""}>${agentState.isLoading ? tr("分析中...") : tr("发送问题")}</button>
            </div>
          </aside>
        </section>
        ${getAiPredictionModal().open ? renderAiPredictionModal(getAiPredictionModal().payload, getAiPredictionModal().activeTab) : ""}
      </div>
    `,
  );
}

async function sendAiPredictionQuestion(activeAgent, view, question) {
  [
    document.getElementById("ai-prediction-ask-btn"),
    document.getElementById("ai-prediction-question-input"),
    document.getElementById("ai-prediction-agent-select"),
    document.getElementById("ai-prediction-period-filter"),
    document.getElementById("ai-prediction-plant-filter"),
    document.getElementById("ai-prediction-reset-btn"),
    ...document.querySelectorAll("[data-ai-prediction-prompt]"),
    ...document.querySelectorAll("[data-ai-prediction-record]"),
  ].forEach((node) => {
    if (node) node.disabled = true;
  });
  closeAiPredictionModal();
  updateAiPredictionAgentState(activeAgent, {
    isLoading: true,
    draftQuestion: question,
    conversation: [...(view.conversation || []), { role: "user", content: question }],
  });
  render();
  try {
    const result = await api("/api/ai-prediction/query", {
      method: "POST",
      body: {
        agent: activeAgent,
        question,
        selectedRecordId: view.selectedRecordId || "",
        filters: {
          period: document.getElementById("ai-prediction-period-filter")?.value || "",
          plantId: document.getElementById("ai-prediction-plant-filter")?.value || "",
        },
      },
    });
    updateAiPredictionAgentState(activeAgent, {
      isLoading: false,
      draftQuestion: "",
      conversation: [...(view.conversation || []), { role: "user", content: question }, result.conversationItem],
    });
  } catch (error) {
    updateAiPredictionAgentState(activeAgent, {
      isLoading: false,
      draftQuestion: question,
      conversation: [...(view.conversation || []), { role: "user", content: question }, { role: "assistant", content: `请求失败：${error.message}`, source: "error" }],
    });
  }
  render();
}

async function sendAiBusinessBoardQuestion(view, question) {
  [
    document.getElementById("ai-business-board-ask-btn"),
    document.getElementById("ai-business-board-question-input"),
    document.getElementById("ai-business-board-period-filter"),
    document.getElementById("ai-business-board-plant-filter"),
    document.getElementById("ai-business-board-domain-filter"),
    document.getElementById("ai-business-board-reset-btn"),
    ...document.querySelectorAll("[data-ai-business-board-prompt]"),
  ].forEach((node) => {
    if (node) node.disabled = true;
  });
  updateAiBusinessBoardView({
    isLoading: true,
    draftQuestion: question,
    conversation: [...(view.conversation || []), { role: "user", content: question }],
    lastData: view.lastData,
  });
  render();
  try {
    const result = await api("/api/ai-business-board/query", {
      method: "POST",
      body: {
        sessionId: view.sessionId || "",
        question,
        filters: { ...(view.filters || {}) },
      },
    });
    updateAiBusinessBoardView({
      isLoading: false,
      draftQuestion: "",
      sessionId: result.session?.sessionId || "",
      boardRevision: result.session?.boardRevision || 0,
      recentChanges: result.patchOps || [],
      conversation: [...(view.conversation || []), { role: "user", content: question }, result.conversationItem],
      lastData: null,
    });
  } catch (error) {
    updateAiBusinessBoardView({
      isLoading: false,
      draftQuestion: question,
      conversation: [...(view.conversation || []), { role: "user", content: question }, { role: "assistant", content: `请求失败：${error.message}`, source: "error" }],
    });
  }
  render();
}

async function renderRoutingRecommendations() {
  const view = getRoutingRecommendationView();
  const data = await api(`/api/orders${buildQueryString(view.filters || {})}`);
  const recommendation = view.currentRecommendation;
  const audit = view.currentAudit || [];
  return shell(
    "路径推荐",
    "统一智能调度模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">推荐中心</span>
            <h3>${routingRecommendationPageConfig.title}</h3>
            <p>${routingRecommendationPageConfig.subtitle}</p>
            <p class="master-page-summary">多运单拼车排线推荐，先保交付时效，再比较单位运输成本；首版保留人工确认决策。</p>
          </div>
          <div class="button-row master-page-actions">
            <button class="btn primary" id="routing-generate-btn" type="button">生成推荐</button>
            <button class="btn secondary" id="routing-refresh-audit-btn" type="button" ${recommendation ? "" : "disabled"}>刷新审计</button>
          </div>
        </section>
        <section class="card master-filter-card">
          <div class="section-title">
            <h3>动态参数</h3>
            <div class="button-row" style="margin-top:0;">
              <button class="btn secondary" id="routing-search-btn" type="button">查询运单</button>
              <button class="btn ghost" id="routing-reset-btn" type="button">重置</button>
            </div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>关键字</label>
              <input id="routing-order-search" value="${escapeHtml(view.filters?.q || "")}" placeholder="运单号 / 承运商 / 路线" />
            </div>
            <div class="field">
              <label>状态</label>
              <select id="routing-order-status-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.statuses || []).map((item) => `<option value="${escapeHtml(item)}" ${view.filters?.status === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>方向</label>
              <select id="routing-order-direction-filter">
                <option value="">请选择</option>
                ${(data.meta?.filters?.directions || []).map((item) => `<option value="${escapeHtml(item)}" ${view.filters?.direction === item ? "selected" : ""}>${displayText(item)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>trafficIndex</label>
              <input id="routing-traffic-index" value="${escapeHtml(view.dynamicParams?.trafficIndex || "1.02")}" />
            </div>
            <div class="field">
              <label>carrierAvailableCapacity</label>
              <textarea id="routing-carrier-capacity" rows="2" placeholder='{"9080123":2}'>${escapeHtml(view.dynamicParams?.carrierAvailableCapacity || "{}")}</textarea>
            </div>
            <div class="field">
              <label>vehicleCapacityByType</label>
              <textarea id="routing-vehicle-capacity" rows="2" placeholder='{"53ft":1500}'>${escapeHtml(view.dynamicParams?.vehicleCapacityByType || "{}")}</textarea>
            </div>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>运单选择</h3>
            <span class="small muted">已选择 ${view.selectedOrderIds.length} 条</span>
          </div>
          ${table(["选择", "运单号", "状态", "承运商", "路线", "方向", "计划量"], data.items.map((item) => [
            `<input type="checkbox" data-routing-order-select="${item.orderId}" ${view.selectedOrderIds.includes(item.orderId) ? "checked" : ""} />`,
            item.tripNo,
            badge(item.statusLabel),
            item.carrierName,
            item.routeDesc,
            displayText(item.direction),
            item.plannedQty,
          ]))}
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>候选方案</h3>
            <span class="small muted">${recommendation ? `${recommendation.candidates.length} 个候选` : "尚未生成推荐"}</span>
          </div>
          ${recommendation?.executionDocumentId ? `<div class="notice" style="margin-bottom:16px;">已生成执行单：<a href="/execution-documents/${recommendation.executionDocumentId}" data-route="/execution-documents/${recommendation.executionDocumentId}">${recommendation.executionDocumentId}</a></div>` : ""}
          ${recommendation ? table(["候选方案", "状态", "单位成本", "利用率", "说明", "操作"], recommendation.candidates.map((item) => [
            item.candidateId,
            badge(item.status),
            item.projectedUnitCost,
            item.utilizationScore,
            `<div class="cell-wrap cell-wrap-md">${escapeHtml(item.explanationSummary || "")}</div>`,
            `<div class="button-row master-row-actions">
              <button class="btn primary" type="button" data-routing-decision="accept" data-routing-recommendation="${recommendation.recommendationId}" data-routing-candidate="${item.candidateId}" ${item.status !== "valid" ? "disabled" : ""}>采纳</button>
              <button class="btn danger" type="button" data-routing-decision="reject" data-routing-recommendation="${recommendation.recommendationId}">驳回</button>
              <button class="btn secondary" type="button" data-routing-decision="override" data-routing-recommendation="${recommendation.recommendationId}" data-routing-candidate="${item.candidateId}">Override</button>
            </div>`,
          ])) : `<div class="empty">暂无推荐，请先选择运单并生成推荐。</div>`}
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>审计记录</h3>
            <span class="small muted">${audit.length} 条</span>
          </div>
          ${audit.length ? table(["动作", "操作者", "时间", "明细"], audit.map((item) => [
            displayText(item.action),
            item.actorId,
            item.at,
            `<div class="cell-wrap cell-wrap-md">${escapeHtml(JSON.stringify(item.detail || {}))}</div>`,
          ])) : `<div class="empty">暂无审计记录</div>`}
        </section>
      </div>
    `,
  );
}

async function renderExecutionDocuments() {
  const data = await api("/api/execution-documents");
  return shell(
    "执行单与派车单",
    "统一执行编组模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">执行编组</span>
            <h3>${executionDocumentPageConfig.title}</h3>
            <p>${executionDocumentPageConfig.subtitle}</p>
            <p class="master-page-summary">查看采纳路径推荐后生成的执行单、来源推荐与挂靠原运单。</p>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title">
            <h3>执行单列表</h3>
            <span class="small muted">当前 ${data.items.length} 条</span>
          </div>
          ${table(["执行单号", "状态", "来源推荐", "关联运单", "创建时间", "操作"], data.items.map((item) => [
            `<a href="/execution-documents/${item.executionDocumentId}" data-route="/execution-documents/${item.executionDocumentId}">${item.executionDocumentId}</a>`,
            badge(item.status),
            item.recommendationId,
            item.orderIds.join(", "),
            item.createdAt,
            `<div class="button-row master-row-actions"><button class="btn secondary" data-route="/execution-documents/${item.executionDocumentId}">详情</button></div>`,
          ]))}
        </section>
      </div>
    `,
  );
}

async function renderExecutionDocumentDetail(executionDocumentId) {
  const data = await api(`/api/execution-documents/${executionDocumentId}`);
  const item = data.item;
  return shell(
    "执行单与派车单",
    "统一执行编组模板",
    `
      <div class="content-grid">
        <section class="card master-page-header">
          <div>
            <span class="master-page-kicker">详情查看</span>
            <h3>${executionDocumentPageConfig.detailTitle}</h3>
            <p>${executionDocumentPageConfig.subtitle}</p>
            <p class="master-page-summary">首版仅提供只读详情，展示溯源、关联运单与执行段。</p>
          </div>
          <div class="button-row master-page-actions">
            <button class="btn secondary" data-route="/execution-documents">返回列表</button>
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title"><h3>执行单摘要</h3></div>
          <div class="detail-grid">
            ${[
              ["执行单号", item.executionDocumentId],
              ["状态", displayText(item.status)],
              ["来源推荐", item.recommendationId],
              ["来源候选", item.candidateId],
              ["创建时间", item.createdAt],
              ["创建人", item.createdBy],
            ].map(([label, value]) => `<div class="detail-item"><span class="small muted">${label}</span><strong>${value}</strong></div>`).join("")}
          </div>
        </section>
        <section class="card master-table-card">
          <div class="section-title"><h3>关联运单</h3></div>
          ${table(["运单号", "状态", "承运商", "路线"], item.orders.map((order) => [
            `<a href="/orders/${order.orderId}" data-route="/orders/${order.orderId}">${order.tripNo}</a>`,
            badge(order.statusLabel),
            order.carrierName,
            order.routeDesc,
          ]))}
        </section>
        <section class="card master-table-card">
          <div class="section-title"><h3>执行段</h3></div>
          ${table(["执行段", "车辆", "路线", "停靠序列", "计划到达", "成本"], item.legs.map((leg) => [
            leg.legId,
            leg.vehicleType,
            leg.routeId,
            leg.stopSequence.join(" → "),
            leg.projectedArrivalAt,
            leg.projectedTotalCost,
          ]))}
        </section>
      </div>
    `,
  );
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function bindCommon() {
  document.querySelectorAll("[data-route]").forEach((node) => {
    node.addEventListener("click", (event) => {
      event.preventDefault();
      navigate(node.dataset.route);
    });
  });
  const logout = document.getElementById("logout-btn");
  if (logout) {
    logout.addEventListener("click", () => {
      clearSession();
      navigate("/");
    });
  }
  const sidebarToggle = document.getElementById("sidebar-toggle");
  if (sidebarToggle) {
    sidebarToggle.addEventListener("click", toggleSidebar);
  }
}

function bindLogin() {
  const form = document.getElementById("login-form");
  if (!form) return;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form).entries());
    try {
      const session = await api("/api/session/login", { method: "POST", body: data });
      saveSession(session);
      navigate("/dashboard");
    } catch (error) {
      setApp(loginPage(error.message));
      bindLogin();
    }
  });
}

function collectMasterDataFilters(config) {
  const form = document.getElementById("master-search-form");
  if (!form) return {};
  const data = Object.fromEntries(new FormData(form).entries());
  const filters = {};
  config.queryFields.forEach((field) => {
    filters[field.name] = data[field.name] || "";
  });
  return filters;
}

async function submitMasterDataForm(config) {
  const form = document.getElementById("master-form");
  if (!form) return;
  const view = getMasterDataView(config.route);
  const raw = Object.fromEntries(new FormData(form).entries());
  const mode = view.editingId && view.editingId !== "__new__" ? "edit" : "create";
  const payload = config.toPayload ? config.toPayload(raw, mode) : raw;
  const url = mode === "edit" ? `${config.apiPath}/${encodeURIComponent(view.editingId)}` : config.apiPath;
  await api(url, { method: mode === "edit" ? "PUT" : "POST", body: payload });
  if (config.route === "/settings/language") {
    state.bootstrap = null;
  }
  updateMasterDataView(config.route, { editingId: null });
  render();
}

function bindPage() {
  bindCommon();
  const masterConfig = masterDataConfigs[location.pathname];
  if (masterConfig) {
    const searchBtn = document.getElementById("master-search-btn");
    if (searchBtn) {
      searchBtn.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { filters: collectMasterDataFilters(masterConfig), editingId: null, openMenuId: null });
        render();
      });
    }
    const resetBtn = document.getElementById("master-reset-btn");
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { filters: {}, editingId: null, openMenuId: null });
        render();
      });
    }
    const exportBtn = document.getElementById("master-export-btn");
    if (exportBtn) {
      exportBtn.addEventListener("click", async () => {
        await downloadExportFile(
          `${masterConfig.exportPath}${buildQueryString(getMasterDataView(masterConfig.route).filters)}`,
          `${masterConfig.route.split("/").filter(Boolean).join("-") || "export"}.csv`,
        );
      });
    }
    const addBtn = document.getElementById("master-add-btn");
    if (addBtn) {
      addBtn.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { editingId: "__new__", openMenuId: null });
        render();
      });
    }
    const cancelBtn = document.getElementById("master-cancel-btn");
    if (cancelBtn) {
      cancelBtn.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { editingId: null, openMenuId: null });
        render();
      });
    }
    const drawerBackdrop = document.getElementById("master-drawer-backdrop");
    if (drawerBackdrop) {
      drawerBackdrop.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { editingId: null, openMenuId: null });
        render();
      });
    }
    const drawerResetBtn = document.getElementById("master-drawer-reset-btn");
    if (drawerResetBtn) {
      drawerResetBtn.addEventListener("click", () => {
        const current = getMasterDataView(masterConfig.route);
        updateMasterDataView(masterConfig.route, { editingId: current.editingId, openMenuId: null });
        render();
      });
    }
    const saveBtn = document.getElementById("master-save-btn");
    if (saveBtn) {
      saveBtn.addEventListener("click", async () => {
        await submitMasterDataForm(masterConfig);
      });
    }
    document.querySelectorAll("[data-master-edit]").forEach((button) => {
      button.addEventListener("click", () => {
        updateMasterDataView(masterConfig.route, { editingId: button.dataset.masterEdit, openMenuId: null });
        render();
      });
    });
    document.querySelectorAll("[data-master-more]").forEach((button) => {
      button.addEventListener("click", () => {
        const current = getMasterDataView(masterConfig.route);
        updateMasterDataView(masterConfig.route, {
          openMenuId: String(current.openMenuId || "") === String(button.dataset.masterMore) ? null : button.dataset.masterMore,
        });
        render();
      });
    });
    document.querySelectorAll("[data-master-action]").forEach((button) => {
      button.addEventListener("click", async () => {
        if (button.dataset.masterAction === "copy") {
          await copyText(button.dataset.masterValue);
        }
        if (button.dataset.masterAction === "reset-password") {
          const result = await api(`/api/users/${button.dataset.masterValue}/reset-password`, { method: "POST" });
          alert(`Temporary password: ${result.temporaryPassword}`);
        }
        updateMasterDataView(masterConfig.route, { openMenuId: null });
        render();
      });
    });
  }

  const orderSearchBtn = document.getElementById("order-search-btn");
  if (orderSearchBtn) {
    orderSearchBtn.addEventListener("click", async () => {
      updateOrderView({
        filters: {
          q: document.getElementById("order-search")?.value || "",
          status: document.getElementById("order-status-filter")?.value || "",
          direction: document.getElementById("order-direction-filter")?.value || "",
        },
      });
      render();
    });
  }
  const orderResetBtn = document.getElementById("order-reset-btn");
  if (orderResetBtn) {
    orderResetBtn.addEventListener("click", () => {
      state.orderView = { filters: {} };
      render();
    });
  }

  const orderCreateForm = document.getElementById("order-create-form");
  if (orderCreateForm) {
    orderCreateForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(orderCreateForm).entries());
      await api("/api/orders", { method: "POST", body: { ...data, plannedQty: Number(data.plannedQty) } });
      navigate("/orders");
    });
  }

  const loadingUploadForm = document.getElementById("loading-upload-form");
  if (loadingUploadForm) {
    loadingUploadForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(loadingUploadForm).entries());
      const file = loadingUploadForm.querySelector('input[name="imageFile"]')?.files?.[0];
      if (!file) {
        throw new Error("请选择图片后再上传");
      }
      const imageDataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error("图片读取失败"));
        reader.readAsDataURL(file);
      });
      await api("/api/loading-rates/upload", { method: "POST", body: { orderId: data.orderId, imageDataUrl, filename: file.name } });
      render();
    });
  }
  const loadingSearchBtn = document.getElementById("loading-search-btn");
  if (loadingSearchBtn) {
    loadingSearchBtn.addEventListener("click", () => {
      updateLoadingRateView({
        filters: {
          orderId: document.getElementById("loading-order-filter")?.value || "",
          status: document.getElementById("loading-status-filter")?.value || "",
        },
      });
      render();
    });
  }
  const loadingResetBtn = document.getElementById("loading-reset-btn");
  if (loadingResetBtn) {
    loadingResetBtn.addEventListener("click", () => {
      state.loadingRateView = { filters: {} };
      render();
    });
  }

  document.querySelectorAll("[data-confirm-loading]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/loading-rates/${button.dataset.confirmLoading}/confirm`, { method: "POST", body: { confirmedResult: Number(button.dataset.result), expectedVersion: Number(button.dataset.version) } });
      render();
    });
  });

  const invoiceUploadForm = document.getElementById("invoice-upload-form");
  if (invoiceUploadForm) {
    invoiceUploadForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const data = Object.fromEntries(new FormData(invoiceUploadForm).entries());
      await api("/api/invoices/upload", { method: "POST", body: { orderId: data.orderId, amountTotal: Number(data.amountTotal), currency: data.currency } });
      render();
    });
  }
  const invoiceSearchBtn = document.getElementById("invoice-search-btn");
  if (invoiceSearchBtn) {
    invoiceSearchBtn.addEventListener("click", () => {
      updateInvoiceView({
        filters: {
          ocrStatus: document.getElementById("invoice-ocr-filter")?.value || "",
          verifyStatus: document.getElementById("invoice-verify-filter")?.value || "",
        },
      });
      render();
    });
  }
  const invoiceResetBtn = document.getElementById("invoice-reset-btn");
  if (invoiceResetBtn) {
    invoiceResetBtn.addEventListener("click", () => {
      state.invoiceView = { filters: {} };
      render();
    });
  }

  document.querySelectorAll("[data-submit-approval]").forEach((button) => {
    button.addEventListener("click", async () => {
      await api(`/api/invoices/${button.dataset.submitApproval}/submit-approval`, { method: "POST" });
      render();
    });
  });
  const approvalSearchBtn = document.getElementById("approval-search-btn");
  if (approvalSearchBtn) {
    approvalSearchBtn.addEventListener("click", () => {
      updateApprovalView({
        filters: {
          status: document.getElementById("approval-status-filter")?.value || "",
          step: document.getElementById("approval-step-filter")?.value || "",
        },
      });
      render();
    });
  }
  const approvalResetBtn = document.getElementById("approval-reset-btn");
  if (approvalResetBtn) {
    approvalResetBtn.addEventListener("click", () => {
      state.approvalView = { filters: {} };
      render();
    });
  }

  document.querySelectorAll("[data-approval-action]").forEach((button) => {
    button.addEventListener("click", async () => {
      const action = button.dataset.action;
      await api(`/api/approvals/${button.dataset.approvalAction}/actions`, { method: "POST", body: { action, expectedVersion: Number(button.dataset.version), note: `Action ${action} from prototype parity UI`, transferTo: action === "transfer" ? "procurement-1" : undefined } });
      render();
    });
  });
  const aiTaskSearchBtn = document.getElementById("ai-task-search-btn");
  if (aiTaskSearchBtn) {
    aiTaskSearchBtn.addEventListener("click", () => {
      updateAiTaskView({
        filters: {
          status: document.getElementById("ai-task-status-filter")?.value || "",
          owner: document.getElementById("ai-task-owner-filter")?.value || "",
        },
      });
      render();
    });
  }
  const aiTaskResetBtn = document.getElementById("ai-task-reset-btn");
  if (aiTaskResetBtn) {
    aiTaskResetBtn.addEventListener("click", () => {
      state.aiTaskView = { filters: {} };
      render();
    });
  }

  const aiBusinessBoardResetBtn = document.getElementById("ai-business-board-reset-btn");
  if (aiBusinessBoardResetBtn) {
    aiBusinessBoardResetBtn.addEventListener("click", () => {
      state.aiBusinessBoardView = createDefaultAiBusinessBoardView();
      render();
    });
  }
  const aiPredictionResetBtn = document.getElementById("ai-prediction-reset-btn");
  if (aiPredictionResetBtn) {
    aiPredictionResetBtn.addEventListener("click", () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      state.aiPredictionView = {
        activeAgent,
        byAgent: Object.fromEntries(AI_PREDICTION_AGENT_KEYS.map((agentKey) => [agentKey, createDefaultAiPredictionAgentState(agentKey)])),
      };
      render();
    });
  }
  const languageSwitch = document.getElementById("language-switch");
  if (languageSwitch) {
    languageSwitch.addEventListener("change", () => {
      setLanguage(languageSwitch.value || "zh-CN");
      render();
    });
  }
  const aiPredictionAgentSelect = document.getElementById("ai-prediction-agent-select");
  if (aiPredictionAgentSelect) {
    aiPredictionAgentSelect.addEventListener("change", () => {
      updateAiPredictionView({ activeAgent: aiPredictionAgentSelect.value || "insight" });
      render();
    });
  }
  const aiPredictionPeriodSelect = document.getElementById("ai-prediction-period-filter");
  if (aiPredictionPeriodSelect) {
    aiPredictionPeriodSelect.addEventListener("change", () => {
      aiPredictionApplyCurrentFilters();
      render();
    });
  }
  const aiPredictionPlantSelect = document.getElementById("ai-prediction-plant-filter");
  if (aiPredictionPlantSelect) {
    aiPredictionPlantSelect.addEventListener("change", () => {
      aiPredictionApplyCurrentFilters();
      render();
    });
  }
  document.querySelectorAll("[data-ai-prediction-record]").forEach((button) => {
    button.addEventListener("click", () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      if (getAiPredictionAgentState(activeAgent).isLoading) return;
      updateAiPredictionAgentState(activeAgent, { selectedRecordId: button.dataset.aiPredictionRecord });
      const payload = findAiPredictionDrawerPayload(getAiPredictionAgentState(activeAgent).lastData, button.dataset.aiPredictionDrawerKind, button.dataset.aiPredictionDrawerId);
      if (payload) openAiPredictionModal(payload);
      render();
    });
  });
  document.querySelectorAll(".ai-prediction-card[data-ai-prediction-drawer-kind]").forEach((node) => {
    node.addEventListener("click", () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      if (getAiPredictionAgentState(activeAgent).isLoading) return;
      const payload = findAiPredictionDrawerPayload(getAiPredictionAgentState(activeAgent).lastData, node.dataset.aiPredictionDrawerKind, node.dataset.aiPredictionDrawerId);
      if (payload) {
        openAiPredictionModal(payload);
        render();
      }
    });
  });
  const aiPredictionModalClose = document.getElementById("ai-prediction-modal-close");
  if (aiPredictionModalClose) {
    aiPredictionModalClose.addEventListener("click", () => {
      closeAiPredictionModal();
      render();
    });
  }
  const aiPredictionModalDismiss = document.getElementById("ai-prediction-modal-dismiss");
  if (aiPredictionModalDismiss) {
    aiPredictionModalDismiss.addEventListener("click", () => {
      closeAiPredictionModal();
      render();
    });
  }
  document.querySelectorAll("[data-ai-prediction-modal-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      setAiPredictionModalTab(button.dataset.aiPredictionModalTab || "summary");
      render();
    });
  });
  document.querySelectorAll("[data-ai-prediction-modal-ask]").forEach((button) => {
    button.addEventListener("click", async () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      const view = getAiPredictionAgentState(activeAgent);
      const question = button.dataset.aiPredictionModalAsk || "";
      if (!question || view.isLoading) return;
      await sendAiPredictionQuestion(activeAgent, view, question);
    });
  });
  document.querySelectorAll("[data-ai-prediction-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      if (getAiPredictionAgentState(activeAgent).isLoading) return;
      const prompt = button.dataset.aiPredictionPrompt || "";
      const input = document.getElementById("ai-prediction-question-input");
      if (input) {
        input.value = prompt;
      }
      updateAiPredictionAgentState(activeAgent, { draftQuestion: prompt });
    });
  });
  const aiPredictionAskBtn = document.getElementById("ai-prediction-ask-btn");
  if (aiPredictionAskBtn) {
    aiPredictionAskBtn.addEventListener("click", async () => {
      const activeAgent = getAiPredictionView().activeAgent || "insight";
      const view = getAiPredictionAgentState(activeAgent);
      if (view.isLoading) return;
      const question = document.getElementById("ai-prediction-question-input")?.value?.trim() || "";
      if (!question) return;
      await sendAiPredictionQuestion(activeAgent, view, question);
    });
  }
  const aiBusinessBoardPeriodSelect = document.getElementById("ai-business-board-period-filter");
  if (aiBusinessBoardPeriodSelect) {
    aiBusinessBoardPeriodSelect.addEventListener("change", () => {
      aiBusinessBoardApplyCurrentFilters();
      render();
    });
  }
  const aiBusinessBoardPlantSelect = document.getElementById("ai-business-board-plant-filter");
  if (aiBusinessBoardPlantSelect) {
    aiBusinessBoardPlantSelect.addEventListener("change", () => {
      aiBusinessBoardApplyCurrentFilters();
      render();
    });
  }
  const aiBusinessBoardDomainSelect = document.getElementById("ai-business-board-domain-filter");
  if (aiBusinessBoardDomainSelect) {
    aiBusinessBoardDomainSelect.addEventListener("change", () => {
      aiBusinessBoardApplyCurrentFilters();
      render();
    });
  }
  document.querySelectorAll("[data-ai-business-board-prompt]").forEach((button) => {
    button.addEventListener("click", () => {
      const view = getAiBusinessBoardView();
      if (view.isLoading) return;
      const prompt = button.dataset.aiBusinessBoardPrompt || "";
      const input = document.getElementById("ai-business-board-question-input");
      if (input) {
        input.value = prompt;
      }
      updateAiBusinessBoardView({ draftQuestion: prompt });
    });
  });
  const aiBusinessBoardAskBtn = document.getElementById("ai-business-board-ask-btn");
  if (aiBusinessBoardAskBtn) {
    aiBusinessBoardAskBtn.addEventListener("click", async () => {
      const view = getAiBusinessBoardView();
      if (view.isLoading) return;
      const question = document.getElementById("ai-business-board-question-input")?.value?.trim() || "";
      if (!question) return;
      await sendAiBusinessBoardQuestion(view, question);
    });
  }
  if (!window.__gtmsAiPredictionEscBound) {
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && getAiPredictionModal().open) {
        closeAiPredictionModal();
        render();
      }
    });
    window.__gtmsAiPredictionEscBound = true;
  }

  const routingSearchBtn = document.getElementById("routing-search-btn");
  if (routingSearchBtn) {
    routingSearchBtn.addEventListener("click", () => {
      updateRoutingRecommendationView({
        filters: {
          q: document.getElementById("routing-order-search")?.value || "",
          status: document.getElementById("routing-order-status-filter")?.value || "",
          direction: document.getElementById("routing-order-direction-filter")?.value || "",
        },
        dynamicParams: {
          trafficIndex: document.getElementById("routing-traffic-index")?.value || "1.02",
          carrierAvailableCapacity: document.getElementById("routing-carrier-capacity")?.value || "{}",
          vehicleCapacityByType: document.getElementById("routing-vehicle-capacity")?.value || "{}",
        },
      });
      render();
    });
  }
  const routingResetBtn = document.getElementById("routing-reset-btn");
  if (routingResetBtn) {
    routingResetBtn.addEventListener("click", () => {
      updateRoutingRecommendationView({
        filters: {},
        selectedOrderIds: [],
        currentRecommendation: null,
        currentAudit: [],
        dynamicParams: { trafficIndex: "1.02", carrierAvailableCapacity: "{}", vehicleCapacityByType: "{}" },
      });
      render();
    });
  }
  document.querySelectorAll("[data-routing-order-select]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      const current = new Set(getRoutingRecommendationView().selectedOrderIds);
      if (checkbox.checked) {
        current.add(checkbox.dataset.routingOrderSelect);
      } else {
        current.delete(checkbox.dataset.routingOrderSelect);
      }
      updateRoutingRecommendationView({ selectedOrderIds: Array.from(current) });
    });
  });
  const routingGenerateBtn = document.getElementById("routing-generate-btn");
  if (routingGenerateBtn) {
    routingGenerateBtn.addEventListener("click", async () => {
      const view = getRoutingRecommendationView();
      const safeParse = (raw) => {
        try {
          return raw ? JSON.parse(raw) : {};
        } catch {
          return {};
        }
      };
      const result = await api("/api/routing/recommendations", {
        method: "POST",
        body: {
          orderIds: view.selectedOrderIds,
          dynamicSnapshot: {
            trafficIndex: Number(view.dynamicParams?.trafficIndex || 1.02),
            carrierAvailableCapacity: safeParse(view.dynamicParams?.carrierAvailableCapacity || "{}"),
            vehicleCapacityByType: safeParse(view.dynamicParams?.vehicleCapacityByType || "{}"),
          },
        },
      });
      updateRoutingRecommendationView({
        currentRecommendation: result.item,
        currentAudit: [],
      });
      render();
    });
  }
  const routingRefreshAuditBtn = document.getElementById("routing-refresh-audit-btn");
  if (routingRefreshAuditBtn) {
    routingRefreshAuditBtn.addEventListener("click", async () => {
      const recommendationId = getRoutingRecommendationView().currentRecommendation?.recommendationId;
      if (!recommendationId) return;
      const result = await api(`/api/routing/recommendations/${recommendationId}/audit`);
      updateRoutingRecommendationView({
        currentRecommendation: result.item,
        currentAudit: result.audit,
      });
      render();
    });
  }
  document.querySelectorAll("[data-routing-decision]").forEach((button) => {
    button.addEventListener("click", async () => {
      const action = button.dataset.routingDecision;
      const recommendationId = button.dataset.routingRecommendation;
      const payload = {
        action,
        selectedCandidateId: button.dataset.routingCandidate || undefined,
        note: action === "override" ? "Manual override from routing recommendations page" : `Routing ${action} from UI`,
        overridePayload: action === "override" ? { source: "routing-recommendations-page" } : undefined,
      };
      const result = await api(`/api/routing/recommendations/${recommendationId}/decision`, {
        method: "POST",
        body: payload,
      });
      const auditResult = await api(`/api/routing/recommendations/${recommendationId}/audit`);
      updateRoutingRecommendationView({
        currentRecommendation: result.item,
        currentAudit: auditResult.audit,
      });
      render();
    });
  });

  document.querySelectorAll("[data-reset-password]").forEach((button) => {
    button.addEventListener("click", async () => {
      const result = await api(`/api/users/${button.dataset.resetPassword}/reset-password`, { method: "POST" });
      alert(`Temporary password: ${result.temporaryPassword}`);
    });
  });

  const languageForm = document.getElementById("language-form");
  if (languageForm) {
    languageForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      await saveLanguageEntries(languageForm);
      render();
    });
  }

  const toleranceForm = document.getElementById("tolerance-form");
  if (toleranceForm) {
    toleranceForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      await saveToleranceRules(toleranceForm);
      render();
    });
  }
}

async function render() {
  try {
    if (!state.session) {
      setApp(loginPage());
      bindLogin();
      return;
    }
    await ensureBootstrap();
    const path = location.pathname;
    const renderer =
      path === "/" || path === "/dashboard" ? renderDashboard :
      path === "/orders" ? renderOrders :
      path === "/orders/new" ? renderOrderCreate :
      path.startsWith("/orders/") ? () => renderOrderDetail(path.split("/")[2]) :
      path === "/loading-rate" ? renderLoadingRates :
      path === "/invoices" ? renderInvoices :
      path.startsWith("/invoices/") ? () => renderInvoiceDetail(path.split("/")[2]) :
      path === "/approvals" ? renderApprovals :
      path === "/ai-business-board" ? renderAiBusinessBoardPage :
      path === "/ai-prediction" ? renderAiPredictionPage :
      path === "/routing-recommendations" ? renderRoutingRecommendations :
      path === "/execution-documents" ? renderExecutionDocuments :
      path.startsWith("/execution-documents/") ? () => renderExecutionDocumentDetail(path.split("/")[2]) :
      path === "/contracts" ? renderContractsPage :
      path === "/suppliers" ? renderSuppliersPage :
      path === "/users" ? renderUsersPage :
      path === "/settings/language" ? renderLanguageSettings :
      path === "/settings/tolerance-rules" ? renderToleranceSettings :
      path === "/ai-tasks" ? renderAiTasks :
      renderDashboard;
    setApp(await renderer());
    bindPage();
  } catch (error) {
    setApp(shell("Application Error", "当前仍在 Ralph 执行中，但页面渲染失败。", `<div class="notice">${escapeHtml(error.message)}</div>`));
    bindCommon();
  }
}

window.addEventListener("popstate", render);
render();
