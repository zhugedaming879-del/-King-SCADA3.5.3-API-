// ═══════════════════════════════════════════════════
//  2. DataManageView — 数据管理（原 CSV 导入）
// ═══════════════════════════════════════════════════
const DataManageView = {
  mixins: [useStore],
  template: /*html*/`<div>
    <section class="hero" style="border-left-color:var(--color-csv)">
      <div class="hero-left">
        <div class="hero-icon">📂</div>
        <div>
          <div class="hero-title">数据后台</div>
          <div class="hero-desc">维护变量定义、数据类型、单位、上下限、分组与 CSV 导入导出</div>
        </div>
      </div>
      <div class="hero-stats">
        <div class="hero-stat accent"><span class="hero-num">{{S.tags.length}}</span><span class="hero-label">变量</span></div>
        <div class="hero-stat"><span class="hero-num">{{S.allGroups.length}}</span><span class="hero-label">分组</span></div>
        <div class="hero-stat"><span class="hero-num">{{selIds.length}}</span><span class="hero-label">已选</span></div>
      </div>
    </section>
    <!-- 变量总览 -->
    <div class="card" style="border-top:3px solid var(--color-csv)">
      <div class="card-header">
        <span style="color:#0891B2">🗄️</span> 数据后台
        <span style="font-size:12px;color:#6B7280;font-weight:400;margin-left:8px">共 {{S.tags.length}} 个变量</span>
      </div>

      <!-- 工具栏 -->
      <div class="tbar">
        <div class="tbar-f">
        <el-input v-model="kw" placeholder="搜索ID/名称" size="small" clearable style="width:180px" @input="onFilterChange"/>
        <el-select v-model="dt" placeholder="类型" size="small" clearable style="width:100px" @change="onFilterChange"><el-option v-for="t in S.types" :key="t" :label="t" :value="t"/></el-select>
        <el-select v-model="grp" placeholder="分组" size="small" clearable style="width:120px" @change="onFilterChange"><el-option label="无" value="__NONE__"/><el-option v-for="g in S.allGroups" :key="g" :label="g" :value="g"/></el-select>
        </div>
        <div class="tbar-a">
        <el-button size="small" type="primary" @click="showImport" style="background:#0891B2;border-color:#0891B2">📥 文件导入</el-button>
        <el-button size="small" type="success" @click="showAddDialog">➕ 手动添加</el-button>
        <el-button size="small" @click="showGroupDlg">📁 新建分组</el-button>
        <el-button size="small" @click="tpl">📥 模板</el-button>
        <div class="sep"></div>
        <el-button size="small" @click="exportCSV">📥 数据导出</el-button>
        <span style="font-size:12px;color:#6B7280">选中 {{selIds.length}} 个</span>
        </div>
      </div>

      <!-- 分页切换 -->
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
        <el-checkbox v-model="showAll" size="small">显示全部</el-checkbox>
        <span v-if="!showAll" style="font-size:12px;color:#6B7280">每页 {{pageSize}} 条</span>
        <el-select v-if="!showAll" v-model="pageSize" size="small" style="width:86px" @change="onPageSizeChange">
          <el-option :value="25" label="25 条"/><el-option :value="50" label="50 条"/><el-option :value="100" label="100 条"/>
        </el-select>
      </div>

      <!-- 变量表格 -->
      <el-table class="data-manage-table fill-grid-table" :data="pageData" row-key="id" size="small" max-height="calc(100vh - 250px)" stripe border :fit="true" style="width:100%"
        @selection-change="onSelChange" @sort-change="onSortChange" ref="dmTable">
        <el-table-column type="selection" width="38" reserve-selection/>
        <el-table-column prop="id" label="ID" width="70" sortable="custom"/>
        <el-table-column prop="name" label="变量名" width="160" sortable="custom"/>
        <el-table-column label="当前值" width="90"><template #default>-</template></el-table-column>
        <el-table-column label="类型" width="75">
          <template #default="{row}"><el-tag size="small" effect="dark" style="border:none;color:#fff" :color="dtC(row.dataType||'')">{{row.dataType||'-'}}</el-tag></template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="75">
          <template #default="{row}"><el-select :model-value="row.unit||''" size="small" style="width:68px" filterable allow-create @change="v=>onCellChange(row,'unit',v)"><el-option v-for="u in uList" :key="u" :label="u||'(空)'" :value="u"/></el-select></template>
        </el-table-column>
        <el-table-column label="下限" width="70"><template #default="{row}"><el-input v-model="row.minValue" size="small" placeholder="0" style="width:62px" @change="v=>onCellChange(row,'minValue',v)"/></template></el-table-column>
        <el-table-column label="上限" width="70"><template #default="{row}"><el-input v-model="row.maxValue" size="small" placeholder="100" style="width:62px" @change="v=>onCellChange(row,'maxValue',v)"/></template></el-table-column>
        <el-table-column label="分组" width="90">
          <template #default="{row}"><el-select :model-value="row.group||''" size="small" style="width:82px" filterable allow-create @change="v=>onCellChange(row,'group',v)"><el-option label="无" value=""/><el-option v-for="g in S.allGroups" :key="g" :label="g" :value="g"/></el-select></template>
        </el-table-column>
        <el-table-column label="描述" min-width="150">
          <template #default="{row}"><el-input v-model="row.description" size="small" placeholder="输入描述..." @change="v=>onCellChange(row,'description',v)"/></template>
        </el-table-column>
        <el-table-column label="操作" width="115" :resizable="false">
          <template #default="{row}">
            <div style="display:flex;gap:6px">
              <el-button size="small" type="primary" @click="editRow(row)" style="padding:2px 10px;font-size:12px">编辑</el-button>
              <el-button size="small" type="danger" @click="deleteRow(row)" style="padding:2px 10px;font-size:12px">删除</el-button>
            </div>
          </template>
        </el-table-column>
        <el-table-column min-width="1" :resizable="false" class-name="table-fill-column"/>
      </el-table>

      <!-- 底部：全选 + 批量操作 + 分页 -->
      <div style="margin-top:8px;display:flex;align-items:center;gap:8px">
        <el-checkbox v-model="checkAll" @change="onCheckAll" :indeterminate="checkPartial" size="small">全选当前页</el-checkbox>
        <el-button size="small" type="primary" :disabled="!selIds.length" @click="batchEdit">批量编辑 ({{selIds.length}})</el-button>
        <el-button size="small" type="danger" plain :disabled="!selIds.length" @click="batchDelete">批量删除 ({{selIds.length}})</el-button>
        <div style="flex:1"/>
        <el-pagination v-if="!showAll" v-model:current-page="page" :page-size="pageSize" :total="filteredData.length"
          layout="prev,pager,next,total" background size="small" @current-change="onPageChange"/>
        <span v-if="showAll" style="font-size:12px;color:#6B7280">显示全部 {{filteredData.length}} 条</span>
      </div>

      <div v-if="!S.tags.length" style="text-align:center;padding:40px;color:#9CA3AF">
        暂无变量，请通过「文件导入」或「手动添加」添加变量
      </div>
    </div>

    <!-- CSV 导入弹窗 -->
    <el-dialog v-model="impDlg" title="📥 文件导入" width="750px" @closed="file=null;result=null">
      <div style="border:2px dashed var(--brand-primary);background:rgba(8,145,178,.06);border-radius:8px;padding:28px;text-align:center;cursor:pointer;margin-bottom:12px"
        @click="$refs.fin.click()" @drop.prevent="onDrop" @dragover.prevent @dragenter="dgh=true" @dragleave="dgh=false"
        :style="{background:dgh?'rgba(26,159,255,.12)':'rgba(8,145,178,.06)',borderColor:dgh?'var(--color-info)':'var(--brand-primary)'}">
        <div style="font-size:36px;margin-bottom:6px">📁</div>
        <div style="font-size:14px;color:var(--text-title);font-weight:700">点击选择或拖拽 CSV 文件到这里</div>
        <div style="font-size:12px;color:var(--brand-primary);margin-top:4px">支持 KingSCADA 导出 & 用户友好 CSV 格式</div>
        <input ref="fin" type="file" accept=".csv" @change="onFile" style="display:none"/>
      </div>
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px">
        <span style="font-size:12px;color:#6B7280">{{file?file.name:'未选择文件'}}</span>
      </div>

      <!-- 冲突预览 -->
      <div v-if="conflicts.length" style="background:var(--alert-warning-bg);border:1px solid var(--alert-warning-border);border-radius:6px;padding:12px;margin-bottom:10px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
          <div style="font-weight:600;color:var(--alert-warning-text)">⚠ 发现 {{conflicts.length}} 个变量冲突</div>
          <div style="display:flex;align-items:center;gap:10px">
            <el-checkbox v-model="confCheckAll" @change="onConfCheckAll" size="small">全选</el-checkbox>
            <el-select v-model="confAction" size="small" style="width:100px" @change="onConfBatch">
              <el-option label="全部跳过" value="skip"/><el-option label="全部覆盖" value="overwrite"/>
            </el-select>
            <el-button size="small" @click="applyConfBatch">应用</el-button>
          </div>
        </div>
        <el-table :data="conflicts" size="small" max-height="300" border ref="confTab" @selection-change="onConSel">
          <el-table-column type="selection" width="35"/>
          <el-table-column label="新ID" width="65"><template #default="{row}">{{row.newTag.id}}</template></el-table-column>
          <el-table-column label="新名称" width="120"><template #default="{row}">{{row.newTag.name}}</template></el-table-column>
          <el-table-column label="类型" width="60"><template #default="{row}">{{row.newTag.dataType||''}}</template></el-table-column>
          <el-table-column label="冲突" width="130"><template #default="{row}"><span style="color:#DC2626;font-size:12px">{{row.reason}}</span></template></el-table-column>
          <el-table-column label="现有变量" width="140"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.existing.name||'?'}} (ID={{row.existing.id||'?'}})</span></template></el-table-column>
          <el-table-column label="操作" width="160">
            <template #default="{row}">
              <el-radio-group v-model="row.action" size="small">
                <el-radio label="skip">跳过</el-radio>
                <el-radio label="overwrite">覆盖</el-radio>
              </el-radio-group>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <template #footer>
        <el-button @click="impDlg=false">取消</el-button>
        <el-button type="primary" :disabled="!file" @click="doImport" :loading="ing" style="background:#0891B2;border-color:#0891B2">
          开始导入 ({{newTags.length}} 个变量{{ conflicts.length ? ', '+conflicts.length+' 冲突' : '' }})
        </el-button>
      </template>
    </el-dialog>

    <!-- 手动添加弹窗 -->
    <el-dialog v-model="addDlg" :title="'➕ '+(editingId?'编辑变量':'手动添加变量')" width="540px" draggable>
      <el-form label-width="80px" size="small">
        <el-form-item label="变量名" required><el-input v-model="af.name" placeholder="输入 SCADA 变量名"/></el-form-item>
        <el-form-item label="TagID"><el-input-number v-model="af.id" :min="1" :max="999999" style="width:100%"/></el-form-item>
        <el-row :gutter="10">
          <el-col :span="12"><el-form-item label="数据类型"><el-select v-model="af.dataType" style="width:100%" @change="onAddTypeChange"><el-option v-for="dt in DTYPES" :key="dt" :label="dt" :value="dt"/></el-select></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="单位"><el-select v-model="af.unit" filterable allow-create style="width:100%"><el-option v-for="u in ULIST" :key="u" :label="u||'(空)'" :value="u"/></el-select></el-form-item></el-col>
        </el-row>
        <el-row :gutter="10">
          <el-col :span="12"><el-form-item label="下限"><el-input v-model="af.minValue" placeholder="如 0"/></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="上限"><el-input v-model="af.maxValue" placeholder="如 100"/></el-form-item></el-col>
        </el-row>
        <el-form-item label="分组"><el-select v-model="af.group" filterable allow-create style="width:100%"><el-option label="无" value=""/><el-option v-for="g in S.allGroups" :key="g" :label="g" :value="g"/></el-select></el-form-item>
        <el-form-item label="默认值"><el-input v-model="af.defaultValue" placeholder="默认值"/></el-form-item>
        <el-form-item label="描述"><el-input v-model="af.description" placeholder="变量描述"/></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addDlg=false">取消</el-button>
        <el-button type="primary" @click="doAdd" :disabled="!af.name.trim()||!af.id">{{editingId?'保存修改':'确认添加'}}</el-button>
      </template>
    </el-dialog>

    <!-- 导入结果 -->
    <el-dialog v-model="resDlg" title="📊 导入结果" width="460px">
      <div style="display:flex;gap:12px;margin-bottom:12px">
        <div style="flex:1;background:var(--alert-info-bg);border-radius:6px;padding:14px;text-align:center;border-left:4px solid var(--color-info)"><div style="font-size:26px;font-weight:700;color:var(--color-info)">{{result_show.total||0}}</div><div style="font-size:12px;color:var(--text-secondary)">总数</div></div>
        <div style="flex:1;background:var(--alert-success-bg);border-radius:6px;padding:14px;text-align:center;border-left:4px solid var(--color-success)"><div style="font-size:26px;font-weight:700;color:var(--color-success)">{{result_show.added||0}}</div><div style="font-size:12px;color:var(--text-secondary)">新增</div></div>
        <div style="flex:1;background:var(--alert-error-bg);border-radius:6px;padding:14px;text-align:center;border-left:4px solid var(--color-error)"><div style="font-size:26px;font-weight:700;color:var(--color-error)">{{result_show.skipped||0}}</div><div style="font-size:12px;color:var(--text-secondary)">跳过</div></div>
      </div>
      <template #footer><el-button type="primary" @click="resDlg=false">确定</el-button></template>
    </el-dialog>

    <!-- 新建分组弹窗 -->
    <el-dialog v-model="gDlg" title="📁 新建自定义分组" width="600px">
      <el-input v-model="gName" placeholder="输入分组名称" size="small" style="margin-bottom:10px"/>
      <div style="font-size:12px;color:#6B7280;margin-bottom:6px">勾选要加入该分组的变量 (已选 {{gSel.length}} 个)</div>
      <el-table :data="S.tags" size="small" max-height="350" border @selection-change="onGSel">
        <el-table-column type="selection" width="35"/><el-table-column prop="id" label="ID" width="70"/>
        <el-table-column prop="name" label="变量名" width="180"/><el-table-column prop="dataType" label="类型" width="70"/>
        <el-table-column prop="group" label="原分组" width="100"/>
      </el-table>
      <template #footer><el-button @click="gDlg=false">取消</el-button><el-button type="primary" @click="createGroup" :disabled="!gName.trim()">创建分组</el-button></template>
    </el-dialog>

    <!-- 批量编辑弹窗 -->
    <el-dialog v-model="showBatchEditDlg" title="✏️ 批量编辑" width="420px" :close-on-click-modal="false" :close-on-press-escape="false" :show-close="true">
      <el-form size="small" label-width="80px">
        <el-form-item label="修改字段"><el-select v-model="batchEditField" style="width:100%" @change="batchEditValue=''"><el-option label="分组" value="group"/><el-option label="单位" value="unit"/><el-option label="描述" value="description"/><el-option label="下限" value="minValue"/><el-option label="上限" value="maxValue"/></el-select></el-form-item>
        <el-form-item label="新值">
          <el-select v-if="batchEditField==='group'" v-model="batchEditValue" filterable allow-create style="width:100%" placeholder="选择或输入分组"><el-option label="无" value=""/><el-option v-for="g in S.allGroups" :key="g" :label="g" :value="g"/></el-select>
          <el-select v-else-if="batchEditField==='unit'" v-model="batchEditValue" filterable allow-create clearable style="width:100%" placeholder="选择或输入单位"><el-option v-for="u in ULIST" :key="u" :label="u||'(空)'" :value="u"/></el-select>
          <el-input v-else v-model="batchEditValue" placeholder="输入新的值"/>
        </el-form-item>
      </el-form>
      <template #footer><el-button type="primary" @click="applyBatchEdit">确认修改 ({{selIds.length}} 个变量)</el-button></template>
    </el-dialog>
  </div>`,
  data() {
    return {
      file: null, ing: false, dgh: false, kw: '', dt: '', grp: '',
      impDlg: false, resDlg: false, result_show: { total: 0, added: 0, skipped: 0 },
      newTags: [], conflicts: [], conSelected: [], confCheckAll: false, confAction: 'skip',
      addDlg: false, editingId: null,
      af: { id: null, name: '', dataType: 'DOUBLE', unit: '', minValue: '', maxValue: '', group: '', description: '', defaultValue: '' },
      afPrevDataType: 'DOUBLE',
      // 表格分页勾选
      showAll: false, page: 1, pageSize: 50,
      checkAll: false, checkPartial: false, selIds: [], selRows: [],
      sortProp: 'id', sortOrder: 'ascending',
      // 新建分组
      gDlg: false, gName: '', gSel: [],
      // 批量编辑
      showBatchEditDlg: false, batchEditField: 'group', batchEditValue: '',
    };
  },
  computed: {
    DTYPES() { return ['DOUBLE','FLOAT','INT32','INT64','INT8','INT16','UINT8','UINT16','UINT32','UINT64','DISC','BOOL','STRING','WSTRING']; },
    ULIST() { return UNITS; },
    uList() { return UNITS; },
    filteredData() {
      let tags = [...store.tags];
      if (this.kw) { const k = this.kw.toLowerCase(); tags = tags.filter(t => (t.name||'').toLowerCase().includes(k) || String(t.id).includes(k)); }
      if (this.dt) tags = tags.filter(t => (t.dataType||'').toUpperCase() === this.dt.toUpperCase());
      if (this.grp === '__NONE__') tags = tags.filter(t => !t.group);
      else if (this.grp) tags = tags.filter(t => t.group === this.grp);
      return this.sortRows(tags, this.sortProp, this.sortOrder);
    },
    pageData() {
      if (this.showAll) return this.filteredData;
      const s = (this.page - 1) * this.pageSize;
      return this.filteredData.slice(s, s + this.pageSize);
    },
  },
  watch: {
    pageData() { this.layoutTable(); },
    showAll() { this.layoutTable(); },
    pageSize() { this.layoutTable(); },
  },
  mounted() {
    this._onResize = () => this.layoutTable();
    window.addEventListener('resize', this._onResize);
    this.layoutTable();
  },
  beforeUnmount() {
    if (this._onResize) window.removeEventListener('resize', this._onResize);
  },
  methods: {
    dtC,
    layoutTable() {
      this.$nextTick(() => {
        if (this.$refs.dmTable) this.$refs.dmTable.doLayout();
      });
    },
    sortRows(rows, prop, order) {
      const dir = order === 'descending' ? -1 : 1;
      const key = prop === 'name' ? 'name' : 'id';
      return [...rows].sort((a, b) => {
        if (key === 'id') return ((Number(a.id) || 0) - (Number(b.id) || 0)) * dir;
        return String(a.name || '').localeCompare(String(b.name || ''), 'zh-CN', { numeric: true }) * dir;
      });
    },
    onSortChange({ prop, order }) {
      this.sortProp = prop === 'name' ? 'name' : 'id';
      this.sortOrder = order || 'ascending';
      this.page = 1;
      this.restoreSelection();
    },
    onFilterChange() {
      this.page = 1;
      this.restoreSelection();
    },
    onPageChange() { this.restoreSelection(); },
    onPageSizeChange() { this.page = 1; this.restoreSelection(); },
    restoreSelection() {
      this.$nextTick(() => {
        if (!this.$refs.dmTable) return;
        this.$refs.dmTable.clearSelection();
        const ids = new Set(this.selIds);
        this.pageData.forEach(r => this.$refs.dmTable.toggleRowSelection(r, ids.has(r.id)));
        this.updateSelectionState();
      });
    },
    updateSelectionState() {
      const pageIds = this.pageData.map(r => r.id);
      const selected = pageIds.filter(id => this.selIds.includes(id)).length;
      this.checkAll = selected === pageIds.length && pageIds.length > 0;
      this.checkPartial = selected > 0 && !this.checkAll;
    },
    // ── 表格勾选 ──
    onSelChange(rows) {
      const pageIds = new Set(this.pageData.map(r => r.id));
      const keep = this.selIds.filter(id => !pageIds.has(id));
      this.selIds = [...keep, ...rows.map(r => r.id)];
      this.selRows = store.tags.filter(t => this.selIds.includes(t.id));
      this.updateSelectionState();
    },
    onCheckAll(v) {
      if (v) { this.pageData.forEach(r => this.$refs.dmTable.toggleRowSelection(r, true)); }
      else { this.$refs.dmTable.clearSelection(); }
    },
    // ── 删除 ──
    deleteRow(row) {
      EMB.confirm('确认删除变量 <b>' + escHtml(row.name) + '</b> (ID=' + escHtml(row.id) + ')？此操作不可撤销！',
        '⚠ 确认删除', { confirmButtonText: '删除', cancelButtonText: '取消', type: 'error', dangerouslyUseHTMLString: true }
      ).then(() => {
        this._deleteTags([row.id], '已删除: ' + row.name);
      }).catch(() => {});
    },
    batchDelete() {
      if (!this.selIds.length) return;
      EMB.confirm('确认删除 <b>' + this.selIds.length + '</b> 个变量？此操作不可撤销！',
        '⚠ 批量删除确认', { confirmButtonText: '删除全部', cancelButtonText: '取消', type: 'error', dangerouslyUseHTMLString: true }
      ).then(() => {
        const ids = [...this.selIds];
        this._deleteTags(ids, '已删除 ' + ids.length + ' 个变量');
      }).catch(() => {});
    },
    async _deleteTags(ids, successMsg) {
      if (!ids.length) return;
      this.ing = true;
      try {
        await ApiClient.data.delete(ids);
        // 本地即时删除
        const idSet = new Set(ids);
        store.tags = store.tags.filter(t => !idSet.has(t.id));
        store.groups = [...new Set(store.tags.map(t => t.group).filter(Boolean))];
        store.types = [...new Set(store.tags.map(t => t.dataType).filter(Boolean))];
        this.selIds = []; this.selRows = []; this.checkAll = false; this.checkPartial = false;
        if (this.$refs.dmTable) this.$refs.dmTable.clearSelection();
        EM.success(successMsg);
      } catch (e) {
        EM.error('删除失败: ' + e.message);
      } finally {
        this.ing = false;
      }
    },
    // ── 编辑 ──
    editRow(row) {
      this.editingId = row.id;
      this.af = { id: row.id, name: row.name, dataType: row.dataType || 'DOUBLE', unit: row.unit || '', minValue: row.minValue || '', maxValue: row.maxValue || '', group: row.group || '', description: row.description || '', defaultValue: row.defaultValue || '' };
      this.afPrevDataType = this.af.dataType;
      this.addDlg = true;
    },
    // ── 文件导入 ──
    showImport() { this.impDlg = true; this.file = null; this.result = null; this.newTags = []; this.conflicts = []; this.confCheckAll = false; this.confAction = 'skip'; },
    onFile(e) { this.file = e.target.files[0]; if (this.file) this._parseFile(); },
    onDrop(e) { this.dgh = false; this.file = e.dataTransfer.files[0]; if (this.file) this._parseFile(); },
    async _parseFile() {
      this.ing = true;
      try {
        const fd = new FormData(); fd.append('file', this.file);
        const r = await ApiClient.csv.preview(fd);  // 仅预览，不导入
        this.newTags = r.tags || [];
        this.conflicts = [];
        const existIds = new Set(store.tags.map(t => t.id));
        const existNames = new Set(store.tags.map(t => t.name));
        for (const nt of this.newTags) {
          let reason = '';
          if (existIds.has(nt.id)) reason = 'ID 已存在';
          if (existNames.has(nt.name)) reason = reason ? reason + ' + 名称已存在' : '名称已存在';
          if (reason) {
            this.conflicts.push({
              newTag: nt,
              existing: store.tags.find(t => t.id === nt.id) || store.tags.find(t => t.name === nt.name) || {},
              reason, action: 'skip',
            });
          }
        }
        if (this.conflicts.length) EM.warning('发现 ' + this.conflicts.length + ' 个变量冲突');
      } catch (e) { EM.error('解析失败: ' + e.message); }
      finally { this.ing = false; }
    },
    onConSel(s) { this.conSelected = s; },
    onConfCheckAll(v) {
      if (v) { this.conflicts.forEach(r => this.$refs.confTab.toggleRowSelection(r, true)); }
      else { this.$refs.confTab.clearSelection(); }
    },
    onConfBatch(v) { this.confAction = v; },
    applyConfBatch() {
      const sel = this.conSelected.length ? this.conSelected : this.conflicts;
      sel.forEach(c => { c.action = this.confAction; });
      EM.success('已批量设置: ' + (this.confAction === 'skip' ? '全部跳过' : '全部覆盖'));
    },
    async doImport() {
      if (!this.file || !this.newTags.length) { EM.warning('请先选择 CSV 文件'); return; }
      this.ing = true;
      try {
        const skipIds = new Set(this.conflicts.filter(c => c.action === 'skip').map(c => c.newTag.id));
        const toImport = this.newTags
          .filter(t => !skipIds.has(t.id))
          .map(t => ({ ...t, group: t.group || '' }));
        const overwriteIds = [...new Set(this.conflicts
          .filter(c => c.action === 'overwrite' && c.existing && c.existing.id && c.existing.id !== c.newTag.id)
          .map(c => c.existing.id))];
        if (overwriteIds.length) await ApiClient.data.delete(overwriteIds);
        const r = toImport.length ? await ApiClient.data.importTags(toImport) : { total: 0, added: 0, updated: 0 };
        this.result_show = { total: this.newTags.length, added: (r.added || 0) + (r.updated || 0), skipped: skipIds.size };
        await store.loadTags();
        this.impDlg = false; this.resDlg = true;
        if (toImport.length) EM.success('导入: ' + toImport.length + ' 个变量');
        if (skipIds.size) EM.warning('跳过 ' + skipIds.size + ' 个冲突');
      } catch (e) { EM.error('导入失败: ' + e.message); }
      finally { this.ing = false; this.file = null; this.newTags = []; this.conflicts = []; }
    },
    async tpl() { try { const b = await ApiClient.csv.template(); bl(b, 'template.csv'); } catch (e) { EM.error('下载失败'); } },

    // ── 手动添加 / 编辑 ──
    showAddDialog() {
      this.editingId = null;
      const lim = this.getDefaultLimits('DOUBLE');
      this.af = { id: null, name: '', dataType: 'DOUBLE', unit: '', minValue: lim.min, maxValue: lim.max, group: '', description: '', defaultValue: '' };
      this.afPrevDataType = 'DOUBLE';
      this.addDlg = true;
    },
    onAddTypeChange(newType) {
      const old = this.getDefaultLimits(this.afPrevDataType);
      const next = this.getDefaultLimits(newType);
      const isOldDefault = this.af.minValue === old.min && this.af.maxValue === old.max;
      if (!this.af.minValue || isOldDefault) this.af.minValue = next.min;
      if (!this.af.maxValue || isOldDefault) this.af.maxValue = next.max;
      this.afPrevDataType = newType;
    },
    doAdd() {
      const a = this.af;
      if (!a.name.trim() || !a.id) return;
      const existId = store.tags.find(t => t.id === a.id);
      const existName = store.tags.find(t => t.name === a.name);
      // 编辑模式：允许同ID修改
      const isConflict = this.editingId
        ? ((existId && existId.id !== this.editingId) || (existName && existName.id !== this.editingId))
        : (existId || existName);

      if (isConflict && !this.editingId) {
        const msg = [];
        if (existId) msg.push('ID=' + escHtml(a.id) + ' 已存在（' + escHtml(existId.name) + '）');
        if (existName) msg.push('变量名 "' + escHtml(a.name) + '" 已存在（ID=' + escHtml(existName.id) + '）');
        EMB.confirm(msg.join('；') + '<br><br>是否覆盖？', '⚠ 变量冲突',
          { confirmButtonText: '覆盖', cancelButtonText: '取消', type: 'warning', dangerouslyUseHTMLString: true }
        ).then(() => this._saveTag(true)).catch(() => {});
      } else if (isConflict && this.editingId) {
        EM.warning('修改后的 ID 或名称与其他变量冲突，请调整');
      } else {
        this.confirmSaveEdit(false);
      }
    },
    confirmSaveEdit(overwrite) {
      if (!this.editingId) {
        this._saveTag(overwrite);
        return;
      }
      EMB.confirm('确认保存对变量 <b>' + escHtml(this.af.name) + '</b> 的修改？', '保存修改确认',
        { confirmButtonText: '保存修改', cancelButtonText: '取消', type: 'warning', dangerouslyUseHTMLString: true }
      ).then(() => this._saveTag(overwrite)).catch(() => {});
    },
    async _saveTag(overwrite) {
      const a = this.af;
      const lim = this.getDefaultLimits(a.dataType);
      const tag = { id: a.id, name: a.name.trim(), dataType: a.dataType, unit: a.unit || '', minValue: a.minValue || lim.min, maxValue: a.maxValue || lim.max, group: a.group || '', description: a.description || '', defaultValue: a.defaultValue || '' };
      const wasEditing = !!this.editingId;
      this.ing = true;
      try {
        if (overwrite && !wasEditing) {
          const conflicts = store.tags
            .filter(t => (t.id === tag.id || t.name === tag.name) && t.id !== tag.id)
            .map(t => t.id);
          if (conflicts.length) await ApiClient.data.delete([...new Set(conflicts)]);
        }
        await ApiClient.data.upsert(tag, wasEditing ? this.editingId : tag.id);
        // 本地即时更新（不重载 — store.loadTags() 会触发全局重渲染）
        if (wasEditing) {
          const idx = store.tags.findIndex(t => t.id === this.editingId);
          if (idx >= 0) Object.assign(store.tags[idx], tag);
          else store.tags.push(tag);
        } else {
          store.tags.push(tag);
        }
        store.groups = [...new Set(store.tags.map(t => t.group).filter(Boolean))];
        store.types = [...new Set(store.tags.map(t => t.dataType).filter(Boolean))];
        this.addDlg = false; this.editingId = null;
        EM.success(wasEditing ? '变量已更新' : '变量已添加');
      } catch (e) {
        EM.error('保存失败: ' + e.message);
      } finally {
        this.ing = false;
      }
    },
    // ── 新建分组 ──
    showGroupDlg() { this.gName = ''; this.gSel = []; this.gDlg = true; },
    onGSel(s) { this.gSel = s; },
    createGroup() {
      const name = this.gName.trim();
      if (!name) return;
      if (!this.gSel.length) { EM.warning('请至少选择一个变量'); return; }
      const ids = this.gSel.map(r => r.id);
      const groups = { ...store.customGroups };
      groups[name] = groups[name] ? [...new Set([...groups[name], ...ids])] : ids;
      store.customGroups = groups;
      this.gDlg = false;
      EM.success('分组 "' + name + '" 已创建 (' + ids.length + ' 个变量)');
    },
    // ── 单位/分组实时同步 ──
    // 内联编辑: 本地立即生效 + 后台异步推送，成功后不重载（本地已是最新值）
    async onCellChange(row, field, val) {
      if (val === null || val === undefined) return;
      const t = store.tags.find(x => x.id === row.id);
      if (!t) return;
      const oldVal = t[field];
      t[field] = val;  // 本地即时生效
      if (field === 'group') store.groups = [...new Set(store.tags.map(x => x.group).filter(Boolean))];
      try {
        await ApiClient.data.save(row.id, { [field]: val });
      } catch (e) {
        t[field] = oldVal;  // 回滚
        if (field === 'group') store.groups = [...new Set(store.tags.map(x => x.group).filter(Boolean))];
        EM.error('保存失败: ' + e.message);
      }
    },
    onDMGroupChange(row) {
      store.groups = [...new Set(store.tags.map(t => t.group).filter(Boolean))];
    },
    // ── 批量编辑 ──
    showBatchEditDlg: false, batchEditField: 'group', batchEditValue: '',
    batchEdit() {
      if (!this.selIds.length) return;
      this.batchEditField = 'group'; this.batchEditValue = '';
      this.showBatchEditDlg = true;
    },
    async applyBatchEdit() {
      const field = this.batchEditField;
      if ((field === 'minValue' || field === 'maxValue') && !this.batchEditValue) { EM.warning('请填写批量修改值'); return; }
      const ids = new Set([...this.selIds]);
      try {
        await ApiClient.data.batchUpdate([...ids], { [field]: this.batchEditValue });
        // 本地即时更新
        store.tags.forEach(t => { if (ids.has(t.id)) t[field] = this.batchEditValue; });
        if (field === 'group') store.groups = [...new Set(store.tags.map(t => t.group).filter(Boolean))];
        EM.success('已批量修改 ' + ids.size + ' 个变量');
      } catch (e) {
        EM.error('批量修改失败: ' + e.message);
      }
    },
    // ── 上下限默认值 ──
    getDefaultLimits(dataType) {
      const dt = (dataType||'').toUpperCase();
      if (dt === 'DISC') return { min: '0', max: '1' };
      if (dt === 'INT32') return { min: '0', max: '10000' };
      if (dt === 'FLOAT' || dt === 'DOUBLE') return { min: '0.0', max: '100.0' };
      return { min: '', max: '' };
    },
    exportCSV() {
      const h = 'id,name,dataType,description,defaultValue,unit,group,minValue,maxValue\n';
      const rows = store.tags.map(t => [t.id, t.name, t.dataType||'', t.description||'', t.defaultValue||'', t.unit||'', t.group||'', t.minValue||'', t.maxValue||''].map(csvCell).join(',')).join('\n');
      bl(new Blob(['﻿' + h + rows], { type: 'text/csv' }), 'scada_data.csv');
    },
  }
};
