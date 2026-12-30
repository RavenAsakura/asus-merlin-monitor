// Bootstrap (last file of the bundle): one app instance per browser tab, re-created when the bundle changes.
const UV = '1.0.0';
const W = window;
let U = W.__console;
if (U && U.v !== UV + CFG.build) { try { U.destroy(); } catch (e) { /* old instance */ } U = null; }
if (!U) {
  U = W.__console = { v: UV + CFG.build, st: {}, cache: new Map(), timers: [], page: null, panel: null, charts: {}, gen: 0, pages: {}, panels: {}, after: {}, actions: {} };
  uInit();
  uPages();
  uSettings();
}
U.ctx = context;
if (U.applyTheme) U.applyTheme();
U.go(CFG.page, { fromDashboard: true });
