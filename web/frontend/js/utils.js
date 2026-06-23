/**
 * utils.js — 工具函数 & 全局快捷引用
 * 注意：必须在 ElementPlus 之后加载
 */
const EM = ElementPlus.ElMessage;
const EMB = ElementPlus.ElMessageBox;
const now = () => new Date().toLocaleTimeString('zh-CN', { hour12: false });
const idList = s => (s || '').split(/[,;\s]+/).filter(Boolean).map(Number).filter(n => !isNaN(n));
const escHtml = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const csvCell = v => {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
};
const bl = (b, n) => { const u = URL.createObjectURL(b); const a = document.createElement('a'); a.href = u; a.download = n; a.click(); URL.revokeObjectURL(u); };
const tbyId = id => store.tags.find(t => t.id === id) || {};
const qT = q => q === 192 ? 'GOOD' : 'BAD';
const uqT = q => q === 192 ? 'GOOD' : ('BAD(0x' + (q || 0).toString(16).toUpperCase() + ')');
const dtC = dt => ({ DOUBLE: '#2563EB', FLOAT: '#0891B2', INT32: '#16A34A', INT64: '#7C3AED', DISC: '#F59E0B', BOOL: '#EA580C', STRING: '#EC4899' }[dt] || '#64748B');
const UNITS = ['', 'Hz', '℃', '%', 'rpm', 'MPa', 'm³/h', 'm', 'GB', 'mm', 'kPa', 'A', 'V', 'W', 'kg', 't', 'L/s', 'bar', 'ms', 's', 'min', 'h'];
