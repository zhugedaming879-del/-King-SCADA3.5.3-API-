// ═══════════════════════════════════════════════════
const HistoryView = {
  props: { embedded: { type: Boolean, default: false } },
  template: /*html*/`<div>
<section v-if="!embedded" class="hero" style="border-left-color:var(--color-history)">
  <div class="hero-left"><div class="hero-icon">📋</div><div><div class="hero-title">读写记录</div><div class="hero-desc">查看、筛选、导出和清空读写操作历史</div></div></div>
  <div class="hero-stats"><div class="hero-stat accent"><span class="hero-num">{{items.length}}</span><span class="hero-label">最近</span></div><div class="hero-stat"><span class="hero-num">{{moreItems.length}}</span><span class="hero-label">查询</span></div></div>
</section>
<div class="card" style="border-top:3px solid var(--color-history)"><div class="card-header"><span style="color:var(--color-history)">📋</span> 最近 5 次读写记录</div>
<div class="tbar">
  <div class="tbar-f"><span class="text-muted">操作审计记录</span></div>
  <div class="tbar-a">
  <el-button size="small" @click="load">🔄 刷新</el-button>
  <el-button size="small" type="primary" @click="showMore">📋 更多记录</el-button>
  <el-button size="small" type="danger" plain @click="clear">🗑 清空</el-button>
  <el-button size="small" @click="exp">📥 导出</el-button>
  </div>
</div>
<el-table :data="items" size="small" stripe border max-height="400">
  <el-table-column label="时间" width="145"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.time}}</span></template></el-table-column>
  <el-table-column label="操作" width="75"><template #default="{row}"><el-tag :type="row.type&&row.type.includes('写入')?(row.type.includes('批量')?'danger':'warning'):'info'" size="small" effect="dark">{{row.type}}</el-tag></template></el-table-column>
  <el-table-column prop="target" label="目标" width="140"/>
  <el-table-column prop="writeValue" label="写入值" width="100"/>
  <el-table-column label="结果" width="80"><template #default="{row}"><span :style="{color:row.failCount>0?'#DC2626':'#16A34A',fontWeight:'bold'}">{{row.successCount}}/{{row.successCount+row.failCount}}</span></template></el-table-column>
  <el-table-column label="耗时" width="65"><template #default="{row}">{{row.elapsed_ms||0}}ms</template></el-table-column>
  <el-table-column prop="message" label="信息" min-width="160"/>
</el-table>
<div v-if="!items.length" style="text-align:center;padding:40px;color:#9CA3AF">暂无读写记录</div>

<!-- 更多记录弹窗 -->
<el-dialog v-model="moreDlg" title="📋 全部读写记录" width="900px">
  <el-row :gutter="10" style="margin-bottom:8px">
    <el-col :span="5"><el-date-picker v-model="mFrom" type="datetime" placeholder="起始时间" size="small" style="width:100%" value-format="YYYY-MM-DD HH:mm:ss"/></el-col>
    <el-col :span="5"><el-date-picker v-model="mTo" type="datetime" placeholder="结束时间" size="small" style="width:100%" value-format="YYYY-MM-DD HH:mm:ss"/></el-col>
    <el-col :span="4"><el-button size="small" type="primary" @click="loadMore">🔍 查询</el-button><el-button size="small" @click="mFrom=null;mTo=null;loadMore()">重置</el-button></el-col>
    <el-col :span="10" style="text-align:right"><el-button size="small" @click="expMore">📥 导出当前</el-button></el-col>
  </el-row>
  <el-table :data="moreItems" size="small" max-height="500" stripe border>
    <el-table-column label="时间" width="155"><template #default="{row}"><span style="font-size:12px;color:#6B7280">{{row.time}}</span></template></el-table-column>
    <el-table-column label="操作" width="80"><template #default="{row}"><el-tag :type="row.type&&row.type.includes('写入')?(row.type.includes('批量')?'danger':'warning'):'info'" size="small" effect="dark">{{row.type}}</el-tag></template></el-table-column>
    <el-table-column prop="target" label="目标" width="160"/>
    <el-table-column prop="writeValue" label="写入值" width="110"/>
    <el-table-column label="结果" width="85"><template #default="{row}"><span :style="{color:row.failCount>0?'#DC2626':'#16A34A',fontWeight:'bold'}">{{row.successCount}}/{{row.successCount+row.failCount}}</span></template></el-table-column>
    <el-table-column label="耗时" width="70"><template #default="{row}">{{row.elapsed_ms||0}}ms</template></el-table-column>
    <el-table-column prop="message" label="信息" min-width="160"/>
  </el-table>
</el-dialog></div></div>`,
  data() { return {
    items: [], moreItems: [], moreDlg: false, mFrom: null, mTo: null,
  }; },
  mounted() { this.load(); },
  methods: {
    async load() { try { const r = await ApiClient.history.recent(5); this.items = r.items || []; } catch (e) {} },
    async showMore() { this.moreDlg = true; await this.loadMore(); },
    async loadMore() {
      try {
        const params = { pageSize: 100 };
        if (this.mFrom) params.from = this.mFrom;
        if (this.mTo) params.to = this.mTo;
        const r = await ApiClient.history.all(params);
        this.moreItems = r.items || [];
        // 前端时间过滤
        if (this.mFrom) this.moreItems = this.moreItems.filter(e => e.time >= this.mFrom);
        if (this.mTo) this.moreItems = this.moreItems.filter(e => e.time <= this.mTo);
      } catch (e) {}
    },
    async clear() { try { await EMB.confirm('确认清空所有记录？', '确认', { type: 'error' }); await ApiClient.history.clear(); this.items = []; this.moreItems = []; } catch (e) {} },
    exp() { window.open(ApiClient.history.exportUrl()); },
    expMore() { window.open(ApiClient.history.exportUrl()); },
  }
};
