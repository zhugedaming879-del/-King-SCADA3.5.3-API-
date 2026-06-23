/**
 * KingSCADA Web Client v4 — 模块化版
 * Vue 3 CDN Global Build + Element Plus
 *
 * 组件文件在 components/ 目录，按需加载。
 * 注意：所有文件通过 <script> 标签加载（CDN 全局方案，无打包工具）。
 */
const { createApp, reactive } = Vue;
const { createRouter, createWebHistory } = VueRouter;

// ═══════════════════════════════════════════════════
//  Router
// ═══════════════════════════════════════════════════
const routes = [
  { path: '/', component: DashboardView },
  { path: '/dashboard', component: DashboardView },
  { path: '/connection', component: ConnectionView },
  { path: '/csv', component: DataManageView },
  { path: '/data', component: DataMonitorView },
  { path: '/rw', component: ReadWriteView },
  { path: '/history', component: HistoryView },
  { path: '/logs', component: LogViewerView },
];
const router = createRouter({ history: createWebHistory(), routes });

// ═══════════════════════════════════════════════════
//  AppLayout — 侧边栏 + 主内容区
// ═══════════════════════════════════════════════════
const AppLayout = {
  mixins: [useStore],
  template: /*html*/`<div class="app-container">
    <div class="sidebar">
      <div class="sb-logo">SL</div>
      <router-link v-for="item in navItems" :key="item.path" :to="item.path" class="sb-item" :class="{active:isActive(item.path)}" :title="item.label">
        <span class="sb-icon">{{item.icon}}</span>
        <span class="sb-text">{{item.label}}</span>
      </router-link>
      <div class="sb-sep"></div>
      <button class="sb-item" @click="toggleTheme" :title="themeLabel">
        <span class="sb-icon">{{themeIcon}}</span>
        <span class="sb-text">主题</span>
      </button>
    </div>
    <div class="main-shell">
      <header class="topbar">
        <div class="topbar-left">
          <span class="topbar-title">SCADA Link</span>
          <span class="topbar-badge">{{S.usingMock?'MOCK':'REAL'}}</span>
          <span v-if="S.ro" class="topbar-badge" style="color:var(--color-error);background:rgba(220,38,38,.12)">READ ONLY</span>
        </div>
        <div class="topbar-right">
          <span class="status-dot" :class="S.conn?'connected':'disconnected'"></span>
          <span class="topbar-status">{{S.conn?'已连接':'未连接'}} · {{S.tags.length}} tags · {{S.mode||'-'}}</span>
        </div>
      </header>
      <main class="main-content">
        <router-view class="view"/>
      </main>
    </div>
  </div>`,
  data() {
    const savedTheme = localStorage.getItem('scada-theme');
    return {
      dark: savedTheme ? savedTheme !== 'light' : true,
      navItems: [
        { path: '/dashboard', icon: '🏠', label: '首页' },
        { path: '/connection', icon: '🌐', label: '连接管理' },
        { path: '/csv', icon: '🗄️', label: '数据后台' },
        { path: '/data', icon: '📡', label: '数据监控' },
        { path: '/rw', icon: '✏️', label: '数据读写' },
        { path: '/logs', icon: '📋', label: '运行日志' },
      ],
    };
  },
  computed: {
    route() { return this.$route.path; },
    themeIcon() { return this.dark ? '☀️' : '🌙'; },
    themeLabel() { return this.dark ? '浅色' : '深色'; },
  },
  methods: {
    isActive(path) {
      const current = this.$route.path === '/' ? '/dashboard' : this.$route.path;
      return current === path;
    },
    toggleTheme() {
      this.dark = !this.dark;
      const theme = this.dark ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', theme);
      localStorage.setItem('scada-theme', theme);
    },
    _applyTheme() {
      const theme = this.dark ? 'dark' : 'light';
      document.documentElement.setAttribute('data-theme', theme);
    },
    _onKey(e) {
      if (e.ctrlKey && !e.altKey && !e.metaKey) {
        const map = { '0': '/dashboard', '1': '/connection', '2': '/csv', '3': '/data', '4': '/rw', '5': '/logs' };
        if (map[e.key] && this.$router) { e.preventDefault(); this.$router.push(map[e.key]); }
      }
    },
  },
  created() {
    this._applyTheme();
    document.addEventListener('keydown', this._onKey);
  },
  beforeUnmount() {
    document.removeEventListener('keydown', this._onKey);
  },
  watch: {
    '$route.path': { handler(t) { if (t === '/dashboard') store.load(); }, immediate: true }
  }
};

// ═══════════════════════════════════════════════════
//  Bootstrap
// ═══════════════════════════════════════════════════
const app = createApp(AppLayout);
app.component('history-view', HistoryView);
app.use(ElementPlus);
app.use(router);
app.mount('#app');
store.load();
