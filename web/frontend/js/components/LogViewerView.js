// ═══════════════════════════════════════════════════
const LogViewerView = {
  template: '<div>'
    + '<section class="hero" style="border-left-color:var(--color-log)"><div class="hero-left"><div class="hero-icon">📄</div><div><div class="hero-title">运行日志</div><div class="hero-desc">查看后端运行日志、按级别和关键字筛选</div></div></div><div class="hero-stats"><div class="hero-stat accent"><span class="hero-num">{{items.length}}</span><span class="hero-label">日志</span></div><div class="hero-stat"><span class="hero-num">{{lv||\'ALL\'}}</span><span class="hero-label">级别</span></div></div></section>'
    + '<div class="card" style="border-top:3px solid var(--color-log)"><div class="card-header"><span style="color:var(--color-log)">📄</span> 运行日志</div>'
    + '<div class="tbar"><div class="tbar-f">'
    + '<el-select v-model="lv" placeholder="级别" size="small" clearable style="width:120px" @change="load"><el-option label="INFO" value="INFO"/><el-option label="WARNING" value="WARNING"/><el-option label="ERROR" value="ERROR"/></el-select>'
    + '<el-input v-model="lk" placeholder="关键字" size="small" clearable style="width:220px" @clear="load" @keyup.enter="load"/>'
    + '</div><div class="tbar-a"><el-button size="small" @click="load">🔄 刷新</el-button><el-button size="small" type="danger" plain @click="clear">清空</el-button><el-button size="small" @click="exp">导出</el-button></div></div>'
    + '<el-table :data="items" size="small" max-height="500" stripe border>'
    + '<el-table-column label="时间" width="155"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.time}}</span></template></el-table-column>'
    + '<el-table-column label="级别" width="70"><template #default="{row}"><el-tag :type="lt(row.level)" size="small" effect="dark" style="border:none">{{row.level}}</el-tag></template></el-table-column>'
    + '<el-table-column prop="source" label="来源" width="75"/><el-table-column prop="message" label="消息" min-width="200"/>'
    + '</el-table></div></div>',
  data() { return { items: [], lv: '', lk: '' }; },
  mounted() { this.load(); },
  methods: { async load() { try { const r = await ApiClient.logs.get({ level: this.lv, keyword: this.lk, pageSize: 50 }); this.items = r.items || []; } catch (e) { } }, lt(l) { return { DEBUG: 'info', INFO: '', WARNING: 'warning', ERROR: 'danger', CRITICAL: 'danger' }[l] || ''; }, async clear() { try { await EMB.confirm('确认清空？', '确认', { type: 'error' }); await ApiClient.logs.clear(); this.items = []; } catch (e) { } }, exp() { window.open(ApiClient.logs.exportUrl()); } }
};
