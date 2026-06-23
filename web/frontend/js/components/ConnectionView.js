// ═══════════════════════════════════════════════════
//  ConnectionView — 连接管理
// ═══════════════════════════════════════════════════
const ConnectionView = {
  mixins: [useStore],
  template: /*html*/`<div>
    <section class="hero" style="border-left-color:var(--color-connection)">
      <div class="hero-left">
        <div class="hero-icon">🌐</div>
        <div>
          <div class="hero-title">连接管理</div>
          <div class="hero-desc">配置和监控 SCADA 设备通信连接</div>
        </div>
      </div>
      <div class="hero-stats">
        <div class="hero-stat"><span class="hero-num">{{S.conn?1:0}}</span><span class="hero-label">在线</span></div>
        <div class="hero-stat accent"><span class="hero-num">{{S.tags.length}}</span><span class="hero-label">变量</span></div>
        <div class="hero-stat"><span class="hero-num" :style="{color:S.dllAvailable?'var(--text-title)':'var(--color-error)'}">{{S.dllAvailable?'OK':'ERR'}}</span><span class="hero-label">DLL</span></div>
      </div>
    </section>

    <div class="tbar">
      <div class="tbar-f">
        <span class="status-dot" :class="S.conn?'connected':'disconnected'"></span>
        <span class="topbar-status">{{S.conn?'已连接':'未连接'}} · {{S.usingMock?'Mock':'Real'}} · {{S.requestedMode||'-'}}</span>
      </div>
      <div class="tbar-a">
        <el-button type="primary" size="small" @click="test" :loading="testing">测试连接</el-button>
        <el-button :type="S.conn?'danger':'success'" size="small" @click="toggle" :loading="connecting">{{S.conn?'断开连接':'建立连接'}}</el-button>
        <el-button size="small" @click="refresh" :loading="S.loadingStatus">刷新状态</el-button>
      </div>
    </div>

    <div class="card">
      <div class="card-header"><span style="color:var(--color-connection)">🔗</span> 连接参数</div>
      <el-row :gutter="14">
        <el-col :span="5"><el-input v-model="cfg.server" placeholder="SCADA 服务器地址" size="small"><template #prepend>地址</template></el-input></el-col>
        <el-col :span="3"><el-input v-model="cfg.port" placeholder="端口" size="small"><template #prepend>端口</template></el-input></el-col>
        <el-col :span="4"><el-input v-model="cfg.user" placeholder="用户名" size="small"><template #prepend>用户</template></el-input></el-col>
        <el-col :span="4"><el-input v-model="cfg.password" type="password" placeholder="32位密码" size="small" show-password maxlength="32" autocomplete="new-password"><template #prepend>密码</template></el-input></el-col>
        <el-col :span="3"><el-input-number v-model="cfg.network_timeout" :min="1000" :max="30000" :step="1000" size="small" style="width:100%"><template #prepend>超时</template></el-input-number></el-col>
        <el-col :span="2"><el-select v-model="cfg.protocol" size="small" style="width:100%"><el-option label="TCP/IP" value="tcpip"/><el-option label="AUTO" value="auto"/><el-option label="SSL" value="ssl"/></el-select></el-col>
        <el-col :span="3"><el-input v-model="cfg.dll_path" placeholder="可选 DLL 路径" size="small"><template #prepend>DLL</template></el-input></el-col>
      </el-row>
      <div style="display:flex;align-items:center;gap:8px;margin-top:12px;flex-wrap:wrap">
        <el-tag :type="S.conn?'success':'info'" size="small" effect="dark">{{S.conn?'已连接':'未连接'}}</el-tag>
        <el-tag :type="S.usingMock?'warning':'primary'" size="small">{{S.usingMock?'Mock 模式':'Real 模式'}}</el-tag>
        <el-tag :type="S.dllAvailable?'success':'danger'" size="small">DLL {{S.dllAvailable?'可用':'不可用'}}</el-tag>
        <el-tag v-if="S.ro" type="danger" size="small">只读模式</el-tag>
      </div>
    </div>

    <div class="studio-grid">
      <div class="studio-kv"><div class="studio-kv-label">请求模式</div><div class="studio-kv-value">{{S.requestedMode||'-'}}</div></div>
      <div class="studio-kv"><div class="studio-kv-label">实际模式</div><div class="studio-kv-value">{{S.mode||'-'}}</div></div>
      <div class="studio-kv"><div class="studio-kv-label">连接状态</div><div class="studio-kv-value" :style="{color:S.conn?'var(--color-success)':'var(--text-disabled)'}">{{S.conn?'ONLINE':'OFFLINE'}}</div></div>
      <div class="studio-kv"><div class="studio-kv-label">变量数量</div><div class="studio-kv-value">{{S.tags.length}}</div></div>
    </div>

    <el-alert v-if="S.lastError" style="margin-top:12px" type="warning" :closable="false" show-icon :title="S.lastError"/>
    <el-alert v-if="S.usingMock && S.requestedMode!=='mock'" style="margin-top:10px" type="warning" :closable="false" show-icon
      title="当前已回退到 Mock 服务。请检查 SCADA_MODE、SCADA_DLL_PATH 和真实服务器连接参数。"/>
    <el-alert v-if="testMsg" style="margin-top:10px" :type="testOk?'success':'error'" :closable="false" show-icon :title="testMsg"/>
    <el-alert v-if="diag.length" style="margin-top:10px" type="info" :closable="false" show-icon :title="diag.join('；')"/>
  </div>`,
  data() {
    return {
      cfg: { server: '192.168.254.249', port: '8800', user: 'KVAdministrator', password: '', dll_path: '', network_timeout: 5000, protocol: 'tcpip' },
      testing: false,
      connecting: false,
      testOk: null,
      testMsg: '',
      diag: [],
    };
  },
  created() {
    this.refresh();
  },
  methods: {
    async refresh() {
      try {
        await store.loadStatus();
        await store.loadTags();
      } catch (e) {
        EM.error('状态刷新失败: ' + e.message);
      }
    },
    async test() {
      this.testing = true;
      this.testOk = null;
      this.testMsg = '';
      try {
        const r = await ApiClient.connection.test(this.cfg);
        this.testOk = !!r.connected;
        this.testMsg = r.message || (r.connected ? '测试成功' : '测试失败');
        this.diag = this.formatDiag(r);
        this.cfg.password = '';
        await store.loadStatus();
      } catch (e) {
        this.testOk = false;
        this.testMsg = e.message;
        this.diag = [];
      } finally {
        this.testing = false;
      }
    },
    async toggle() {
      this.connecting = true;
      try {
        if (store.conn) {
          await EMB.confirm('断开连接后实时读写将不可用，确认断开？', '断开确认', { confirmButtonText: '确认断开', cancelButtonText: '取消', type: 'warning' });
          const r = await ApiClient.connection.disconnect();
          EM.success(r.message || '已断开连接');
        } else {
          const r = await ApiClient.connection.connect(this.cfg);
          this.diag = this.formatDiag(r);
          if (r.clearPassword) this.cfg.password = '';
          if (!r.connected) throw new Error(r.message || '连接失败');
          this.cfg.password = '';
          EM.success(r.message || '连接成功');
        }
        await store.load();
      } catch (e) {
        if (e !== 'cancel' && e !== 'close') EM.error(e.message);
      } finally {
        this.connecting = false;
      }
    },
    formatDiag(r) {
      const items = [];
      if (r.tcpReachable === true) items.push('TCP 端口可达');
      if (r.tcpReachable === false) items.push('TCP 端口不可达');
      if (r.passwordEmpty) items.push('当前密码为空');
      if (r.server) items.push('服务器: ' + r.server + ':' + this.cfg.port);
      items.push('协议: ' + this.cfg.protocol);
      return items;
    },
  },
};
