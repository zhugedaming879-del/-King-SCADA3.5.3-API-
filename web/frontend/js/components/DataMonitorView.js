// ═══════════════════════════════════════════════════
const DataMonitorView = {
  mixins: [useStore],
  template: /*html*/`<div>
    <section class="hero" style="border-left-color:var(--color-data)">
      <div class="hero-left">
        <div class="hero-icon">📊</div>
        <div>
          <div class="hero-title">实时数据监控</div>
          <div class="hero-desc">变量实时值监控面板，列表可调整列宽，卡片适合快速巡检</div>
        </div>
      </div>
      <div class="hero-stats">
        <div class="hero-stat"><span class="hero-num">{{total}}</span><span class="hero-label">变量</span></div>
        <div class="hero-stat"><span class="hero-num" style="color:var(--color-error)">{{badCount}}</span><span class="hero-label">异常</span></div>
        <div class="hero-stat accent"><span class="hero-num">{{auto==='on'?iv+'s':'手动'}}</span><span class="hero-label">刷新</span></div>
      </div>
    </section>

    <div class="tbar">
      <div class="tbar-f">
        <el-input v-model="kw" placeholder="搜索ID/名称" size="small" clearable style="width:190px" @input="onFilterChange" @keyup.enter="load"/>
        <el-select v-model="grp" placeholder="分组" size="small" clearable style="width:140px" @change="onFilterChange"><el-option v-for="g in S.allGroups" :key="g" :label="g" :value="g"/></el-select>
        <div style="display:flex;align-items:center;gap:6px">
          <el-input-number v-model="fid" :min="0" size="small" placeholder="起始ID" style="width:118px" @change="onFilterChange"/>
          <span class="text-muted">~</span>
          <el-input-number v-model="tid" :min="0" size="small" placeholder="结束ID" style="width:118px" @change="onFilterChange"/>
        </div>
        <div class="sep"></div>
        <el-radio-group v-model="layoutMode" size="small">
          <el-radio-button label="list">☰ 列表</el-radio-button>
          <el-radio-button label="card">▦ 卡片</el-radio-button>
        </el-radio-group>
      </div>
      <div class="tbar-a">
        <el-radio-group v-model="auto" size="small" @change="onAuto" :disabled="!S.conn">
          <el-radio-button label="off">手动</el-radio-button>
          <el-radio-button label="on">自动</el-radio-button>
        </el-radio-group>
        <el-input-number v-model="iv" :min="1" :max="60" size="small" style="width:76px" @change="rAuto"/>
        <el-button size="small" type="primary" @click="load" :loading="ld" :disabled="!S.conn">刷新</el-button>
        <el-button size="small" @click="exportCSV">导出</el-button>
        <span class="text-xs">{{last?'最后 '+last:'未刷新'}}</span>
      </div>
    </div>

    <div v-if="layoutMode==='card'" class="viz-grid" v-loading="ld">
      <div v-for="row in items" :key="row.tag_id" class="viz-card" :class="{'alarm-card': row.quality && row.quality !== 192}">
        <div class="vc-top">
          <span class="vc-name">{{row.tag_name}}</span>
          <span class="vc-dot" :class="cardStatus(row)"></span>
        </div>
        <div class="vc-value" :class="{'alarm-val': row.quality && row.quality !== 192}">
          {{row.value}}<span class="vc-unit">{{tagMeta(row).unit||''}}</span>
        </div>
        <div class="vc-bar"><div class="fill" :style="{width: barPct(row)+'%', background: row.quality && row.quality !== 192 ? 'var(--color-error)' : dtC(row.dataType)}"></div></div>
        <div class="vc-meta">
          <span>{{tagMeta(row).group||'未分组'}}</span>
          <span class="vc-range">{{limTag(row).minValue||'-'}} ~ {{limTag(row).maxValue||'-'}}</span>
        </div>
        <div class="vc-meta">
          <span>{{tagMeta(row).description||'-'}}</span>
          <span>{{row.timestamp||'-'}}</span>
        </div>
      </div>
    </div>

    <div v-else class="card" style="padding:0;overflow:hidden">
      <el-table ref="monitorTable" class="data-monitor-table fill-grid-table" :data="items" row-key="tag_id" size="small" max-height="calc(100vh - 330px)" stripe border :fit="true" v-loading="ld" :row-class-name="rCls" @sort-change="onSortChange" style="width:100%">
        <el-table-column prop="tag_id" label="ID" width="70" sortable="custom"/>
        <el-table-column prop="tag_name" label="变量名" width="170" sortable="custom"/>
        <el-table-column label="当前值" width="110"><template #default="{row}"><span class="mono" style="font-weight:800;font-size:14px;color:var(--text-title)">{{row.value}}</span></template></el-table-column>
        <el-table-column label="类型" width="80"><template #default="{row}"><el-tag size="small" effect="dark" style="border:none;color:#fff" :color="dtC(row.dataType)">{{row.dataType}}</el-tag></template></el-table-column>
        <el-table-column label="单位" width="80"><template #default="{row}"><span class="text-muted">{{tagMeta(row).unit||'-'}}</span></template></el-table-column>
        <el-table-column label="下限" width="80"><template #default="{row}"><span class="mono text-muted">{{limTag(row).minValue||'-'}}</span></template></el-table-column>
        <el-table-column label="上限" width="80"><template #default="{row}"><span class="mono text-muted">{{limTag(row).maxValue||'-'}}</span></template></el-table-column>
        <el-table-column label="分组" width="100"><template #default="{row}"><span class="text-muted">{{tagMeta(row).group||'-'}}</span></template></el-table-column>
        <el-table-column label="描述" min-width="170"><template #default="{row}"><span class="text-muted">{{tagMeta(row).description||'-'}}</span></template></el-table-column>
        <el-table-column label="质量码" width="90"><template #default="{row}"><el-tag :type="row.quality===192?'success':'danger'" size="small" effect="dark" style="border:none">{{uqT(row.quality)}}</el-tag></template></el-table-column>
        <el-table-column label="更新时间" width="105"><template #default="{row}"><span class="mono text-muted">{{row.timestamp||'-'}}</span></template></el-table-column>
        <el-table-column min-width="1" :resizable="false" class-name="table-fill-column"/>
      </el-table>
    </div>

    <div style="margin-top:8px;display:flex;align-items:center">
      <el-pagination v-model:current-page="pg" :page-size="ps" :total="total" layout="prev,pager,next,total" background size="small" @current-change="load"/>
      <span style="margin-left:auto" class="text-muted">当前页 {{items.length}} 条</span>
    </div>
  </div>`,
  data() {
    return {
      items: [], kw: '', grp: '', fid: null, tid: null, pg: 1, ps: 25, total: 0, ld: false,
      auto: 'off', iv: 3, tmr: null, last: '', sel: [], layoutMode: 'list',
      sortProp: 'id', sortOrder: 'ascending',
    };
  },
  computed: {
    badCount() { return this.items.filter(x => x.quality && x.quality !== 192).length; },
    tagMetaById() {
      const m = {};
      store.tags.forEach(t => { m[t.id] = t; });
      return m;
    },
    filteredTags() {
      let tagItems = [...store.tags];
      if (this.kw) {
        const kw = this.kw.toLowerCase();
        tagItems = tagItems.filter(t => (t.name||'').toLowerCase().includes(kw) || String(t.id).includes(kw));
      }
      if (this.grp) {
        const customIds = new Set(store.customGroups[this.grp] || []);
        tagItems = tagItems.filter(t => t.group === this.grp || customIds.has(t.id));
      }
      if (this.fid != null) tagItems = tagItems.filter(t => Number(t.id) >= Number(this.fid));
      if (this.tid != null) tagItems = tagItems.filter(t => Number(t.id) <= Number(this.tid));
      return this.sortTags(tagItems);
    },
    pageTags() {
      const start = (this.pg - 1) * this.ps;
      return this.filteredTags.slice(start, start + this.ps);
    },
  },
  watch: {
    items() { this.layoutTable(); },
    layoutMode() { this.layoutTable(); },
  },
  created() { store.load(); },
  mounted() {
    this._onResize = () => this.layoutTable();
    window.addEventListener('resize', this._onResize);
    this.load();
  },
  beforeUnmount() {
    if (this.tmr) clearInterval(this.tmr);
    if (this._onResize) window.removeEventListener('resize', this._onResize);
  },
  methods: {
    dtC, uqT,
    layoutTable() {
      this.$nextTick(() => {
        if (this.$refs.monitorTable) this.$refs.monitorTable.doLayout();
      });
    },
    sortTags(rows) {
      const dir = this.sortOrder === 'descending' ? -1 : 1;
      const key = this.sortProp === 'name' || this.sortProp === 'tag_name' ? 'name' : 'id';
      return [...rows].sort((a, b) => {
        if (key === 'id') return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
        return String(a.name || '').localeCompare(String(b.name || ''), 'zh-CN', { numeric: true }) * dir;
      });
    },
    onSortChange({ prop, order }) {
      this.sortProp = prop === 'tag_name' ? 'name' : 'id';
      this.sortOrder = order || 'ascending';
      this.pg = 1;
      this.load();
    },
    onFilterChange() {
      this.pg = 1;
      this.load();
    },
    limTag(row) { return this.tagMetaById[row.tag_id] || {}; },
    tagMeta(row) { return this.tagMetaById[row.tag_id] || {}; },
    cardStatus(row) {
      if (!store.conn) return 'offline';
      if (row.quality && row.quality !== 192) return 'alarming';
      return 'normal';
    },
    barPct(row) {
      const t = this.limTag(row);
      const min = parseFloat(t.minValue);
      const max = parseFloat(t.maxValue);
      const val = parseFloat(row.value);
      if (!Number.isFinite(min) || !Number.isFinite(max) || !Number.isFinite(val) || max === min) return 0;
      return Math.max(0, Math.min(100, ((val - min) / (max - min)) * 100)).toFixed(0);
    },
    async load() {
      this.ld = true;
      try {
        this.total = this.filteredTags.length;
        let tagItems = this.pageTags;

        if (!tagItems.length) { this.items = []; this.ld = false; return; }

        if (store.conn) {
          const ids = tagItems.map(t => t.id);
          const r2 = await ApiClient.data.read({ tag_ids: ids });
          this.items = (r2.results || []).map(v => {
            const t = tagItems.find(x => x.id === v.tag_id) || {};
            return { ...v, _unit: t.unit || '', _desc: t.description || '' };
          });
        } else {
          this.items = tagItems.map(t => ({
            tag_id: t.id, tag_name: t.name,
            value: t.defaultValue || '-', dataType: t.dataType || '',
            quality: 0, qualityText: 'N/A',
            timestamp: '-', status: 'pending',
            _unit: t.unit || '', _desc: t.description || '',
          }));
        }
        this.last = now();
      } catch (e) { EM.error('加载失败: ' + e.message); } finally { this.ld = false; }
    },
    rCls({ row }) { return (row.quality && row.quality !== 192) ? 'row-error' : ''; },
    onSel(s) { this.sel = s; },
    onAuto(v) { if (this.tmr) clearInterval(this.tmr); if (v === 'on') { if (!store.conn) { this.auto = 'off'; EM.warning('未连接，无法自动刷新'); return; } this.tmr = setInterval(() => this.quickRefresh(), this.iv * 1000); } },
    rAuto() { if (this.tmr) clearInterval(this.tmr); if (this.auto === 'on') { if (!store.conn) { this.auto = 'off'; EM.warning('未连接，无法自动刷新'); return; } this.tmr = setInterval(() => this.quickRefresh(), this.iv * 1000); } },
    async quickRefresh() {
      if (!store.conn) { this.auto = 'off'; if (this.tmr) clearInterval(this.tmr); return; }
      try {
        const ids = this.items.map(x => x.tag_id); if (!ids.length) return;
        const r = await ApiClient.data.read({ tag_ids: ids });
        const m = {}; (r.results || []).forEach(v => { m[v.tag_id] = v; });
        for (const x of this.items) { const v = m[x.tag_id]; if (v) { x.value = v.value; x.quality = v.quality; x.timestamp = v.timestamp; } }
      } catch (e) { }
    },
    exportCSV() {
      const h = 'id,name,dataType,description,defaultValue,unit,group,minValue,maxValue,currentValue,timestamp\n';
      const rows = store.tags.map(t => {
        const v = this.items.find(x => x.tag_id === t.id);
        return [
          t.id, t.name, t.dataType||'', t.description||'', t.defaultValue||'',
          t.unit||'', t.group||'', t.minValue||'', t.maxValue||'',
          v ? v.value : '', v ? v.timestamp : ''
        ].join(',');
      }).join('\n');
      bl(new Blob(['﻿' + h + rows], { type: 'text/csv' }), 'scada_data_export.csv');
    }
  }
};
