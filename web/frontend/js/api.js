/**
 * api.js — KingSCADA Web API 客户端 v2
 * 统一封装所有后端接口调用。
 * 新增: 请求去重（GET 缓存）+ 写操作防抖
 */
const API_BASE = '/api';

const ApiClient = {
  // ── 请求去重缓存 ──
  _pending: {},          // key → Promise (进行中的请求，自动去重)
  _lastResult: {},       // key → { data, time }  (最近 2 秒内的结果)
  _writeLocked: false,   // 写操作互斥锁

  /**
   * 生成去重 key: "GET:/api/data/tags?page=1&pageSize=50"
   */
  _cacheKey(method, path, params) {
    if (!params) return `${method}:${path}`;
    return `${method}:${path}?${new URLSearchParams(params)}`;
  },

  async _request(method, path, body = null, params = null) {
    const cacheKey = this._cacheKey(method, path, params);

    // GET 去重: 正在进行的相同请求直接复用 Promise
    if (method === 'GET' && this._pending[cacheKey]) {
      return this._pending[cacheKey];
    }

    // GET 缓存: 2 秒内的相同请求直接返回缓存
    if (method === 'GET') {
      const cached = this._lastResult[cacheKey];
      if (cached && (Date.now() - cached.time) < 2000) {
        return cached.data;
      }
    }

    // 写操作防抖: 上一个写操作未完成时阻止新的写请求
    const isWrite = method === 'POST' && (path.includes('/write') || path.includes('/rw/'));
    if (isWrite) {
      if (this._writeLocked) {
        throw new ApiError('上一个写操作尚未完成，请稍后再试', 429);
      }
      this._writeLocked = true;
    }

    let url = `${API_BASE}${path}`;
    if (params) {
      url += `?${new URLSearchParams(params).toString()}`;
    }
    const opts = { method, headers: { 'Content-Type': 'application/json' } };
    if (body && method !== 'GET') {
      opts.body = JSON.stringify(body);
    }

    const t0 = performance.now();
    let resp, data;
    try {
      const promise = fetch(url, opts).then(async r => {
        let d;
        try { d = await r.json(); } catch (e) { d = { raw: await r.text() }; }
        const elapsed = performance.now() - t0;
        d._elapsed = Math.round(elapsed);
        d._status = r.status;
        if (!r.ok) {
          throw new ApiError(d.detail || d.message || `HTTP ${r.status}`, r.status, d);
        }
        return d;
      });

      // GET 请求存入 pending 池（去重）
      if (method === 'GET') {
        this._pending[cacheKey] = promise;
      }

      data = await promise;

      // GET 结果缓存
      if (method === 'GET') {
        this._lastResult[cacheKey] = { data, time: Date.now() };
      } else {
        this.clearCache();
      }
    } finally {
      if (method === 'GET') {
        delete this._pending[cacheKey];
      }
      if (isWrite) {
        this._writeLocked = false;
      }
    }

    return data;
  },

  // ── 清空去重缓存 ──
  clearCache() {
    this._pending = {};
    this._lastResult = {};
  },

  // ── 强制刷新（跳过缓存） ──
  async refresh(path, params = null) {
    const cacheKey = this._cacheKey('GET', path, params);
    delete this._lastResult[cacheKey];
    return this._request('GET', path, null, params);
  },

  // ── 连接 ──
  connection: {
    status:  ()            => ApiClient._request('GET', '/connection/status'),
    test:    (cfg)         => ApiClient._request('POST', '/connection/test', cfg),
    connect: (cfg)         => ApiClient._request('POST', '/connection/connect', cfg),
    disconnect: ()         => ApiClient._request('POST', '/connection/disconnect'),
  },

  // ── CSV ──
  csv: {
    upload:   (formData)   => ApiClient._upload('/csv/upload', formData),
    preview:  (formData)   => ApiClient._upload('/csv/preview', formData),
    template: ()           => fetch(`${API_BASE}/csv/template`).then(r => r.blob()),
    tags:     ()           => ApiClient._request('GET', '/csv/tags'),
  },

  async _upload(path, formData) {
    const t0 = performance.now();
    const resp = await fetch(`${API_BASE}${path}`, { method: 'POST', body: formData });
    const elapsed = performance.now() - t0;
    const data = await resp.json();
    data._elapsed = Math.round(elapsed);
    if (!resp.ok) throw new ApiError(data.detail || 'Upload failed', resp.status, data);
    this.clearCache();
    return data;
  },

  // ── 数据监控 ──
  data: {
    read:   (req)      => ApiClient._request('POST', '/data/read', req),
    tags:   (params)   => ApiClient._request('GET', '/data/tags', null, params),
    groups: ()         => ApiClient._request('GET', '/data/groups'),
    types:  ()         => ApiClient._request('GET', '/data/types'),
    single: (tid)      => ApiClient._request('GET', `/data/read/${tid}`),
    save:   (tagId, updates) => ApiClient._request('POST', '/data/tags/save', { tag_id: tagId, ...updates }),
    upsert: (tag, originalTagId = null) => ApiClient._request('POST', '/data/tags/upsert', { tag, original_tag_id: originalTagId }),
    importTags: (tags) => ApiClient._request('POST', '/data/tags/import', { tags }),
    delete: (tagIds)   => ApiClient._request('POST', '/data/tags/delete', { tag_ids: tagIds, confirm: true }),
    batchUpdate: (tagIds, updates) => ApiClient._request('POST', '/data/tags/batch-update', { tag_ids: tagIds, ...updates, confirm: true }),
  },

  // ── 读写 ──
  rw: {
    batchRead:  (req)  => ApiClient._request('POST', '/rw/batch-read', req),
    batchWrite: (req)  => ApiClient._request('POST', '/rw/batch-write', req),
    bulkWrite:  (req)  => ApiClient._request('POST', '/rw/bulk-write', req),
    singleRead: (tid)  => ApiClient._request('GET', `/data/read/${tid}`),
    singleWrite:(req)  => ApiClient._request('POST', '/rw/single-write', req),
    preview:    (req)  => ApiClient._request('POST', '/rw/preview', req),
  },

  // ── 历史 ──
  history: {
    recent: (n)        => ApiClient._request('GET', '/history/recent', null, { limit: n || 5 }),
    all:    (p)        => ApiClient._request('GET', '/history/all', null, p),
    clear:  ()         => ApiClient._request('POST', '/history/clear', { confirm: true }),
    exportUrl: ()      => `${API_BASE}/history/export`,
  },

  // ── 日志 ──
  logs: {
    get:    (p)        => ApiClient._request('GET', '/logs', null, p),
    clear:  ()         => ApiClient._request('POST', '/logs/clear', { confirm: true }),
    levels: ()         => ApiClient._request('GET', '/logs/levels'),
    exportUrl: ()      => `${API_BASE}/logs/export`,
  },

  // ── 调试 ──
  debug: {
    recent: (n)        => ApiClient._request('GET', '/debug/recent', null, { limit: n || 20 }),
    detail: (id)       => ApiClient._request('GET', `/debug/${id}`),
    clear:  ()         => ApiClient._request('POST', '/debug/clear', { confirm: true }),
  },

  health: ()            => ApiClient._request('GET', '/health'),
  healthSummary: ()     => ApiClient._request('GET', '/health/summary'),
};

class ApiError extends Error {
  constructor(msg, status, data) {
    super(msg);
    this.status = status;
    this.data = data;
  }
}
