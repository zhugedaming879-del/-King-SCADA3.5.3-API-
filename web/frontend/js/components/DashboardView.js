/**
 * DashboardView.js — 仪表盘首页
 * 显示连接状态、标签统计、质量概览、最近告警、快捷导航
 */
const DashboardView = {
  mixins: [useStore],
  template: /*html*/`<div style="display:flex;flex-direction:column;gap:16px">
    <section class="hero">
      <div class="hero-left">
        <div class="hero-icon">⌂</div>
        <div>
          <div class="hero-title">SCADA Link</div>
          <div class="hero-desc">连接状态、点表质量、异常变量和快捷操作总览</div>
        </div>
      </div>
      <div class="hero-stats">
        <div class="hero-stat"><span class="hero-num" :style="{color:S.conn?'var(--color-success)':'var(--text-disabled)'}">{{S.conn?'ON':'OFF'}}</span><span class="hero-label">连接</span></div>
        <div class="hero-stat accent"><span class="hero-num">{{S.tags.length}}</span><span class="hero-label">变量</span></div>
        <div class="hero-stat"><span class="hero-num" style="color:var(--color-error)">{{badTags.length}}</span><span class="hero-label">异常</span></div>
      </div>
    </section>
    <!-- 状态卡片行 -->
    <div class="stat-cards">
      <div class="stat-card" style="border-top:3px solid var(--color-connection)">
        <div class="stat-card-title">🔗 连接状态</div>
        <div class="stat-card-value" :style="{color: S.conn ? 'var(--color-success)' : 'var(--color-offline)'}">
          <span class="status-dot" :class="S.conn?'connected':'disconnected'" style="margin-right:8px"></span>
          <span style="margin-right:6px">📶</span>
          {{S.conn ? '已连接' : '未连接'}}
        </div>
        <div class="stat-card-sub">{{S.conn ? S.tags.length + ' 个变量在线' : '点击连接管理'}}</div>
      </div>
      <div class="stat-card" style="border-top:3px solid var(--color-data)">
        <div class="stat-card-title">变量总数</div>
        <div class="stat-card-value">{{S.tags.length}}</div>
        <div class="stat-card-sub">{{S.groups.length}} 个分组</div>
      </div>
      <div class="stat-card" style="border-top:3px solid var(--color-success)">
        <div class="stat-card-title">质量良好</div>
        <div class="stat-card-value" :style="{color: goodRate > 90 ? 'var(--color-success)' : 'var(--color-warning)'}">{{goodCount}}</div>
        <div class="stat-card-sub">{{goodRate}}% 在线质量</div>
      </div>
      <div class="stat-card" style="border-top:3px solid var(--color-error)">
        <div class="stat-card-title">质量异常</div>
        <div class="stat-card-value" :style="{color: badCount > 0 ? 'var(--color-error)' : 'var(--color-success)'}">{{badCount}}</div>
        <div class="stat-card-sub">{{badTags.length}} 个异常变量</div>
      </div>
    </div>

    <!-- 快捷操作区 -->
    <div style="display:flex;gap:12px">
      <div style="flex:1" class="card" style="border-top:3px solid var(--color-purple)">
        <div class="card-header"><span style="color:var(--color-purple)">⚡ 快捷操作</span></div>
        <div style="display:flex;flex-wrap:wrap;gap:8px">
          <el-button size="small" @click="$router.push('/dashboard')">🏠 首页</el-button>
          <el-button size="small" @click="$router.push('/connection')">🌐 连接管理</el-button>
          <el-button type="warning" size="small" @click="$router.push('/csv')">🗄️ 数据后台</el-button>
          <el-button type="primary" size="small" @click="$router.push('/data')">📡 数据监控</el-button>
          <el-button type="success" size="small" @click="$router.push('/rw')">✏️ 数据读写</el-button>
          <el-button size="small" @click="$router.push('/logs')">📋 运行日志</el-button>
        </div>
      </div>
      <div style="flex:1" class="card" style="border-top:3px solid var(--color-info)">
        <div class="card-header"><span style="color:var(--color-info)">ℹ 系统信息</span></div>
        <div style="font-size:13px;color:var(--text-body);line-height:2">
          <div>🖥 服务器: {{info.mode==='mock'?'模拟模式':'真实模式'}}</div>
          <div>📦 变量数: {{info.tags || S.tags.length}}</div>
          <div>⏱ 运行时间: {{uptimeStr}}</div>
          <div>📊 读写记录: {{info.history_entries || 0}} 条</div>
          <div v-if="info.last_read_seconds_ago">📥 最近读取: {{info.last_read_seconds_ago}}s 前</div>
          <div v-if="info.last_write_seconds_ago">📤 最近写入: {{info.last_write_seconds_ago}}s 前</div>
        </div>
      </div>
    </div>

    <!-- 异常变量列表 -->
    <div v-if="badTags.length" class="card" style="border-top:3px solid var(--color-error)">
      <div class="card-header"><span style="color:var(--color-error)">⚠</span> 质量异常变量 ({{badTags.length}})</div>
      <el-table :data="badTags" size="small" max-height="300" stripe border>
        <el-table-column prop="tag_id" label="ID" width="70"/>
        <el-table-column prop="tag_name" label="变量名" width="180"/>
        <el-table-column label="当前值" width="100"><template #default="{row}"><span style="font-weight:700">{{row.value}}</span></template></el-table-column>
        <el-table-column label="质量码" width="80"><template #default="{row}"><el-tag type="danger" size="small" effect="dark">{{row.qualityText}}</el-tag></template></el-table-column>
      </el-table>
    </div>

    <!-- 分组概览 -->
    <div class="card" style="border-top:3px solid var(--color-csv)">
      <div class="card-header"><span style="color:var(--color-csv)">📁</span> 分组概览</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">
        <template v-for="(v,k) in groupSummary" :key="k">
          <div style="background:var(--bg-page);border:1px solid var(--border-light);border-radius:6px;padding:8px 14px;min-width:100px">
            <div style="font-size:12px;color:var(--text-secondary)">{{k}}</div>
            <div style="font-size:18px;font-weight:700;color:var(--text-title)">{{v}}</div>
            <div style="font-size:11px;color:var(--text-disabled)">个变量</div>
          </div>
        </template>
      </div>
    </div>
  </div>`,
  data() {
    return {
      info: { mode: 'mock', tags: 0, history_entries: 0, last_read_seconds_ago: null, last_write_seconds_ago: null },
      goodCount: 0, badCount: 0, badTags: [], groupSummary: {},
      timer: null,
    };
  },
  computed: {
    goodRate() {
      const total = this.goodCount + this.badCount;
      return total > 0 ? Math.round((this.goodCount / total) * 100) : 100;
    },
    uptimeStr() {
      const s = this.info.uptime_seconds || 0;
      if (s < 60) return Math.round(s) + 's';
      if (s < 3600) return Math.round(s / 60) + 'm';
      if (s < 86400) return Math.round(s / 3600) + 'h';
      return Math.round(s / 86400) + 'd';
    },
  },
  created() {
    this.refresh();
    this.timer = setInterval(() => this.refresh(), 5000);
  },
  beforeUnmount() {
    if (this.timer) clearInterval(this.timer);
  },
  methods: {
    async refresh() {
      try {
        // 获取健康摘要
        const summary = await ApiClient.healthSummary();
        this.info = summary;
        this.goodCount = summary.goodQuality || 0;
        this.badCount = summary.badQuality || 0;
        this.badTags = summary.badTags || [];
        // 构建分组摘要
        const gs = {};
        this.S.tags.forEach(t => {
          const g = t.group || '未分组';
          gs[g] = (gs[g] || 0) + 1;
        });
        this.groupSummary = gs;
      } catch (e) {
        // 失败时用本地数据
        this.groupSummary = {};
        this.S.tags.forEach(t => {
          const g = t.group || '未分组';
          this.groupSummary[g] = (this.groupSummary[g] || 0) + 1;
        });
      }
    },
  },
};
