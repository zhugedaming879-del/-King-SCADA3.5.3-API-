/**
 * store.js — 全局响应式 Store
 */
const store = Vue.reactive({
  conn: false, tags: [], groups: [], types: [], ro: false,
  mode: 'unknown', requestedMode: 'auto', usingMock: false,
  dllAvailable: true, lastError: '', statusMessage: '',
  loadingStatus: false, loadingTags: false,
  customGroups: {},  // { groupName: [tagId, ...] }, 用户新建分组
  get allGroups() {
    return [...new Set([...this.groups, ...Object.keys(this.customGroups)])];
  },
  async loadStatus() {
    this.loadingStatus = true;
    try {
      const s = await ApiClient.connection.status();
      this.conn = !!s.connected;
      this.mode = s.mode || (s.mock ? 'mock' : 'real');
      this.requestedMode = s.requestedMode || 'auto';
      this.usingMock = !!(s.usingMock || s.mock);
      this.dllAvailable = s.dllAvailable !== false;
      this.lastError = s.lastError || '';
      this.ro = !!s.readOnly;
      this.statusMessage = s.message || '';
      return s;
    } catch (e) {
      this.conn = false;
      this.lastError = e.message;
      throw e;
    } finally {
      this.loadingStatus = false;
    }
  },
  async loadTags() {
    this.loadingTags = true;
    try {
      const d = await ApiClient.data.tags({ pageSize: 5000 });
      this.tags = d.items || [];
      this.groups = [...new Set(this.tags.map(t => t.group).filter(Boolean))];
      this.types = [...new Set(this.tags.map(t => t.dataType).filter(Boolean))];
      return d;
    } finally {
      this.loadingTags = false;
    }
  },
  async load() {
    try {
      await this.loadStatus();
      await this.loadTags();
    } catch (e) { console.warn('load:', e.message); }
  }
});

const useStore = { computed: { S() { return store; } } };
