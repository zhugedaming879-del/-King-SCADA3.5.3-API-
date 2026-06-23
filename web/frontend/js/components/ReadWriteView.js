// ═══════════════════════════════════════════════════
const ReadWriteView = {
  mixins: [useStore],
  template: /*html*/`<div>
    <section class="hero" style="border-left-color:var(--color-rw)">
      <div class="hero-left">
        <div class="hero-icon">✎</div>
        <div>
          <div class="hero-title">数据读写</div>
          <div class="hero-desc">批量读取、批量写入与单点读写操作，写入前保持确认保护</div>
        </div>
      </div>
      <div class="hero-stats">
        <div class="hero-stat"><span class="hero-num">{{filteredData.length}}</span><span class="hero-label">列表</span></div>
        <div class="hero-stat accent"><span class="hero-num">{{selIds.length}}</span><span class="hero-label">已选</span></div>
        <div class="hero-stat"><span class="hero-num" :style="{color:S.ro?'var(--color-error)':'var(--text-title)'}">{{S.ro?'RO':'RW'}}</span><span class="hero-label">模式</span></div>
      </div>
    </section>
    <!-- ═══════ 批量读写 ═══════ -->
    <div class="card" style="border-top:3px solid #7C3AED">
      <div class="card-header"><span style="color:#7C3AED">📝</span> 批量读写</div>

      <!-- 筛选条件 -->
      <div class="tbar" style="margin-bottom:10px">
        <div class="tbar-f">
          <el-input v-model="kw" placeholder="搜索ID/名称" size="small" clearable style="width:190px" @input="onFilterChange"/>
          <el-select v-model="bg" placeholder="分组" size="small" clearable style="width:140px" @change="onFilterChange">
            <el-option v-for="g in allGroups" :key="g" :label="g" :value="g"/>
          </el-select>
          <div style="display:flex;align-items:center;gap:6px">
            <el-input-number v-model="fid" :min="0" size="small" placeholder="起始ID" style="width:118px" @change="onFilterChange"/>
            <span class="text-muted">~</span>
            <el-input-number v-model="tid" :min="0" size="small" placeholder="结束ID" style="width:118px" @change="onFilterChange"/>
          </div>
        </div>
        <div class="tbar-a" style="font-size:11px;color:#6B7280">
          <span>列表共 <b>{{filteredData.length}}</b> 个 · 已选 <b>{{selIds.length}}</b> 个</span>
          <el-checkbox v-model="idCheckAll" @change="onCheckAll" :indeterminate="idCheckPartial" size="small">全选当前页</el-checkbox>
        </div>
      </div>

      <!-- 变量选择表格 -->
      <div style="margin-bottom:10px">
        <el-table :data="pageData" row-key="id" size="small" max-height="calc(100vh - 360px)" stripe border
          :row-class-name="idRowCls"
          @selection-change="onIdSelChange" @sort-change="onSortChange" ref="idTable"
          style="width:100%">
          <el-table-column type="selection" width="40" reserve-selection/>
          <el-table-column prop="id" label="ID" width="70" sortable="custom"/>
          <el-table-column prop="name" label="变量名" width="160" sortable="custom"/>
          <el-table-column prop="currentValue" label="当前值" width="90"/>
          <el-table-column label="类型" width="75">
            <template #default="{row}">
              <el-tag size="small" effect="dark" style="border:none;color:#fff" :color="dtC(row.dataType)">{{row.dataType}}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="unitStr" label="单位" width="75"/>
          <el-table-column label="下限" width="70"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.minValue||'-'}}</span></template></el-table-column>
          <el-table-column label="上限" width="70"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.maxValue||'-'}}</span></template></el-table-column>
          <el-table-column prop="group" label="分组" width="90"/>
          <el-table-column prop="descStr" label="描述" min-width="150">
            <template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.descStr}}</span></template>
          </el-table-column>
        </el-table>
        <div style="margin-top:8px;display:flex;align-items:center;gap:8px">
          <el-pagination v-model:current-page="pg" :page-size="ps" :total="filteredData.length" layout="prev,pager,next,total" background size="small" @current-change="onPageChange"/>
          <span class="text-muted">当前页 {{pageData.length}} 条</span>
        </div>
      </div>

      <!-- 操作栏 -->
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <el-input v-model="bval" placeholder="写入值（留空则仅读取）" size="small" style="width:200px"/>
        <el-button size="small" type="primary" @click="bRead" :loading="ld" :disabled="!canRead">📥 批量读取</el-button>
        <el-button size="small" type="danger" @click="preBWrite" :loading="ld" :disabled="!canWrite">📤 批量写入</el-button>
        <el-button size="small" @click="preview" :disabled="!canWrite||!bval">👁 预览</el-button>
        <el-tag v-if="!S.conn" size="small" type="info">未连接</el-tag>
        <el-tag v-if="S.ro" size="small" type="danger">只读模式</el-tag>
        <el-tag v-if="!S.tags.length" size="small" type="warning">无点表</el-tag>
      </div>

      <!-- 写入预览 -->
      <div v-if="pv.length" style="background:var(--alert-warning-bg);border:1px solid var(--alert-warning-border);border-radius:6px;padding:12px;margin-top:10px">
        <div style="font-weight:600;margin-bottom:6px;color:var(--alert-warning-text)">📋 待写入预览 ({{pv.length}} 条)</div>
        <el-table :data="pv" size="small" max-height="200" border>
          <el-table-column prop="tag_id" label="ID" width="65"/>
          <el-table-column prop="tag_name" label="变量名" width="140"/>
          <el-table-column prop="dataType" label="类型" width="65"/>
          <el-table-column prop="requestedValue" label="写入值" width="80"/>
          <el-table-column prop="minValue" label="下限" width="65"/>
          <el-table-column prop="maxValue" label="上限" width="65"/>
        </el-table>
        <div style="margin-top:6px"><el-button size="small" type="danger" @click="cBWrite">⚠ 确认批量写入</el-button></div>
      </div>
    </div>

    <!-- ═══════ 单个读写 ═══════ -->
    <div class="card" style="border-top:3px solid #0891B2">
      <div class="card-header">
        <span style="color:#0891B2">🔍</span> 单个读写
        <el-tag v-if="singleMeta" size="small" type="info" style="margin-left:8px">{{singleMeta.name||''}} {{singleMeta.dataType||''}}</el-tag>
        <span v-if="singleLimitText" style="font-size:11px;color:#DC2626;margin-left:8px">{{singleLimitText}}</span>
      </div>
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <el-select v-model="sn" placeholder="按变量名选择" size="small" filterable clearable style="width:240px" @change="onSName">
          <el-option v-for="t in S.tags" :key="t.id" :label="t.name" :value="t.name"/>
        </el-select>
        <el-input-number v-model="si" :min="0" size="small" placeholder="或输入ID" style="width:110px" @change="onSId"/>
        <el-input v-model="sv" placeholder="写入值" size="small" style="width:140px"/>
        <el-button size="small" type="primary" @click="sRead" :loading="ld" :disabled="!canRead">📥 读取</el-button>
        <el-button size="small" type="warning" @click="preSWrite" :loading="ld" :disabled="!canWrite">📤 写入</el-button>
      </div>
    </div>

    <!-- ═══════ 执行结果 ═══════ -->
    <div v-if="res.length" class="card" style="border-top:3px solid #16A34A">
      <div class="card-header"><span style="color:#16A34A">✅</span> 执行结果 (成功 {{ok}}/{{res.length}} | {{rtime}})</div>
      <el-table :data="res" size="small" max-height="400" stripe border :row-class-name="rCls">
        <el-table-column prop="tag_id" label="ID" width="70"/>
        <el-table-column prop="tag_name" label="变量名" width="160"/>
        <el-table-column prop="valueStr" label="值" width="90"/>
        <el-table-column label="状态" width="80">
          <template #default="{row}">
            <el-tag :type="row.status==='success'?'success':'danger'" size="small" effect="dark">
              {{row.status==='success'?'✅ 成功':'❌ '+(row.error||'')}}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="耗时" width="70"><template #default="{row}">{{row.elapsed_ms||0}}ms</template></el-table-column>
        <el-table-column prop="timestamp" label="时间" width="85"/>
      </el-table>
    </div>
    <history-view embedded/>
  </div>`,
  data() {
    return {
      bval: '', kw: '', fid: null, tid: null, bg: '', pg: 1, ps: 50,
      sn: '', si: null, sv: '', stag: null, slimit: '',
      ld: false, res: [], pv: [], rtime: '',
      currentValues: {},
      // 表格勾选
      idCheckAll: false, idCheckPartial: false,
      selIds: [], selRows: [],
      sortProp: 'id', sortOrder: 'ascending',
    };
  },
  computed: {
    ok() { return this.res.filter(r => r.status === 'success').length; },
    canRead() { return !!store.conn && !!store.tags.length && !this.ld; },
    canWrite() { return !!store.conn && !!store.tags.length && !store.ro && !this.ld; },
    singleMeta() {
      const id = this.si || (this.sn ? (store.tags.find(t => t.name === this.sn) || {}).id : null);
      return id ? (store.tags.find(t => t.id === id) || null) : null;
    },
    singleLimitText() {
      const t = this.singleMeta;
      return t ? '限: [' + (t.minValue||'-') + ', ' + (t.maxValue||'-') + '] 类型: ' + t.dataType + (t.unit ? ' 单位: ' + t.unit : '') : '';
    },
    // 合并 CSV 分组 + 自定义分组
    allGroups() { return store.allGroups; },
    // 全部 tag 基础数据
    allRows() {
      return store.tags.map(t => ({
          id: t.id, name: t.name, dataType: t.dataType || '',
          currentValue: Object.prototype.hasOwnProperty.call(this.currentValues, t.id) ? this.currentValues[t.id] : '-',
          unitStr: t.unit || '', group: t.group || '',
          minValue: t.minValue || '', maxValue: t.maxValue || '',
          descStr: t.description || '',
        }));
    },
    // 筛选排序后的全量数据，分页只影响渲染，不影响批量读写目标。
    filteredData() {
      let rows = [...this.allRows];
      if (this.kw) {
        const kw = this.kw.toLowerCase();
        rows = rows.filter(r => (r.name||'').toLowerCase().includes(kw) || String(r.id).includes(kw));
      }
      if (this.bg) {
        const customIds = new Set(store.customGroups[this.bg] || []);
        rows = rows.filter(r => r.group === this.bg || customIds.has(r.id));
      }
      if (this.fid != null) rows = rows.filter(r => Number(r.id) >= Number(this.fid));
      if (this.tid != null) rows = rows.filter(r => Number(r.id) <= Number(this.tid));
      return this.sortRows(rows);
    },
    pageData() {
      const start = (this.pg - 1) * this.ps;
      return this.filteredData.slice(start, start + this.ps);
    },
  },
  methods: {
    dtC,
    sortRows(rows) {
      const dir = this.sortOrder === 'descending' ? -1 : 1;
      const key = this.sortProp === 'name' ? 'name' : 'id';
      return [...rows].sort((a, b) => {
        if (key === 'id') return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
        return String(a.name || '').localeCompare(String(b.name || ''), 'zh-CN', { numeric: true }) * dir;
      });
    },
    onSortChange({ prop, order }) {
      this.sortProp = prop === 'name' ? 'name' : 'id';
      this.sortOrder = order || 'ascending';
      this.pg = 1;
      this.restoreSelection();
      this.loadCurrentValues();
    },
    onFilterChange() {
      this.pg = 1;
      this.restoreSelection();
      this.loadCurrentValues();
    },
    onPageChange() {
      this.restoreSelection();
      this.loadCurrentValues();
    },
    _mergeCurrentValues(results) {
      const next = { ...this.currentValues };
      (results || []).forEach(r => {
        if (r && r.tag_id !== undefined && r.status !== 'failed') next[r.tag_id] = r.valueStr !== undefined ? r.valueStr : String(r.value ?? '');
      });
      this.currentValues = next;
    },
    async loadCurrentValues() {
      if (!store.conn || !store.tags.length) {
        this.currentValues = {};
        return;
      }
      try {
        const ids = this.pageData.map(t => t.id);
        if (!ids.length) return;
        const r = await ApiClient.data.read({ tag_ids: ids });
        this._mergeCurrentValues(r.results || []);
      } catch (e) {
        this.currentValues = {};
      }
    },
    // ── 勾选逻辑 ──
    restoreSelection() {
      this.$nextTick(() => {
        if (!this.$refs.idTable) return;
        this.$refs.idTable.clearSelection();
        const ids = new Set(this.selIds);
        this.pageData.forEach(row => this.$refs.idTable.toggleRowSelection(row, ids.has(row.id)));
        this.updateSelectionState();
      });
    },
    updateSelectionState() {
      const pageIds = this.pageData.map(r => r.id);
      const selected = pageIds.filter(id => this.selIds.includes(id)).length;
      this.idCheckAll = selected === pageIds.length && pageIds.length > 0;
      this.idCheckPartial = selected > 0 && !this.idCheckAll;
    },
    onIdSelChange(rows) {
      const pageIds = new Set(this.pageData.map(r => r.id));
      const keep = this.selIds.filter(id => !pageIds.has(id));
      this.selIds = [...keep, ...rows.map(r => r.id)];
      this.selRows = this.allRows.filter(r => this.selIds.includes(r.id));
      this.updateSelectionState();
    },
    onCheckAll(v) {
      if (v) {
        this.pageData.forEach(row => this.$refs.idTable.toggleRowSelection(row, true));
      } else {
        this.$refs.idTable.clearSelection();
      }
    },
    idRowCls({ row }) {
      return this.selIds.includes(row.id) ? 'row-selected' : '';
    },

    // ── 连接校验 ──
    checkConn() {
      if (!store.conn) {
        EM.warning('当前连接状态异常，请检查');
        return false;
      }
      if (!store.tags.length) {
        EM.warning('当前没有变量点表，请先导入或加载点表');
        return false;
      }
      return true;
    },
    checkWriteReady() {
      if (!this.checkConn()) return false;
      if (store.ro) {
        EM.warning('服务器处于只读模式，禁止写入');
        return false;
      }
      return true;
    },
    // ── 获取目标 ID ──
    getIds() {
      // 有勾选时以勾选为准
      if (this.selIds.length) return [...this.selIds];
      // 无勾选时，返回当前筛选结果的全部变量，而不是当前页。
      return this.filteredData.map(r => r.id);
    },

    // ── 批量读写 ──
    async bRead() {
      if (!this.checkConn()) return;
      const ids = this.getIds();
      if (!ids.length) { EM.warning('请先勾选目标变量'); return; }
      this.ld = true; this.res = []; this.pv = []; this.rtime = '';
      try {
        const t0 = performance.now();
        const r = await ApiClient.rw.batchRead({ tag_ids: ids });
        this.res = r.results || [];
        this._mergeCurrentValues(this.res);
        this.rtime = (performance.now() - t0).toFixed(0) + 'ms';
        EM.success('读取完成: ' + r.success + '/' + r.total);
      } catch (e) { EM.error(e.message); } finally { this.ld = false; }
    },
    async preview() {
      if (!this.checkWriteReady()) return;
      const ids = this.getIds();
      if (!ids.length || !this.bval) { EM.warning('请勾选变量并填写写入值'); return; }
      try { const r = await ApiClient.rw.preview({ tag_ids: ids, value: this.bval }); this.pv = r.preview || []; } catch (e) { EM.error(e.message); }
    },
    preBWrite() {
      if (!this.checkWriteReady()) return;
      const ids = this.getIds();
      if (!ids.length || !this.bval) { EM.warning('请勾选变量并填写写入值'); return; }
      this.preview().then(() => {
        EMB.confirm('确认向 ' + ids.length + ' 个变量统一写入 <b>' + escHtml(this.bval) + '</b>？不可撤销！',
          '⚠ 批量写入确认',
          { confirmButtonText: '确认写入', cancelButtonText: '取消', type: 'error', dangerouslyUseHTMLString: true }
        ).then(() => this.cBWrite()).catch(() => {});
      });
    },
    async cBWrite() {
      const ids = this.getIds(); this.ld = true; this.res = []; this.pv = []; this.rtime = '';
      try {
        const t0 = performance.now();
        const r = await ApiClient.rw.bulkWrite({ tag_ids: ids, value: this.bval, confirm: true });
        this.res = r.results || [];
        this._mergeCurrentValues(this.res);
        this.rtime = (performance.now() - t0).toFixed(0) + 'ms';
        EM[this.ok === r.total ? 'success' : 'warning']('写入完成: ' + r.success + '/' + r.total);
      } catch (e) { EM.error(e.message); } finally { this.ld = false; }
    },

    // ── 单个读写 ──
    onSName(v) {
      if (v) { const t = store.tags.find(x => x.name === v); if (t) { this.si = t.id; this.stag = t; this.slimit = '限: [' + (t.minValue||'-') + ', ' + (t.maxValue||'-') + '] 类型: ' + t.dataType + (t.unit ? ' 单位: ' + t.unit : ''); } }
      else { this.stag = null; this.slimit = ''; }
    },
    onSId(v) {
      if (v) { const t = store.tags.find(x => x.id === v); if (t) { this.sn = t.name; this.stag = t; this.slimit = '限: [' + (t.minValue||'-') + ', ' + (t.maxValue||'-') + '] 类型: ' + t.dataType + (t.unit ? ' 单位: ' + t.unit : ''); } }
      else { this.stag = null; this.slimit = ''; }
    },
    async sRead() {
      if (!this.checkConn()) return;
      const id = this.si || (this.sn ? (store.tags.find(t => t.name === this.sn) || {}).id : null);
      if (!id) { EM.warning('请选择变量名或输入ID'); return; }
      this.ld = true; this.res = []; this.rtime = '';
      try { const t0 = performance.now(); const r = await ApiClient.rw.singleRead(id); this.res = [r]; this._mergeCurrentValues(this.res); this.rtime = (performance.now() - t0).toFixed(0) + 'ms'; EM.success(r.tag_name + ' = ' + r.value); } catch (e) { EM.error(e.message); } finally { this.ld = false; }
    },
    preSWrite() {
      if (!this.checkWriteReady()) return;
      if (!this.sv) { EM.warning('请填写写入值'); return; }
      const id = this.si || (this.sn ? (store.tags.find(t => t.name === this.sn) || {}).id : null);
      if (!id) { EM.warning('请选择变量名或输入ID'); return; }
      const t = store.tags.find(x => x.id === id); const name = t ? t.name : 'ID=' + id;
      EMB.confirm('确认向 <b>' + escHtml(name) + '</b> 写入 <b>' + escHtml(this.sv) + '</b>？', '⚠ 写入确认',
        { confirmButtonText: '确认写入', cancelButtonText: '取消', type: 'warning', dangerouslyUseHTMLString: true }
      ).then(() => this.cSWrite()).catch(() => {});
    },
    async cSWrite() {
      const id = this.si || (this.sn ? (store.tags.find(t => t.name === this.sn) || {}).id : null);
      if (!id) return; this.ld = true; this.res = []; this.rtime = '';
      try { const t0 = performance.now(); const r = await ApiClient.rw.singleWrite({ tag_id: id, value: this.sv, confirm: true }); this.res = [r]; this._mergeCurrentValues(this.res); this.rtime = (performance.now() - t0).toFixed(0) + 'ms'; EM.success('写入成功: ' + (r.value || this.sv)); } catch (e) { EM.error(e.message); } finally { this.ld = false; }
    },
    rCls({ row }) { return row.status !== 'success' ? 'row-error' : ''; }
  },
  created() {
    store.load().then(() => this.loadCurrentValues()).catch(() => {});
  },
  mounted() {
    this.$nextTick(() => { if (this.$refs.idTable) this.$refs.idTable.clearSelection(); });
  }
};
