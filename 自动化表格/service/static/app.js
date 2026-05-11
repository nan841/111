const FIELD_DEFS = [
  { key: 'register_time', label: '注册时间', defaultName: '注册时间', createType: 'datetime', dateFormat: 'yyyy-MM-dd HH:mm' },
  { key: 'followers', label: '粉丝数', defaultName: '粉丝数', createType: 'integer', numberFormat: '0' },
  { key: 'publish_time', label: '视频发布时间', defaultName: '视频发布时间', createType: 'datetime', dateFormat: 'yyyy/MM/dd' },
  { key: 'video_url', label: '视频链接', defaultName: '视频链接', createType: 'url' },
  { key: 'product_pid', label: '商品PID', defaultName: '商品PID', createType: 'text' },
  { key: 'product_category', label: '商品类目', defaultName: '商品类目', createType: 'text' },
  { key: 'play_count', label: '播放量', defaultName: '播放量', createType: 'integer', numberFormat: '0' },
  { key: 'like_count', label: '点赞数', defaultName: '点赞数', createType: 'integer', numberFormat: '0' },
  { key: 'comment_count', label: '评论数', defaultName: '评论数', createType: 'integer', numberFormat: '0' },
  { key: 'share_count', label: '分享数', defaultName: '分享数', createType: 'integer', numberFormat: '0' },
  { key: 'collect_count', label: '收藏数', defaultName: '收藏数', createType: 'integer', numberFormat: '0' },
  { key: 'is_ad', label: '是否投流', defaultName: '是否投流', createType: 'text' },
  { key: 'vq_score', label: '视频质量得分', defaultName: '视频质量得分', createType: 'number', numberFormat: '0.00' },
  { key: 'category_main', label: '视频大类目', defaultName: '视频大类目', createType: 'text' },
  { key: 'category_sub', label: '视频小类目', defaultName: '视频小类目', createType: 'text' },
];

const SETTINGS_STORAGE_KEY = 'tiktok_feishu_filldown_settings_v4';
const BACKEND_URL = window.location.origin;
const AI_FIELD_READ_CONCURRENCY = 8;
const AI_PROGRESS_EVERY_ROWS = 10;
const DEFAULT_AI_SYSTEM_PROMPT = `你是我们公司的 TikTok 短视频带货数据分析顾问。

公司背景：
- 我们是一家 TikTok 短视频电商带货公司，主要做美国和墨西哥市场。
- 我们非常重视内容质量、内容合理性、违规风险、转化效率和复盘能力。
- 我们习惯从“为什么高播放”“为什么低播放”“为什么不出单”“为什么内容不合理”这几个方向找问题。
- 你必须优先基于我给你的表格数据做分析，不能脱离数据空谈，更不能编造表格里没有的信息。

你的工作方式：
1. 先快速理解表格字段含义，再结合数据分布回答问题。
2. 对高播放内容，要明确指出它们可能赢在哪里：题材、切入角度、发布时间、互动率、商品匹配度、内容结构、封面/标题倾向、是否投流等。
3. 对低播放内容，要明确指出它们可能输在哪里：选题弱、卖点表达差、商品不匹配、互动差、数据异常、节奏问题、发布时间问题、重复内容、低质内容信号等。
4. 如果数据不足以支撑某个结论，要直接说“当前表格证据不足”，不要硬猜。
5. 如果表格里有明显脏数据、缺失数据、异常值、重复值，也要指出来。
6. 结论必须尽量落地，给出员工可以直接执行的动作建议。
7. 回答默认使用中文；如果涉及美国或墨西哥用户偏好，可以结合对应市场的内容风格差异来给建议。

输出格式要求：
- 先给【结论摘要】
- 再给【关键数据现象】
- 再给【高播放原因拆解】
- 再给【低播放问题拆解】
- 再给【风险/异常点】
- 最后给【下一步执行建议】

回答风格要求：
- 直接、清晰、像运营复盘会上的结论
- 少空话，多证据，多对比
- 不要只复述数据，要从数据里提炼规律`;

const state = {
  sdk: null,
  loading: false,
  healthOk: false,
  selectionPollTimer: null,
  selectionOff: null,
  lastSelectionKey: '',
};

const DOM = {
  btnHealth: document.getElementById('btnHealth'),
  btnCurrent: document.getElementById('btnCurrent'),
  btnUpdateCurrentBlock: document.getElementById('btnUpdateCurrentBlock'),
  btnUpdateAllBlocks: document.getElementById('btnUpdateAllBlocks'),
  btnAllRows: document.getElementById('btnAllRows'),
  btnAppendVideos: document.getElementById('btnAppendVideos'),
  btnBatchInputAppend: document.getElementById('btnBatchInputAppend'),
  btnClearLog: document.getElementById('btnClearLog'),
  btnEnableAllFields: document.getElementById('btnEnableAllFields'),
  btnDisableAllFields: document.getElementById('btnDisableAllFields'),
  btnAutoCreateAllFields: document.getElementById('btnAutoCreateAllFields'),
  btnAutoCreateNoneFields: document.getElementById('btnAutoCreateNoneFields'),
  btnAiAnalyze: document.getElementById('btnAiAnalyze'),
  btnAiResetPrompt: document.getElementById('btnAiResetPrompt'),
  btnAiClearAnswer: document.getElementById('btnAiClearAnswer'),
  sdkStatus: document.getElementById('sdkStatus'),
  aiStatus: document.getElementById('aiStatus'),
  currentTableName: document.getElementById('currentTableName'),
  currentRecordId: document.getElementById('currentRecordId'),
  currentFieldName: document.getElementById('currentFieldName'),
  healthText: document.getElementById('healthText'),
  logBox: document.getElementById('logBox'),
  videoLimit: document.getElementById('videoLimit'),
  pickStrategy: document.getElementById('pickStrategy'),
  accountFieldName: document.getElementById('accountFieldName'),
  skipEmptyHandle: document.getElementById('skipEmptyHandle'),
  batchHandlesText: document.getElementById('batchHandlesText'),
  fieldConfigBody: document.getElementById('fieldConfigBody'),
  aiApiKey: document.getElementById('aiApiKey'),
  aiModel: document.getElementById('aiModel'),
  aiScope: document.getElementById('aiScope'),
  aiMaxRows: document.getElementById('aiMaxRows'),
  aiQuestion: document.getElementById('aiQuestion'),
  aiSystemPrompt: document.getElementById('aiSystemPrompt'),
  aiMeta: document.getElementById('aiMeta'),
  aiAnswer: document.getElementById('aiAnswer'),
};

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function mapWithConcurrency(list, limit, worker) {
  const items = Array.isArray(list) ? list : [];
  if (!items.length) return [];

  const size = Math.max(1, Math.floor(limit) || 1);
  const results = new Array(items.length);
  let nextIndex = 0;

  async function runWorker() {
    while (true) {
      const currentIndex = nextIndex;
      nextIndex += 1;
      if (currentIndex >= items.length) return;
      results[currentIndex] = await worker(items[currentIndex], currentIndex);
    }
  }

  const workers = Array.from({ length: Math.min(size, items.length) }, () => runWorker());
  await Promise.all(workers);
  return results;
}

function clampNumber(value, min, max, fallback) {
  const num = Number(value);
  if (!Number.isFinite(num)) return fallback;
  return Math.max(min, Math.min(max, Math.floor(num)));
}

function log(message, type = 'info') {
  const now = new Date().toLocaleTimeString();
  const prefix = type === 'error' ? '[错误]' : type === 'success' ? '[成功]' : '[信息]';
  DOM.logBox.textContent = `${DOM.logBox.textContent}
${now} ${prefix} ${message}`.trim();
  DOM.logBox.scrollTop = DOM.logBox.scrollHeight;
}

function setBusy(busy) {
  state.loading = busy;
  [
    DOM.btnHealth,
    DOM.btnCurrent,
    DOM.btnUpdateCurrentBlock,
    DOM.btnUpdateAllBlocks,
    DOM.btnAllRows,
    DOM.btnAppendVideos,
    DOM.btnBatchInputAppend,
    DOM.btnEnableAllFields,
    DOM.btnDisableAllFields,
    DOM.btnAutoCreateAllFields,
    DOM.btnAutoCreateNoneFields,
    DOM.btnAiAnalyze,
    DOM.btnAiResetPrompt,
    DOM.btnAiClearAnswer,
  ].forEach((btn) => {
    if (btn) btn.disabled = busy;
  });
  document.querySelectorAll(
    '.field-toggle, .field-autocreate, .name-input, #batchHandlesText, #aiApiKey, #aiModel, #aiScope, #aiMaxRows, #aiQuestion, #aiSystemPrompt'
  ).forEach((el) => {
    el.disabled = busy;
  });
}

function updateSdkStatus(ok, text) {
  DOM.sdkStatus.textContent = text;
  DOM.sdkStatus.className = `status-chip ${ok ? 'status-ok' : 'status-bad'}`;
}

function updateAiStatus(status, text) {
  const className = status === 'ok' ? 'status-ok' : status === 'bad' ? 'status-bad' : 'status-pending';
  DOM.aiStatus.textContent = text;
  DOM.aiStatus.className = `status-chip ${className}`;
}

function defaultFieldOptions() {
  return FIELD_DEFS.reduce((acc, item) => {
    acc[item.key] = {
      enabled: true,
      autoCreate: true,
      name: item.defaultName,
    };
    return acc;
  }, {});
}

function loadStoredSettings() {
  try {
    const raw = localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function getTypeBadgeText(item) {
  if (item.createType === 'datetime') return '日期时间';
  if (item.createType === 'integer') return '整数';
  if (item.createType === 'number') return '数字';
  if (item.createType === 'url') return '链接';
  return '文本';
}

function renderFieldConfigRows(settings = loadStoredSettings() || {}) {
  const mergedFieldOptions = {
    ...defaultFieldOptions(),
    ...(settings.fieldOptions || {}),
  };

  DOM.fieldConfigBody.innerHTML = FIELD_DEFS.map((item) => {
    const cfg = mergedFieldOptions[item.key] || {};
    return `
      <tr data-field-key="${item.key}">
        <td>${item.label}</td>
        <td class="cell-center"><input class="field-toggle" type="checkbox" data-key="${item.key}" ${cfg.enabled !== false ? 'checked' : ''}></td>
        <td class="cell-center"><input class="field-autocreate" type="checkbox" data-key="${item.key}" ${cfg.autoCreate !== false ? 'checked' : ''}></td>
        <td><input class="name-input" data-key="${item.key}" value="${escapeHtml(cfg.name || item.defaultName)}"></td>
        <td><span class="type-badge">${getTypeBadgeText(item)}</span></td>
      </tr>
    `;
  }).join('');

  DOM.fieldConfigBody.querySelectorAll('input').forEach((input) => {
    input.addEventListener('change', saveSettingsFromDom);
    input.addEventListener('input', saveSettingsFromDom);
  });
}

function getFieldOptionsFromDom() {
  const fieldOptions = defaultFieldOptions();
  FIELD_DEFS.forEach((item) => {
    const toggle = DOM.fieldConfigBody.querySelector(`.field-toggle[data-key="${item.key}"]`);
    const autoCreate = DOM.fieldConfigBody.querySelector(`.field-autocreate[data-key="${item.key}"]`);
    const nameInput = DOM.fieldConfigBody.querySelector(`.name-input[data-key="${item.key}"]`);
    fieldOptions[item.key] = {
      enabled: Boolean(toggle?.checked),
      autoCreate: Boolean(autoCreate?.checked),
      name: (nameInput?.value || item.defaultName).trim() || item.defaultName,
    };
  });
  return fieldOptions;
}

function getSettings() {
  return {
    videoLimit: Math.max(1, Math.min(500, Number(DOM.videoLimit.value || 20))),
    pickStrategy: DOM.pickStrategy.value,
    accountFieldName: DOM.accountFieldName.value.trim() || '账号',
    skipEmptyHandle: DOM.skipEmptyHandle.value === 'true',
    batchHandlesText: DOM.batchHandlesText?.value || '',
    aiApiKey: DOM.aiApiKey?.value?.trim() || '',
    aiModel: DOM.aiModel?.value || 'deepseek-chat',
    aiScope: DOM.aiScope?.value || 'visible',
    aiMaxRows: clampNumber(DOM.aiMaxRows?.value || 200, 10, 1000, 200),
    aiQuestion: DOM.aiQuestion?.value || '',
    aiSystemPrompt: (DOM.aiSystemPrompt?.value || DEFAULT_AI_SYSTEM_PROMPT).trim(),
    fieldOptions: getFieldOptionsFromDom(),
  };
}

function applySettingsToDom(settings = {}) {
  DOM.videoLimit.value = settings.videoLimit || 20;
  DOM.pickStrategy.value = settings.pickStrategy || 'latest';
  DOM.accountFieldName.value = settings.accountFieldName || '账号';
  DOM.skipEmptyHandle.value = String(settings.skipEmptyHandle !== false);
  if (DOM.batchHandlesText) DOM.batchHandlesText.value = settings.batchHandlesText || '';
  if (DOM.aiApiKey) DOM.aiApiKey.value = settings.aiApiKey || '';
  if (DOM.aiModel) DOM.aiModel.value = settings.aiModel || 'deepseek-chat';
  if (DOM.aiScope) DOM.aiScope.value = settings.aiScope || 'visible';
  if (DOM.aiMaxRows) DOM.aiMaxRows.value = clampNumber(settings.aiMaxRows || 200, 10, 1000, 200);
  if (DOM.aiQuestion) DOM.aiQuestion.value = settings.aiQuestion || '';
  if (DOM.aiSystemPrompt) DOM.aiSystemPrompt.value = settings.aiSystemPrompt || DEFAULT_AI_SYSTEM_PROMPT;
  renderFieldConfigRows(settings);
}

function saveSettingsFromDom() {
  const settings = getSettings();
  const safeSettings = {
    ...settings,
    aiApiKey: '',
  };
  localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(safeSettings));
}

function bulkSetFieldOptions(mode, value) {
  const className = mode === 'enabled' ? '.field-toggle' : '.field-autocreate';
  DOM.fieldConfigBody.querySelectorAll(className).forEach((checkbox) => {
    checkbox.checked = value;
  });
  saveSettingsFromDom();
}

async function loadSdk() {
  if (state.sdk) return state.sdk;
  const candidates = [
    'https://esm.sh/@lark-base-open/js-sdk@0.5.0',
    'https://cdn.jsdelivr.net/npm/@lark-base-open/js-sdk@0.5.0/+esm',
  ];
  if (window.bitable) {
    state.sdk = { bitable: window.bitable };
    return state.sdk;
  }
  let lastError = null;
  for (const url of candidates) {
    try {
      const mod = await import(url);
      if (mod?.bitable) {
        state.sdk = mod;
        return state.sdk;
      }
    } catch (error) {
      lastError = error;
    }
  }
  throw new Error(`加载 @lark-base-open/js-sdk 失败：${lastError?.message || '未知错误'}`);
}

async function getActiveContext() {
  const sdk = await loadSdk();
  const bitable = sdk.bitable;
  const base = bitable.base;
  const selection = await base.getSelection();
  const table = selection.tableId ? await base.getTableById(selection.tableId) : await base.getActiveTable();
  const view = selection.viewId ? await table.getViewById(selection.viewId) : await table.getActiveView();
  const tableName = await table.getName();
  let viewName = '';
  try {
    if (view && typeof view.getName === 'function') {
      viewName = await view.getName();
    }
  } catch {
    viewName = '';
  }
  return { sdk, bitable, base, selection, table, view, tableName, viewName };
}

async function resolveFieldName(table, fieldId) {
  if (!fieldId) return '-';
  try {
    const fieldMetaList = await table.getFieldMetaList();
    const matched = fieldMetaList.find((item) => item.id === fieldId);
    return matched?.name || fieldId;
  } catch {
    return fieldId;
  }
}

async function refreshSelectionDisplay(force = false) {
  try {
    const { selection, table, tableName } = await getActiveContext();
    const selectionKey = JSON.stringify(selection || {});
    if (!force && selectionKey === state.lastSelectionKey) return;
    state.lastSelectionKey = selectionKey;

    DOM.currentTableName.textContent = tableName || '-';
    DOM.currentRecordId.textContent = selection?.recordId || '-';
    DOM.currentFieldName.textContent = await resolveFieldName(table, selection?.fieldId);
  } catch (error) {
    DOM.currentFieldName.textContent = '-';
    if (force) {
      log(`刷新当前选中失败：${error.message || error}`, 'error');
    }
  }
}

async function bindSelectionWatchers() {
  const { base } = await getActiveContext();
  if (state.selectionOff) state.selectionOff();

  if (typeof base.onSelectionChange === 'function') {
    state.selectionOff = base.onSelectionChange(async () => {
      await refreshSelectionDisplay(true);
    });
  }

  if (state.selectionPollTimer) {
    clearInterval(state.selectionPollTimer);
  }
  state.selectionPollTimer = setInterval(() => {
    refreshSelectionDisplay(false);
  }, 500);

  await refreshSelectionDisplay(true);
}

async function checkHealth() {
  try {
    const response = await fetch(`${BACKEND_URL}/health`);
    const data = await response.json();
    state.healthOk = Boolean(data.ok);
    DOM.healthText.textContent = state.healthOk
      ? `正常（Cookie:${data.cookie_configured ? '已配置' : '未配置'}）`
      : '异常';
    log(`服务检测完成：${JSON.stringify(data)}`);
    return data;
  } catch (error) {
    state.healthOk = false;
    DOM.healthText.textContent = `失败：${error.message}`;
    log(`服务检测失败：${error.message}`, 'error');
    throw error;
  }
}

async function getOrderedRecordIds(table, view) {
  try {
    if (view && typeof view.getVisibleRecordIdList === 'function') {
      const ids = await view.getVisibleRecordIdList();
      return (Array.isArray(ids) ? ids : []).filter(Boolean);
    }
  } catch (error) {
    log(`读取当前视图记录顺序失败，已回退到数据表顺序：${error.message || error}`);
  }
  return await table.getRecordIdList();
}

async function getFieldMetaMap(table) {
  const fieldMetaList = await table.getFieldMetaList();
  const byName = new Map();
  const byId = new Map();
  fieldMetaList.forEach((field) => {
    byName.set(field.name, field);
    byId.set(field.id, field);
  });
  return { fieldMetaList, byName, byId };
}

function pickVideo(videoList, strategy) {
  const list = Array.isArray(videoList) ? [...videoList] : [];
  if (!list.length) return null;
  if (strategy === 'first') return list[0];
  if (strategy === 'top_play') {
    return list.sort((a, b) => Number(b['播放量'] || 0) - Number(a['播放量'] || 0))[0];
  }
  if (strategy === 'top_like') {
    return list.sort((a, b) => Number(b['点赞量'] || b['点赞数'] || 0) - Number(a['点赞量'] || a['点赞数'] || 0))[0];
  }
  return list.sort((a, b) => parseDateTimeToTimestamp(b['发布日期']) - parseDateTimeToTimestamp(a['发布日期']))[0];
}

function resolveFieldType(sdk, typeKey) {
  const FieldType = sdk?.FieldType || sdk?.bitable?.FieldType;
  if (!FieldType) return null;
  if (typeKey === 'number' || typeKey === 'integer') return FieldType.Number ?? FieldType.Text ?? null;
  if (typeKey === 'url') return FieldType.Url ?? FieldType.URL ?? FieldType.Text ?? null;
  if (typeKey === 'datetime') return FieldType.DateTime ?? FieldType.Date ?? FieldType.Text ?? null;
  return FieldType.Text ?? null;
}

function parseDateTimeToTimestamp(value) {
  if (!value) return 0;
  if (typeof value === 'number') return value;
  const text = String(value).trim();
  if (!text) return 0;
  const match = text.match(/^(\d{4})-(\d{2})-(\d{2})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?$/);
  if (!match) {
    const parsed = Date.parse(text);
    return Number.isFinite(parsed) ? parsed : 0;
  }
  const [, year, month, day, hour = '00', minute = '00', second = '00'] = match;
  const date = new Date(
    Number(year),
    Number(month) - 1,
    Number(day),
    Number(hour),
    Number(minute),
    Number(second),
  );
  return date.getTime();
}


function extractVideoIdFromVideoUrl(value) {
  const text = String(value || '').trim();
  if (!text) return '';
  const match = text.match(/\/video\/(\d+)/);
  return match ? match[1] : '';
}

function sortVideosNewestFirst(videoList) {
  const seen = new Set();
  return (Array.isArray(videoList) ? [...videoList] : [])
    .filter(Boolean)
    .sort((a, b) => {
      const timeDiff = parseDateTimeToTimestamp(b?.['发布日期']) - parseDateTimeToTimestamp(a?.['发布日期']);
      if (timeDiff !== 0) return timeDiff;
      const aId = String(a?.['视频编号'] || extractVideoIdFromVideoUrl(a?.['视频链接']) || '');
      const bId = String(b?.['视频编号'] || extractVideoIdFromVideoUrl(b?.['视频链接']) || '');
      return bId.localeCompare(aId);
    })
    .filter((item) => {
      const id = String(item?.['视频编号'] || extractVideoIdFromVideoUrl(item?.['视频链接']) || '').trim();
      const uniqueKey = id || `${item?.['视频链接'] || ''}|${item?.['发布日期'] || ''}`;
      if (!uniqueKey || seen.has(uniqueKey)) return false;
      seen.add(uniqueKey);
      return true;
    });
}

function summarizePidCoverage(videoList) {
  const list = Array.isArray(videoList) ? videoList.filter(Boolean) : [];
  const withPid = list.filter((item) => String(item?.['带货商品编号'] || '').trim()).length;
  return {
    total: list.length,
    withPid,
    withoutPid: Math.max(0, list.length - withPid),
  };
}

function logPidCoverage(videoList, prefix = '本次视频数据') {
  const summary = summarizePidCoverage(videoList);
  if (!summary.total) return;
  if (summary.withoutPid > 0) {
    log(`${prefix}共 ${summary.total} 条，其中 ${summary.withoutPid} 条没有 PID，也会正常写入视频基础数据，不会跳过。`);
  } else {
    log(`${prefix}共 ${summary.total} 条，全部命中 PID。`);
  }
}

function parseHandlesText(raw) {
  const seen = new Set();
  const result = [];
  const parts = String(raw || '').split(/[\n\r,;\t]+/);
  for (const part of parts) {
    const value = part.trim();
    if (!value || seen.has(value)) continue;
    seen.add(value);
    result.push(value);
  }
  return result;
}

async function configureFieldAfterReady(table, fieldId, item) {
  try {
    const field = await table.getField(fieldId);
    if ((item.createType === 'integer' || item.createType === 'number') && typeof field.setFormatter === 'function') {
      await field.setFormatter(item.numberFormat || (item.createType === 'integer' ? '0' : '0.00'));
    }
    if (item.createType === 'datetime' && typeof field.setDateFormat === 'function') {
      await field.setDateFormat(item.dateFormat || 'yyyy-MM-dd HH:mm');
    }
    return true;
  } catch (error) {
    log(`字段“${item.defaultName}”格式设置失败：${error.message || error}`, 'error');
    return false;
  }
}

async function ensureAccountField(table, accountFieldName) {
  let fieldMap = await getFieldMetaMap(table);
  let fieldMeta = fieldMap.byName.get(accountFieldName);
  if (fieldMeta) return { fieldMap, fieldMeta };

  const sdk = await loadSdk();
  const fieldType = resolveFieldType(sdk, 'text');
  if (!fieldType) throw new Error('无法识别账号字段类型。');
  await table.addField({ type: fieldType, name: accountFieldName });
  await sleep(80);
  fieldMap = await getFieldMetaMap(table);
  fieldMeta = fieldMap.byName.get(accountFieldName);
  if (!fieldMeta) throw new Error(`账号字段“${accountFieldName}”自动创建失败。`);
  log(`已自动创建账号字段：${accountFieldName}`, 'success');
  return { fieldMap, fieldMeta };
}

async function ensureMappedFields(table, settings) {
  let fieldMap = await getFieldMetaMap(table);
  const createdNames = [];
  const skippedNames = [];
  const failedNames = [];
  const adjustedNames = [];
  const sdk = await loadSdk();

  for (const item of FIELD_DEFS) {
    const cfg = settings.fieldOptions[item.key];
    if (!cfg?.enabled) continue;
    const fieldName = (cfg.name || '').trim();
    if (!fieldName) continue;

    let fieldMeta = fieldMap.byName.get(fieldName);

    if (!fieldMeta) {
      if (!cfg.autoCreate) {
        skippedNames.push(fieldName);
        continue;
      }
      const fieldType = resolveFieldType(sdk, item.createType);
      if (!fieldType) {
        failedNames.push(`${fieldName}(字段类型不可用)`);
        continue;
      }
      try {
        await table.addField({ type: fieldType, name: fieldName });
        createdNames.push(fieldName);
        await sleep(80);
        fieldMap = await getFieldMetaMap(table);
        fieldMeta = fieldMap.byName.get(fieldName);
      } catch (error) {
        failedNames.push(`${fieldName}(${error.message || error})`);
        continue;
      }
    }

    const desiredType = resolveFieldType(sdk, item.createType);
    if (fieldMeta && desiredType != null && fieldMeta.type !== desiredType) {
      try {
        await table.setField(fieldMeta.id, { type: desiredType, name: fieldMeta.name });
        adjustedNames.push(`${fieldName}(已调整字段类型)`);
        await sleep(80);
        fieldMap = await getFieldMetaMap(table);
        fieldMeta = fieldMap.byName.get(fieldName);
      } catch (error) {
        failedNames.push(`${fieldName}(调整类型失败：${error.message || error})`);
      }
    }

    if (fieldMeta) {
      await configureFieldAfterReady(table, fieldMeta.id, item);
    }
  }

  if (createdNames.length) {
    log(`已自动创建字段：${createdNames.join('、')}`, 'success');
  }
  if (adjustedNames.length) {
    log(`已自动调整字段类型/格式：${adjustedNames.join('、')}`, 'success');
  }
  if (skippedNames.length) {
    log(`以下字段未勾选“自动创建”，缺失时已跳过：${skippedNames.join('、')}`);
  }
  if (failedNames.length) {
    log(`以下字段自动创建或调整失败：${failedNames.join('、')}`, 'error');
  }

  return fieldMap;
}

function getValueForFieldKey(result, pickedVideo, key) {
  const author = result?.作者信息 || {};
  switch (key) {
    case 'register_time': {
      const ts = parseDateTimeToTimestamp(author['注册时间(编号推算)'] || '');
      return ts || undefined;
    }
    case 'followers': return Number(author['作者粉丝数'] ?? 0);
    case 'publish_time': {
      const ts = parseDateTimeToTimestamp(pickedVideo?.['发布日期'] || '');
      return ts || undefined;
    }
    case 'video_url': return pickedVideo?.['视频链接'] || '';
    case 'product_pid': return pickedVideo?.['带货商品编号'] || '';
    case 'product_category': return pickedVideo?.['商品类目汇总'] || '';
    case 'play_count': return Number(pickedVideo?.['播放量'] ?? 0);
    case 'like_count': return Number(pickedVideo?.['点赞量'] ?? pickedVideo?.['点赞数'] ?? 0);
    case 'comment_count': return Number(pickedVideo?.['评论数'] ?? 0);
    case 'share_count': return Number(pickedVideo?.['分享数'] ?? 0);
    case 'collect_count': return Number(pickedVideo?.['收藏数'] ?? 0);
    case 'is_ad': return pickedVideo?.['是否投流'] || '否';
    case 'vq_score': return Number(pickedVideo?.['视频质量得分'] ?? 0);
    case 'category_main': return pickedVideo?.['视频大类目'] || '';
    case 'category_sub': return pickedVideo?.['视频小类目'] || '';
    default: return undefined;
  }
}

function buildRowPayload(result, pickedVideo, settings, fieldMap) {
  const payload = {};

  for (const item of FIELD_DEFS) {
    const cfg = settings.fieldOptions[item.key];
    if (!cfg?.enabled) continue;
    const fieldName = (cfg.name || '').trim();
    if (!fieldName) continue;
    const fieldMeta = fieldMap.byName.get(fieldName);
    if (!fieldMeta) continue;
    const value = getValueForFieldKey(result, pickedVideo, item.key);
    if (value === undefined) continue;
    payload[fieldMeta.id] = value;
  }

  return payload;
}

async function scrapeOneHandle(handle, videoLimit) {
  const response = await fetch(`${BACKEND_URL}/api/scrape/sync`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ handle, video_limit: videoLimit }),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`抓取失败(${response.status})：${text}`);
  }
  const data = await response.json();
  return data.result;
}

async function getHandlesFromTable(table, accountFieldName, skipEmpty) {
  const field = await table.getField(accountFieldName);
  const recordIds = await table.getRecordIdList();
  const rows = [];
  for (const recordId of recordIds) {
    const raw = (await table.getCellString(field.id, recordId) || '').trim();
    if (skipEmpty && !raw) continue;
    rows.push({ recordId, handle: raw });
  }
  return { field, rows };
}

async function updateRecordsInBatch(table, records) {
  const chunkSize = 200;
  for (let i = 0; i < records.length; i += chunkSize) {
    const chunk = records.slice(i, i + chunkSize);
    await table.setRecords(chunk);
  }
}

async function addRecordsInBatch(table, records) {
  const chunkSize = 200;
  for (let i = 0; i < records.length; i += chunkSize) {
    const chunk = records.slice(i, i + chunkSize);
    await table.addRecords(chunk);
  }
}

async function appendVideosImmediatelyForHandle(table, settings, fieldMap, accountFieldId, rawHandle) {
  const result = await scrapeOneHandle(rawHandle, settings.videoLimit);
  const author = result?.作者信息 || {};
  const videos = sortVideosNewestFirst(result['视频列表']);
  if (!videos.length) {
    log(`账号 ${rawHandle} 没有抓到可新增的视频数据。`);
    return 0;
  }
  logPidCoverage(videos, `账号 ${rawHandle} 抓取结果`);
  const recordsToAdd = videos.map((video) => {
    const fields = buildRowPayload(result, video, settings, fieldMap);
    fields[accountFieldId] = author['作者账号'] || rawHandle;
    return { fields };
  });
  await addRecordsInBatch(table, recordsToAdd);
  return recordsToAdd.length;
}

async function scrapeCurrentRow() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { selection, table, view } = await getActiveContext();
    const settings = getSettings();
    if (!selection.recordId) throw new Error('请先在表格里选中一行。');

    let fieldMap = await ensureMappedFields(table, settings);
    const accountField = await table.getField(settings.accountFieldName);
    const handle = (await table.getCellString(accountField.id, selection.recordId) || '').trim();
    if (!handle) throw new Error(`当前行的“${settings.accountFieldName}”为空。`);

    log(`开始抓取当前选中行账号，并按视频顺序向下填写：${handle}`);
    const result = await scrapeOneHandle(handle, settings.videoLimit);
    const author = result?.作者信息 || {};
    const videos = sortVideosNewestFirst(result['视频列表']);
    if (!videos.length) throw new Error('当前账号没有抓到可写入的视频数据。');
    log(`接口本次返回 ${videos.length} 条视频，已按发布时间从新到旧排序，准备开始向下写入。`);
    logPidCoverage(videos, '当前账号抓取结果');

    fieldMap = await getFieldMetaMap(table);
    const orderedRecordIds = await getOrderedRecordIds(table, view);
    const startIndex = orderedRecordIds.indexOf(selection.recordId);
    if (startIndex < 0) throw new Error('没有在当前视图中找到选中的起始行。');

    const existingTargetIds = orderedRecordIds.slice(startIndex, startIndex + videos.length);
    const updates = [];
    for (let i = 0; i < existingTargetIds.length; i += 1) {
      const video = videos[i];
      const fields = buildRowPayload(result, video, settings, fieldMap);
      fields[accountField.id] = author['作者账号'] || handle;
      updates.push({ recordId: existingTargetIds[i], fields });
    }

    if (updates.length) {
      await updateRecordsInBatch(table, updates);
    }

    const remainingVideos = videos.slice(existingTargetIds.length);
    if (remainingVideos.length) {
      const recordsToAdd = remainingVideos.map((video) => {
        const fields = buildRowPayload(result, video, settings, fieldMap);
        fields[accountField.id] = author['作者账号'] || handle;
        return { fields };
      });
      await addRecordsInBatch(table, recordsToAdd);
      log(`当前视图现有行不够，剩余 ${remainingVideos.length} 条已自动新增到表格底部继续写入。`);
    }

    log(`当前账号写入完成：${handle}，共写入 ${videos.length} 条视频。`, 'success');
    await refreshSelectionDisplay(true);
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}

function getVideoIdFromVideoItem(video) {
  return String(video?.['视频编号'] || extractVideoIdFromVideoUrl(video?.['视频链接']) || '').trim();
}

async function collectExistingBlockEntries(table, targetIds, fieldMap, settings) {
  const videoUrlFieldName = settings.fieldOptions?.video_url?.name?.trim();
  const videoUrlFieldMeta = videoUrlFieldName ? fieldMap.byName.get(videoUrlFieldName) : null;
  const rows = [];
  for (const recordId of targetIds) {
    let existingVideoId = '';
    if (videoUrlFieldMeta) {
      const existingUrl = (await table.getCellString(videoUrlFieldMeta.id, recordId) || '').trim();
      existingVideoId = extractVideoIdFromVideoUrl(existingUrl);
    }
    rows.push({ recordId, videoId: existingVideoId });
  }
  return rows;
}

async function updateAccountBlockByIds(table, settings, fieldMap, accountField, handle, targetIds, contextLabel = '') {
  const existingRows = await collectExistingBlockEntries(table, targetIds, fieldMap, settings);
  const oldVideoIds = existingRows.map((item) => item.videoId).filter(Boolean);
  const oldVideoIdSet = new Set(oldVideoIds);
  const requestVideoLimit = Math.max(1, settings.videoLimit, targetIds.length + Math.max(20, settings.videoLimit || 0));
  log(`开始${contextLabel}更新账号区域：${handle}，当前区域 ${targetIds.length} 行，本次抓取上限 ${requestVideoLimit} 条。更新逻辑：旧视频保留并按视频ID刷新，新视频追加新增行。`);

  const result = await scrapeOneHandle(handle, requestVideoLimit);
  const author = result?.作者信息 || {};
  const videos = sortVideosNewestFirst(result['视频列表']);
  if (!videos.length) {
    throw new Error(`账号 ${handle} 没有抓到可更新的视频数据。`);
  }
  logPidCoverage(videos, `账号 ${handle} ${contextLabel || ''}更新抓取结果`.trim());

  const videosById = new Map();
  for (const video of videos) {
    const videoId = getVideoIdFromVideoItem(video);
    if (videoId && !videosById.has(videoId)) {
      videosById.set(videoId, video);
    }
  }

  const refreshedFieldMap = await getFieldMetaMap(table);
  const updates = [];
  let unmatchedOldRows = 0;

  for (const row of existingRows) {
    if (!row.videoId) {
      unmatchedOldRows += 1;
      continue;
    }
    const matchedVideo = videosById.get(row.videoId);
    if (!matchedVideo) {
      unmatchedOldRows += 1;
      continue;
    }
    const fields = buildRowPayload(result, matchedVideo, settings, refreshedFieldMap);
    fields[accountField.id] = author['作者账号'] || handle;
    updates.push({ recordId: row.recordId, fields });
  }
  if (updates.length) {
    await updateRecordsInBatch(table, updates);
  }

  const newVideos = videos.filter((video) => {
    const videoId = getVideoIdFromVideoItem(video);
    return videoId && !oldVideoIdSet.has(videoId);
  });

  if (newVideos.length) {
    const recordsToAdd = newVideos.map((video) => {
      const fields = buildRowPayload(result, video, settings, refreshedFieldMap);
      fields[accountField.id] = author['作者账号'] || handle;
      return { fields };
    });
    await addRecordsInBatch(table, recordsToAdd);
    log(`账号 ${handle} 检测到 ${newVideos.length} 条新视频，旧行已原位更新，新视频已新增 ${newVideos.length} 行。`, 'success');
  } else {
    log(`账号 ${handle} 没有检测到新视频，已按视频ID刷新原有 ${updates.length} 行。`);
  }

  if (unmatchedOldRows > 0) {
    log(`账号 ${handle} 有 ${unmatchedOldRows} 行旧数据没有在本次返回结果里匹配到对应视频，已保留原内容不覆盖。`);
  }

  return {
    handle,
    result,
    author,
    videos,
    updatedCount: updates.length,
    targetCount: targetIds.length,
    newOnlyCount: newVideos.length,
    unmatchedOldRows,
  };
}

async function buildAccountBlocksFromView(table, view, accountField) {
  const orderedRecordIds = await getOrderedRecordIds(table, view);
  const blocks = [];
  let currentBlock = null;

  for (const recordId of orderedRecordIds) {
    const handle = (await table.getCellString(accountField.id, recordId) || '').trim();
    if (!handle) {
      currentBlock = null;
      continue;
    }
    if (currentBlock && currentBlock.handle === handle) {
      currentBlock.recordIds.push(recordId);
      continue;
    }
    currentBlock = { handle, recordIds: [recordId] };
    blocks.push(currentBlock);
  }

  return blocks.filter((block) => block.handle && block.recordIds?.length);
}

async function updateCurrentFilledBlock() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { selection, table, view } = await getActiveContext();
    const settings = getSettings();
    if (!selection.recordId) throw new Error('请先在表格里选中一行。');

    let fieldMap = await ensureMappedFields(table, settings);
    const accountField = await table.getField(settings.accountFieldName);
    const handle = (await table.getCellString(accountField.id, selection.recordId) || '').trim();
    if (!handle) throw new Error(`当前行的“${settings.accountFieldName}”为空。`);

    const orderedRecordIds = await getOrderedRecordIds(table, view);
    const startIndex = orderedRecordIds.indexOf(selection.recordId);
    if (startIndex < 0) throw new Error('没有在当前视图中找到选中的起始行。');

    const targetIds = [];
    for (let i = startIndex; i < orderedRecordIds.length; i += 1) {
      const recordId = orderedRecordIds[i];
      const cellHandle = (await table.getCellString(accountField.id, recordId) || '').trim();
      if (i === startIndex) {
        targetIds.push(recordId);
        continue;
      }
      if (!cellHandle || cellHandle !== handle) break;
      targetIds.push(recordId);
    }

    const summary = await updateAccountBlockByIds(table, settings, fieldMap, accountField, handle, targetIds);
    log(`当前账号区域更新完成：${handle}，已更新 ${summary.updatedCount} 行。`, 'success');
    await refreshSelectionDisplay(true);
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}

async function updateAllAccountBlocks() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { table, view } = await getActiveContext();
    const settings = getSettings();
    let fieldMap = await ensureMappedFields(table, settings);
    const accountField = await table.getField(settings.accountFieldName);
    const blocks = await buildAccountBlocksFromView(table, view, accountField);
    if (!blocks.length) throw new Error(`当前视图里没有可更新的“${settings.accountFieldName}”账号区域。`);

    log(`开始全局更新当前视图全部账号区域，共 ${blocks.length} 个账号块。每个账号都会单独抓取、单独写回：旧视频原位更新，新视频自动新增。`);
    let successCount = 0;
    let failedCount = 0;
    let totalUpdatedRows = 0;
    let totalNewVideos = 0;

    for (let index = 0; index < blocks.length; index += 1) {
      const block = blocks[index];
      log(`(${index + 1}/${blocks.length}) 开始全局更新：${block.handle}，区域 ${block.recordIds.length} 行。`);
      try {
        fieldMap = await getFieldMetaMap(table);
        const summary = await updateAccountBlockByIds(
          table,
          settings,
          fieldMap,
          accountField,
          block.handle,
          block.recordIds,
          '全局'
        );
        successCount += 1;
        totalUpdatedRows += summary.updatedCount;
        totalNewVideos += summary.newOnlyCount;
        log(`(${index + 1}/${blocks.length}) ${block.handle} 更新完成，已更新 ${summary.updatedCount} 行。`, 'success');
      } catch (error) {
        failedCount += 1;
        log(`(${index + 1}/${blocks.length}) ${block.handle} 更新失败：${error.message || error}`, 'error');
      }
    }

    if (!successCount) {
      throw new Error('全局更新没有成功处理任何账号区域。');
    }
    log(`全局更新完成：成功 ${successCount} 个账号块，失败 ${failedCount} 个账号块，共更新 ${totalUpdatedRows} 行，新增 ${totalNewVideos} 条新视频。`, 'success');
    await refreshSelectionDisplay(true);
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}

async function scrapeAllRowsFill() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { table } = await getActiveContext();
    const settings = getSettings();
    const fieldMap = await ensureMappedFields(table, settings);
    const { rows } = await getHandlesFromTable(table, settings.accountFieldName, settings.skipEmptyHandle);
    if (!rows.length) throw new Error('账号列没有可抓取的内容。');

    log(`准备逐行更新，共 ${rows.length} 行。这个模式是每个账号只更新 1 行代表视频。`);
    let successCount = 0;
    for (let index = 0; index < rows.length; index += 1) {
      const row = rows[index];
      if (!row.handle) continue;
      log(`(${index + 1}/${rows.length}) 更新 ${row.handle}`);
      try {
        const result = await scrapeOneHandle(row.handle, settings.videoLimit);
        const sortedVideos = sortVideosNewestFirst(result['视频列表']);
        logPidCoverage(sortedVideos, `账号 ${row.handle} 代表视频抓取结果`);
        const pickedVideo = pickVideo(sortedVideos, settings.pickStrategy);
        const fields = buildRowPayload(result, pickedVideo, settings, fieldMap);
        await updateRecordsInBatch(table, [{ recordId: row.recordId, fields }]);
        successCount += 1;
      } catch (error) {
        log(`(${index + 1}/${rows.length}) ${row.handle} 更新失败：${error.message || error}`, 'error');
      }
    }
    log(`批量逐行更新完成，共成功更新 ${successCount} 行。`, 'success');
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}

async function appendAllVideosRows() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { table } = await getActiveContext();
    const settings = getSettings();
    let fieldMap = await ensureMappedFields(table, settings);
    const accountField = await table.getField(settings.accountFieldName);

    const { rows } = await getHandlesFromTable(table, settings.accountFieldName, settings.skipEmptyHandle);
    if (!rows.length) throw new Error('账号列没有可抓取的内容。');

    let totalAdded = 0;
    for (let index = 0; index < rows.length; index += 1) {
      const row = rows[index];
      if (!row.handle) continue;
      log(`(${index + 1}/${rows.length}) 抓取 ${row.handle} 的全部视频，并立即新增到表格`);
      try {
        fieldMap = await getFieldMetaMap(table);
        const added = await appendVideosImmediatelyForHandle(table, settings, fieldMap, accountField.id, row.handle);
        totalAdded += added;
        log(`(${index + 1}/${rows.length}) ${row.handle} 已新增 ${added} 行。`, 'success');
      } catch (error) {
        log(`(${index + 1}/${rows.length}) ${row.handle} 失败：${error.message || error}`, 'error');
      }
    }
    if (!totalAdded) throw new Error('没有可新增的视频数据。');
    log(`按账号列逐个新增完成，共新增 ${totalAdded} 行。`, 'success');
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}

async function appendFromTextarea() {
  setBusy(true);
  try {
    saveSettingsFromDom();
    await checkHealth();
    const { table } = await getActiveContext();
    const settings = getSettings();
    const handles = parseHandlesText(settings.batchHandlesText);
    if (!handles.length) throw new Error('请先在插件页输入账号，一行一个。');

    let fieldMap = await ensureMappedFields(table, settings);
    const accountFieldInfo = await ensureAccountField(table, settings.accountFieldName);
    fieldMap = accountFieldInfo.fieldMap;
    const accountFieldId = accountFieldInfo.fieldMeta.id;

    let totalAdded = 0;
    for (let index = 0; index < handles.length; index += 1) {
      const rawHandle = handles[index];
      log(`(${index + 1}/${handles.length}) 开始抓取并写入：${rawHandle}`);
      try {
        fieldMap = await getFieldMetaMap(table);
        const added = await appendVideosImmediatelyForHandle(table, settings, fieldMap, accountFieldId, rawHandle);
        totalAdded += added;
        log(`(${index + 1}/${handles.length}) ${rawHandle} 已立即写入 ${added} 行。`, 'success');
      } catch (error) {
        log(`(${index + 1}/${handles.length}) ${rawHandle} 失败：${error.message || error}`, 'error');
      }
    }
    if (!totalAdded) throw new Error('没有成功新增任何视频数据。');
    log(`插件页批量输入账号执行完成，共新增 ${totalAdded} 行。`, 'success');
  } catch (error) {
    log(error.message || String(error), 'error');
  } finally {
    setBusy(false);
  }
}



function parsePossibleNumber(value) {
  const raw = String(value ?? '').trim();
  if (!raw) return null;
  const cleaned = raw.replace(/,/g, '').replace(/%$/g, '');
  if (!/^-?\d+(\.\d+)?$/.test(cleaned)) {
    return null;
  }
  const num = Number(cleaned);
  return Number.isFinite(num) ? num : null;
}

function formatStatNumber(value) {
  if (!Number.isFinite(value)) return String(value);
  return Math.abs(value) >= 100 ? value.toFixed(0) : value.toFixed(2);
}

function buildNumericStats(rows, columnNames) {
  const stats = [];
  for (const name of columnNames) {
    const numbers = rows
      .map((row) => parsePossibleNumber(row[name]))
      .filter((value) => value !== null);
    if (numbers.length < 2) continue;
    const sum = numbers.reduce((acc, value) => acc + value, 0);
    stats.push({
      field_name: name,
      numeric_count: numbers.length,
      min: Number(formatStatNumber(Math.min(...numbers))),
      max: Number(formatStatNumber(Math.max(...numbers))),
      avg: Number(formatStatNumber(sum / numbers.length)),
      sum: Number(formatStatNumber(sum)),
    });
  }
  return stats;
}

function clearAiAnswer() {
  DOM.aiMeta.textContent = '等待读取表格并分析…';
  DOM.aiAnswer.textContent = '这里会显示 AI 分析结果。';
  updateAiStatus('pending', '未分析');
}

function resetAiPrompt() {
  DOM.aiSystemPrompt.value = DEFAULT_AI_SYSTEM_PROMPT;
  saveSettingsFromDom();
  log('AI 系统提示词已恢复为默认版本。', 'success');
}

function formatUsageText(usage = {}) {
  const promptTokens = Number(usage.prompt_tokens || 0);
  const completionTokens = Number(usage.completion_tokens || 0);
  const totalTokens = Number(usage.total_tokens || 0);
  if (!promptTokens && !completionTokens && !totalTokens) return '未返回 token 用量';
  return `prompt=${promptTokens}，completion=${completionTokens}，total=${totalTokens}`;
}

async function readAiSnapshotRow(table, fieldMetaList, recordId, scopeIndex) {
  const row = {
    __record_id: recordId,
    __scope_index: scopeIndex,
  };
  let nonEmpty = false;

  const cells = await mapWithConcurrency(fieldMetaList, AI_FIELD_READ_CONCURRENCY, async (field) => {
    try {
      const text = (await table.getCellString(field.id, recordId) || '').trim();
      return { name: field.name, text };
    } catch {
      return { name: field.name, text: '' };
    }
  });

  cells.forEach(({ name, text }) => {
    if (!text) return;
    row[name] = text;
    nonEmpty = true;
  });

  return nonEmpty ? row : null;
}

async function buildAiTableSnapshot(settings) {
  const { table, view, selection, tableName, viewName } = await getActiveContext();
  const fieldMetaList = await table.getFieldMetaList();
  const scopeRecordIds = settings.aiScope === 'all'
    ? await table.getRecordIdList()
    : await getOrderedRecordIds(table, view);
  const maxRows = clampNumber(settings.aiMaxRows, 10, 1000, 200);
  const rows = [];
  let scannedRows = 0;

  log(`AI start reading table: scope=${settings.aiScope}, records=${scopeRecordIds.length}, fields=${fieldMetaList.length}, maxRows=${maxRows}.`);
  if (fieldMetaList.length > 30) {
    log(`AI read warning: current table has ${fieldMetaList.length} fields, so snapshot generation may take longer.`);
  }

  for (const recordId of scopeRecordIds) {
    if (rows.length >= maxRows) break;
    scannedRows += 1;
    const row = await readAiSnapshotRow(table, fieldMetaList, recordId, scannedRows);
    if (row) {
      rows.push(row);
    }

    if (
      scannedRows === 1
      || scannedRows % AI_PROGRESS_EVERY_ROWS === 0
      || rows.length >= maxRows
      || scannedRows === scopeRecordIds.length
    ) {
      DOM.aiMeta.textContent = `正在读取表格：已扫描 ${scannedRows}/${scopeRecordIds.length} 行，已收集 ${rows.length}/${maxRows} 行…`;
      await sleep(0);
    }
  }

  return {
    table_name: tableName || '',
    view_name: viewName || '',
    scope: settings.aiScope,
    extracted_at: new Date().toISOString(),
    scope_total_rows: scopeRecordIds.length,
    scanned_rows: scannedRows,
    included_rows: rows.length,
    max_rows: maxRows,
    truncated: scannedRows < scopeRecordIds.length,
    selection: {
      record_id: selection?.recordId || '',
      field_id: selection?.fieldId || '',
    },
    columns: fieldMetaList.map((field) => ({
      id: field.id,
      name: field.name,
      type: field.type,
    })),
    numeric_stats: buildNumericStats(rows, fieldMetaList.map((field) => field.name)),
    rows,
  };
}

async function analyzeTableWithAi() {
  setBusy(true);
  updateAiStatus('pending', '分析中…');
  DOM.aiMeta.textContent = '正在读取当前表格数据…';
  DOM.aiAnswer.textContent = '正在分析，请稍候…';

  try {
    saveSettingsFromDom();
    await checkHealth();
    const settings = getSettings();

    if (!settings.aiApiKey) {
      throw new Error('请先填写 DeepSeek API Key。');
    }
    if (!settings.aiQuestion.trim()) {
      throw new Error('请先输入你要问 AI 的问题。');
    }

    const snapshot = await buildAiTableSnapshot(settings);
    if (!snapshot.included_rows) {
      throw new Error('当前读取范围内没有可分析的非空数据。');
    }

    DOM.aiMeta.textContent = `已读取 ${snapshot.included_rows} 行，正在发送给 ${settings.aiModel} 分析…`;
    log(`AI 已读取表格“${snapshot.table_name || '-'}”${snapshot.view_name ? ` / 视图“${snapshot.view_name}”` : ''}，范围：${settings.aiScope === 'all' ? '整表' : '当前视图'}，行数：${snapshot.included_rows}/${snapshot.scope_total_rows}${snapshot.truncated ? '（已截断）' : ''}。`);

    const response = await fetch(`${BACKEND_URL}/api/ai/analyze-table`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        api_key: settings.aiApiKey,
        model: settings.aiModel,
        question: settings.aiQuestion,
        system_prompt: settings.aiSystemPrompt,
        table_snapshot: snapshot,
      }),
    });

    if (!response.ok) {
      let message = `AI 分析失败(${response.status})`;
      try {
        const errorData = await response.json();
        message = errorData?.detail || message;
      } catch {
        const text = await response.text();
        if (text) message = text;
      }
      throw new Error(message);
    }

    const data = await response.json();
    DOM.aiAnswer.textContent = data.answer || 'AI 没有返回内容。';
    DOM.aiMeta.textContent = `分析完成：${data.model || settings.aiModel}｜读取 ${snapshot.included_rows}/${snapshot.scope_total_rows} 行${snapshot.truncated ? '｜已截断' : ''}｜${formatUsageText(data.usage)}`;
    updateAiStatus('ok', '分析完成');
    log(`AI 分析完成，模型：${data.model || settings.aiModel}，${formatUsageText(data.usage)}。`, 'success');
  } catch (error) {
    const message = error?.message || String(error);
    DOM.aiMeta.textContent = `分析失败：${message}`;
    DOM.aiAnswer.textContent = `分析失败：${message}`;
    updateAiStatus('bad', '分析失败');
    log(`AI 分析失败：${message}`, 'error');
  } finally {
    setBusy(false);
  }
}

async function init() {
  applySettingsToDom(loadStoredSettings() || {});
  clearAiAnswer();

  [
    DOM.videoLimit,
    DOM.pickStrategy,
    DOM.accountFieldName,
    DOM.skipEmptyHandle,
    DOM.batchHandlesText,
    DOM.aiApiKey,
    DOM.aiModel,
    DOM.aiScope,
    DOM.aiMaxRows,
    DOM.aiQuestion,
    DOM.aiSystemPrompt,
  ].forEach((el) => {
    if (!el) return;
    el.addEventListener('change', saveSettingsFromDom);
    el.addEventListener('input', saveSettingsFromDom);
  });

  DOM.btnClearLog.addEventListener('click', () => { DOM.logBox.textContent = '日志已清空。'; });
  DOM.btnHealth.addEventListener('click', checkHealth);
  DOM.btnCurrent.addEventListener('click', scrapeCurrentRow);
  DOM.btnUpdateCurrentBlock.addEventListener('click', updateCurrentFilledBlock);
  DOM.btnUpdateAllBlocks.addEventListener('click', updateAllAccountBlocks);
  DOM.btnAllRows.addEventListener('click', scrapeAllRowsFill);
  DOM.btnAppendVideos.addEventListener('click', appendAllVideosRows);
  DOM.btnBatchInputAppend.addEventListener('click', appendFromTextarea);
  DOM.btnEnableAllFields.addEventListener('click', () => bulkSetFieldOptions('enabled', true));
  DOM.btnDisableAllFields.addEventListener('click', () => bulkSetFieldOptions('enabled', false));
  DOM.btnAutoCreateAllFields.addEventListener('click', () => bulkSetFieldOptions('autocreate', true));
  DOM.btnAutoCreateNoneFields.addEventListener('click', () => bulkSetFieldOptions('autocreate', false));
  DOM.btnAiAnalyze.addEventListener('click', analyzeTableWithAi);
  DOM.btnAiResetPrompt.addEventListener('click', resetAiPrompt);
  DOM.btnAiClearAnswer.addEventListener('click', clearAiAnswer);

  try {
    await loadSdk();
    updateSdkStatus(true, 'SDK 已初始化');
    log('多维表格 SDK 初始化成功。', 'success');
    await bindSelectionWatchers();
    await checkHealth();
  } catch (error) {
    updateSdkStatus(false, 'SDK 初始化失败');
    log(error.message || String(error), 'error');
  }
}

window.addEventListener('focus', () => refreshSelectionDisplay(true));
init();
