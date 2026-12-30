// Styles of the console app. Every selector is scoped to #uni-root (Grafana and the other dashboards share the document).
function CSS_TEXT() {
  return `
html.uni-on body{overflow:hidden!important}
#uni-root{--bg:#0f1012;--side:#131416;--top:#18191c;--card:#16171a;--card2:#1c1d21;--line:#25262b;--line2:#2e3035;--hov:#222328;
--tx:#eceef1;--tx2:#9b9ea5;--tx3:#6d7077;--blue:#4797ff;--blue2:#2f7de6;--green:#38cc65;--yellow:#f5b43d;--red:#f0525a;
--scroll:#2a2c31;--field:#212226;--fieldf:#1b1c20;--pop:#1e1f23;--tipb:#2b2c31;--seg:#1d1e22;--segon:#33363d;--track:#2a2c31;--btn2:#2a2c31;--btn2h:#33363c;
--row:#1f2024;--rowh:#1b1c20;--avbg:#202126;--avbd:#2c2e33;--avtx:#b9bcc2;--cbd:#4a4d54;--grid:#212227;--cross:#5b5e66;--tipbg:#26272c;--tipbd:#34363c;
--dash:#26282d;--spin:#2c2e33;--errbd:#4a2326;--errbg:#1d1214;--notebg:#17202d;--notebd:#23344d;--notetx:#a8c4ec;--panel:#141518;--dl:#121315;
--tbd:#2f6fd0;--cnt:#3a5d8f;--dots:#1d1e22;--tnbg:#1a1b1f;--face1:#24262b;--face2:#1a1b1f;--facebd:#31343a;--psq:#3b3e45;--psqbg:#0e0f11;--psq2:#34373e;
--smbg:#131416;--smtx:#d3d5d9;--smon:#2a2b2e;--smontx:#fff;--formk:#c9ccd1;--radbd:#555960;--togbg:#3a3d43;--togk:#c9ccd1;--off:#3a3d43;--shd:rgba(0,0,0,.5);--rimg:brightness(1.35) contrast(1.05);--upc:#a274ff;
color-scheme:dark;
position:fixed;inset:0;z-index:1040;background:var(--bg);color:var(--tx);display:grid;grid-template-columns:56px 1fr;grid-template-rows:50px 1fr;
font:13px/1.45 "UI Sans","Inter","Lato","Segoe UI",system-ui,-apple-system,sans-serif;-webkit-font-smoothing:antialiased;letter-spacing:.005em}
#uni-root.u-light{--bg:#f6f7f8;--side:#fff;--top:#fff;--card:#fff;--card2:#f4f5f6;--line:#e4e6e9;--line2:#d8dbdf;--hov:#eef0f2;
--tx:#212327;--tx2:#5c626b;--tx3:#868c95;--blue:#006fff;--blue2:#005ad1;--green:#1ea54c;--yellow:#d98e04;--red:#e5333d;
--scroll:#c9cdd2;--field:#eef0f2;--fieldf:#fff;--pop:#fff;--tipb:#212327;--seg:#eceef0;--segon:#fff;--track:#e4e6e9;--btn2:#eceef0;--btn2h:#e2e5e8;
--row:#eef0f2;--rowh:#f4f6f8;--avbg:#f2f3f5;--avbd:#e0e3e6;--avtx:#50565e;--cbd:#b3b8bf;--grid:#eceef0;--cross:#9aa0a8;--tipbg:#fff;--tipbd:#dfe2e6;
--dash:#d8dbdf;--spin:#dfe2e6;--errbd:#f3c2c5;--errbg:#fdf2f3;--notebg:#eef5ff;--notebd:#cfe2ff;--notetx:#1d4f91;--panel:#fff;--dl:#fbfbfc;
--tbd:#7fb3ff;--cnt:#9cc2f5;--dots:#dcdfe3;--tnbg:#fff;--face1:#f3f4f6;--face2:#e6e8eb;--facebd:#d5d8dc;--psq:#b6bbc2;--psqbg:#fff;--psq2:#c4c8ce;
--smbg:#fbfbfc;--smtx:#33373d;--smon:#e9ecef;--smontx:#111;--formk:#50565e;--radbd:#b3b8bf;--togbg:#c9cdd2;--togk:#fff;--off:#c9cdd2;--shd:rgba(20,24,30,.14);--rimg:none;--upc:#7b4ff0;
color-scheme:light}
#uni-root.u-light .u-tipbox{color:#fff}
#uni-root.u-light .u-seg a.on{box-shadow:0 1px 2px rgba(20,24,30,.12)}
#uni-root.u-light .u-card,#uni-root.u-light .u-tw{box-shadow:0 1px 2px rgba(20,24,30,.04)}
#uni-root *{box-sizing:border-box}
#uni-root a{color:inherit;text-decoration:none;cursor:pointer}
#uni-root button{font:inherit;color:inherit;cursor:pointer}
#uni-root .u-i{flex:none;display:block}
#uni-root ::-webkit-scrollbar{width:10px;height:10px}#uni-root ::-webkit-scrollbar-thumb{background:var(--scroll);border-radius:6px;border:2px solid var(--bg)}
#uni-root ::-webkit-scrollbar-track{background:transparent}
/* top bar */
#uni-root .u-top{grid-column:1/3;display:flex;align-items:center;gap:6px;background:var(--top);border-bottom:1px solid var(--line);padding:0 14px 0 10px;min-width:0}
#uni-root .u-console{display:flex;align-items:center;gap:8px;height:34px;padding:0 10px;border-radius:8px;color:var(--tx);font-weight:500;min-width:150px}
#uni-root .u-console .u-i:first-child{color:var(--green)}#uni-root .u-console .u-i:last-child{color:var(--tx3);margin-left:auto}
#uni-root .u-app{display:flex;align-items:center;gap:8px;height:50px;padding:0 14px;border-bottom:2px solid transparent;color:var(--tx2);font-weight:500}
#uni-root .u-app.on{color:var(--blue);border-bottom-color:var(--blue);background:linear-gradient(180deg,transparent,rgba(71,151,255,.07))}
#uni-root .u-search{position:relative;margin-left:18px;display:flex;align-items:center;gap:8px;height:32px;width:min(340px,30vw);padding:0 10px;border-radius:8px;background:var(--field);color:var(--tx3);border:1px solid transparent}
#uni-root .u-search:focus-within{border-color:var(--blue);background:var(--fieldf)}
#uni-root .u-search input{flex:1;min-width:0;background:none;border:0;outline:0;color:var(--tx);font:inherit}
#uni-root input::placeholder{color:var(--tx3);opacity:1}
#uni-root .u-sres{position:absolute;left:0;right:0;top:38px;background:var(--pop);border:1px solid var(--line2);border-radius:10px;padding:6px;display:none;box-shadow:0 12px 32px var(--shd);z-index:5}
#uni-root .u-sres.open{display:block}
#uni-root .u-sres a{display:flex;align-items:center;gap:10px;padding:6px 8px;border-radius:7px}#uni-root .u-sres a:hover{background:var(--hov)}
#uni-root .u-sres b{display:block;font-weight:500;color:var(--tx)}#uni-root .u-sres small{color:var(--tx3)}
#uni-root .u-topr{margin-left:auto;display:flex;align-items:center;gap:12px}
#uni-root .u-upd{color:var(--tx3);font-size:12px}
#uni-root .u-tbtn{display:flex;align-items:center;gap:6px;height:30px;padding:0 10px;border-radius:7px;color:var(--tx2);border:1px solid var(--line2)}
#uni-root .u-tbtn:hover{color:var(--tx);background:var(--hov)}
/* sidebar */
#uni-root .u-side{background:var(--side);border-right:1px solid var(--line);display:flex;flex-direction:column;justify-content:space-between;padding:10px 0}
#uni-root .u-nav{display:flex;flex-direction:column;align-items:center;gap:4px}
#uni-root .u-nl{width:40px;height:40px;border-radius:9px;display:flex;align-items:center;justify-content:center;color:var(--tx2);position:relative}
#uni-root .u-nl:hover{background:var(--hov);color:var(--tx)}
#uni-root .u-nl.cur{color:var(--blue);background:rgba(71,151,255,.12)}
#uni-root .u-tipbox{position:fixed;display:none;z-index:9;background:var(--tipb);color:var(--tx);padding:4px 10px;border-radius:6px;font-size:12.5px;pointer-events:none;white-space:nowrap;box-shadow:0 6px 18px var(--shd)}
/* main */
#uni-root .u-main{overflow:auto;min-width:0;position:relative}
#uni-root .u-page{padding:18px 22px 40px;min-width:1100px}
#uni-root .u-ph{display:flex;align-items:center;gap:12px;margin-bottom:14px;min-height:34px;flex-wrap:wrap}
#uni-root .u-ph h1{font-size:18px;font-weight:600;margin:0;color:var(--tx)}
#uni-root .u-ph .u-sp{flex:1}
#uni-root .u-mut{color:var(--tx2)}#uni-root .u-mut3{color:var(--tx3)}
#uni-root .u-card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;min-width:0}
#uni-root .u-card h3{margin:0 0 10px;font-size:13.5px;font-weight:600;color:var(--tx);display:flex;align-items:center;gap:8px}
#uni-root .u-card h3 .u-lnk{margin-left:auto;font-weight:500;font-size:12.5px}
#uni-root .u-lnk{color:var(--blue)!important}#uni-root .u-lnk:hover{text-decoration:underline}
#uni-root .u-grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
#uni-root .u-grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
#uni-root .u-grid4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
#uni-root .u-row{display:flex;align-items:center;gap:10px}
#uni-root .u-kv{display:grid;grid-template-columns:auto 1fr;gap:7px 16px;align-items:center}
#uni-root .u-kv>span:nth-child(odd){color:var(--tx2)}#uni-root .u-kv>span:nth-child(even){text-align:right;color:var(--tx);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#uni-root .u-sep{height:1px;background:var(--line);margin:12px -16px}
/* segmented controls / tabs / pills */
#uni-root .u-seg{display:inline-flex;background:var(--seg);border-radius:8px;padding:2px;gap:2px}
#uni-root .u-seg a{height:26px;padding:0 10px;border-radius:6px;display:flex;align-items:center;color:var(--tx2);font-weight:500;font-size:12.5px;white-space:nowrap}
#uni-root .u-seg a:hover{color:var(--tx)}#uni-root .u-seg a.on{background:var(--segon);color:var(--tx)}
#uni-root .u-seg.blue a.on{background:var(--blue);color:#fff}
#uni-root .u-tabs{display:flex;gap:20px;border-bottom:1px solid var(--line);margin-bottom:14px}
#uni-root .u-tabs a{padding:8px 0 10px;color:var(--tx2);font-weight:500;border-bottom:2px solid transparent;margin-bottom:-1px}
#uni-root .u-tabs a.on{color:var(--tx);border-bottom-color:var(--blue)}#uni-root .u-tabs a:hover{color:var(--tx)}
#uni-root .u-chips{display:flex;gap:6px;flex-wrap:wrap}
#uni-root .u-chips a{height:28px;padding:0 12px;border-radius:14px;display:flex;align-items:center;gap:6px;background:var(--seg);color:var(--tx2);font-weight:500;font-size:12.5px;border:1px solid transparent}
#uni-root .u-chips a.on{background:rgba(71,151,255,.15);color:var(--blue);border-color:rgba(71,151,255,.35)}
#uni-root .u-chips a em{font-style:normal;color:var(--tx3)}#uni-root .u-chips a.on em{color:var(--blue)}
#uni-root .u-pill{display:inline-flex;align-items:center;height:20px;padding:0 8px;border-radius:10px;font-size:11.5px;font-weight:600;color:var(--c);background:color-mix(in srgb,var(--c) 15%,transparent);white-space:nowrap}
#uni-root .u-dot{display:inline-block;width:8px;height:8px;border-radius:50%;flex:none}
#uni-root .u-bar{display:inline-block;height:5px;border-radius:3px;background:var(--track);overflow:hidden;vertical-align:middle}
#uni-root .u-bar>i{display:block;height:100%;border-radius:3px}
#uni-root .u-strip{display:flex;gap:2px;border-radius:3px;overflow:hidden}#uni-root .u-strip i{flex:1;border-radius:1px}
#uni-root .u-input{height:32px;padding:0 10px;border-radius:8px;background:var(--fieldf);border:1px solid var(--line2);color:var(--tx);font:inherit;outline:0;min-width:220px}
#uni-root .u-input:focus{border-color:var(--blue)}
#uni-root select.u-input{min-width:0;padding-right:6px}
#uni-root .u-btn{height:32px;padding:0 14px;border-radius:8px;border:0;background:var(--blue);color:#fff;font-weight:600;display:inline-flex;align-items:center;gap:6px}
#uni-root .u-btn:hover{background:var(--blue2)}#uni-root .u-btn.sec{background:var(--btn2);color:var(--tx)}#uni-root .u-btn.sec:hover{background:var(--btn2h)}
#uni-root .u-btn[disabled]{opacity:.45;cursor:not-allowed}
#uni-root .u-ibtn{width:32px;height:32px;border-radius:8px;border:1px solid var(--line2);background:none;display:inline-flex;align-items:center;justify-content:center;color:var(--tx2)}
#uni-root .u-ibtn:hover{color:var(--tx);background:var(--hov)}
/* table */
#uni-root .u-tw{background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:auto}
#uni-root table.u-t{width:100%;border-collapse:collapse;font-size:12.8px}
#uni-root .u-t th{position:sticky;top:0;background:var(--card);z-index:1;text-align:left;font-weight:500;color:var(--tx3);font-size:11.5px;text-transform:uppercase;letter-spacing:.04em;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap;user-select:none}
#uni-root .u-t th[data-act]{cursor:pointer}#uni-root .u-t th[data-act]:hover{color:var(--tx)}
#uni-root .u-t th.on{color:var(--blue)}
#uni-root .u-t td{padding:8px 12px;border-bottom:1px solid var(--row);white-space:nowrap;max-width:260px;overflow:hidden;text-overflow:ellipsis;color:var(--tx)}
#uni-root .u-t tr:last-child td{border-bottom:0}
#uni-root .u-t tbody tr{cursor:pointer}#uni-root .u-t tbody tr:hover td{background:var(--rowh)}
#uni-root .u-t tr.sel td{background:rgba(71,151,255,.09)}
#uni-root .u-t td.r,#uni-root .u-t th.r{text-align:right}
#uni-root .u-nm{display:flex;align-items:center;gap:10px;min-width:0}#uni-root .u-nm b{font-weight:500;overflow:hidden;text-overflow:ellipsis}
#uni-root .u-nm small{display:block;color:var(--tx3);font-size:11.5px}
#uni-root .u-av{display:inline-flex;align-items:center;justify-content:center;border-radius:8px;background:var(--avbg);border:1px solid var(--avbd);color:var(--avtx);flex:none}
#uni-root .u-exp{display:flex;align-items:center;gap:8px}
#uni-root .u-ud{display:inline-flex;gap:8px;white-space:nowrap;font-variant-numeric:tabular-nums}#uni-root .u-ud .d{color:var(--blue)}#uni-root .u-ud .u{color:var(--upc)}
#uni-root .u-colmenu{position:absolute;right:0;top:38px;background:var(--pop);border:1px solid var(--line2);border-radius:10px;padding:8px;z-index:6;box-shadow:0 12px 32px var(--shd);min-width:200px;display:none}
#uni-root .u-colmenu.open{display:block}#uni-root .u-colmenu a{display:flex;align-items:center;gap:8px;padding:5px 8px;border-radius:6px}
#uni-root .u-colmenu a:hover{background:var(--hov)}#uni-root .u-cb{width:15px;height:15px;border-radius:4px;border:1.5px solid var(--cbd);display:inline-flex;align-items:center;justify-content:center}
#uni-root .u-cb.on{background:var(--blue);border-color:var(--blue)}#uni-root .u-cb.on:after{content:"";width:7px;height:4px;border:2px solid #fff;border-top:0;border-right:0;transform:rotate(-45deg) translate(1px,-1px)}
/* charts */
#uni-root .u-chart{position:relative;width:100%}#uni-root .u-chart svg{display:block;overflow:visible}
#uni-root .u-grid{stroke:var(--grid);stroke-width:1;vector-effect:non-scaling-stroke}
#uni-root .u-ax{fill:var(--tx3);font-size:10.5px;font-family:inherit}
#uni-root .u-chart svg text{transform-box:fill-box}
#uni-root .u-cross{stroke:var(--cross);stroke-width:1;vector-effect:non-scaling-stroke;stroke-dasharray:3 3}
#uni-root .u-tip{position:absolute;top:6px;background:var(--tipbg);border:1px solid var(--tipbd);border-radius:8px;padding:8px 10px;font-size:12px;pointer-events:none;min-width:170px;z-index:3;box-shadow:0 8px 22px var(--shd)}
#uni-root .u-tip h6{margin:0 0 5px;font-size:11.5px;color:var(--tx2);font-weight:500}
#uni-root .u-tip div{display:flex;align-items:center;gap:7px;line-height:1.7}#uni-root .u-tip i{width:8px;height:8px;border-radius:2px}
#uni-root .u-tip b{margin-left:auto;padding-left:14px;font-weight:600}
#uni-root .u-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--tx2)}#uni-root .u-legend span{display:flex;align-items:center;gap:6px}
#uni-root .u-legend i{width:10px;height:3px;border-radius:2px}
#uni-root .u-donut{position:relative;flex:none}#uni-root .u-donut svg{display:block}
#uni-root .u-dc{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-size:11.5px;color:var(--tx2)}
#uni-root .u-dc b{display:block;font-size:20px;font-weight:600;color:var(--tx);line-height:1.2}
#uni-root .u-empty{display:flex;align-items:center;justify-content:center;color:var(--tx3);font-size:12.5px;border:1px dashed var(--dash);border-radius:8px}
#uni-root .u-loading{display:flex;align-items:center;gap:10px;color:var(--tx3);padding:40px 26px}
#uni-root .u-loading span{width:16px;height:16px;border-radius:50%;border:2px solid var(--spin);border-top-color:var(--blue);animation:uspin 1s linear infinite}
@keyframes uspin{to{transform:rotate(360deg)}}
#uni-root .u-errorbox{margin:30px;padding:18px 20px;border:1px solid var(--errbd);background:var(--errbg);border-radius:10px;max-width:640px}
#uni-root .u-errorbox h3{margin:0 0 6px;color:var(--red)}
#uni-root .u-note{display:flex;gap:8px;align-items:flex-start;padding:9px 12px;border-radius:8px;background:var(--notebg);border:1px solid var(--notebd);color:var(--notetx);font-size:12.5px}
#uni-root .u-note .u-i{margin-top:1px;color:var(--blue)}
#uni-root .u-big{font-size:22px;font-weight:600;line-height:1.15;font-variant-numeric:tabular-nums}
#uni-root .u-lbl{font-size:11.5px;color:var(--tx3);text-transform:uppercase;letter-spacing:.05em}
#uni-root .u-stat{display:flex;flex-direction:column;gap:3px}
/* side panel */
#uni-root .u-panel{position:fixed;top:50px;right:0;bottom:0;width:420px;background:var(--panel);border-left:1px solid var(--line2);transform:translateX(105%);transition:transform .22s cubic-bezier(.2,.8,.2,1);overflow:auto;z-index:4;box-shadow:-16px 0 40px var(--shd)}
#uni-root .u-panel.open{transform:none}
#uni-root .u-pclose{position:absolute;right:12px;top:12px;width:30px;height:30px;border:0;border-radius:7px;background:none;color:var(--tx2);display:flex;align-items:center;justify-content:center;z-index:2}
#uni-root .u-pclose:hover{background:var(--hov);color:var(--tx)}
#uni-root .u-phd{padding:22px 20px 14px;display:flex;flex-direction:column;align-items:center;gap:8px;text-align:center;border-bottom:1px solid var(--line)}
#uni-root .u-phd h2{margin:4px 0 0;font-size:16px;font-weight:600}
#uni-root .u-phd .u-mut{font-size:12px}
#uni-root .u-pbody{padding:14px 20px 30px;display:flex;flex-direction:column;gap:14px}
#uni-root .u-ptabs{display:flex;gap:18px;padding:0 20px;border-bottom:1px solid var(--line)}
#uni-root .u-ptabs a{padding:10px 0;color:var(--tx2);font-weight:500;border-bottom:2px solid transparent;margin-bottom:-1px}
#uni-root .u-ptabs a.on{color:var(--tx);border-bottom-color:var(--blue)}
#uni-root .u-psec h4{margin:0 0 8px;font-size:11.5px;color:var(--tx3);text-transform:uppercase;letter-spacing:.05em;font-weight:600}
#uni-root .u-pacts{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}
#uni-root .u-rimg{display:block;filter:var(--rimg);object-fit:contain}
/* dashboard specifics */
#uni-root .u-dash{display:grid;grid-template-columns:300px minmax(0,1fr);min-height:100%}
#uni-root .u-dl{border-right:1px solid var(--line);background:var(--dl)}
#uni-root .u-dl>section{padding:16px 18px;border-bottom:1px solid var(--line)}
#uni-root .u-dr{min-width:0}
#uni-root .u-dr>section{padding:16px 20px;border-bottom:1px solid var(--line);min-width:0}
#uni-root .u-split{display:grid;grid-template-columns:1fr 1fr}
#uni-root .u-split>section{padding:16px 20px;min-width:0}#uni-root .u-split>section+section{border-left:1px solid var(--line)}
#uni-root .u-sh{display:flex;align-items:center;gap:10px;margin-bottom:12px;min-height:28px}
#uni-root .u-sh h3{margin:0;font-size:13.5px;font-weight:600;display:flex;align-items:center;gap:7px}
#uni-root .u-axl{position:absolute;font-size:10.5px;color:var(--tx3);white-space:nowrap;pointer-events:none;line-height:1}
#uni-root .u-sh .u-sp{flex:1}
#uni-root .u-mini{display:grid;grid-template-columns:auto 1fr auto auto auto;gap:8px 14px;align-items:center;font-size:12.5px}
#uni-root .u-mini .h{color:var(--tx3);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
#uni-root .u-mini .h.on{color:var(--blue)}
#uni-root .u-tiles{display:flex;gap:18px;overflow-x:auto;padding-bottom:4px}
#uni-root .u-tile{display:flex;flex-direction:column;align-items:center;gap:6px;width:74px;flex:none;text-align:center;font-size:11.5px;color:var(--tx2)}
#uni-root .u-tile .u-av{border-color:var(--tbd);box-shadow:inset 0 0 0 1px rgba(71,151,255,.25)}
#uni-root .u-tile span{max-width:74px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#uni-root .u-tile:hover span{color:var(--tx)}
#uni-root .u-lat{display:flex;gap:8px;flex-wrap:wrap}
#uni-root .u-lat span{display:flex;align-items:center;gap:6px;height:26px;padding:0 9px;border-radius:7px;background:var(--seg);font-size:12px;color:var(--tx2)}
#uni-root .u-lat b{color:var(--tx);font-weight:500}
#uni-root .u-gw{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center}
#uni-root .u-gw h2{margin:6px 0 0;font-size:15px;font-weight:600}
#uni-root .u-cnt{display:flex;align-items:center;justify-content:center;gap:6px;color:var(--blue);font-size:12.5px;margin-top:6px}
#uni-root .u-cnt span{display:flex;align-items:center;gap:4px}#uni-root .u-cnt em{flex:1;min-width:14px;border-top:1px dashed var(--cnt)}
/* topology */
#uni-root .u-topo{position:relative;background:radial-gradient(circle at 1px 1px,var(--dots) 1px,transparent 0) 0 0/22px 22px;border:1px solid var(--line);border-radius:12px;overflow:auto;min-height:620px}
#uni-root .u-topo svg.links{position:absolute;inset:0;pointer-events:none}
#uni-root .u-tn{position:absolute;display:flex;flex-direction:column;align-items:center;gap:5px;width:110px;margin-left:-55px;text-align:center;font-size:11.5px;color:var(--tx2);cursor:pointer}
#uni-root .u-tn b{color:var(--tx);font-weight:500;font-size:12px;max-width:110px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#uni-root .u-tn .u-av{width:44px;height:44px;border-radius:12px;background:var(--tnbg)}
#uni-root .u-tn.big .u-av{width:64px;height:64px;border-radius:14px;border-color:var(--tbd)}
#uni-root .u-tn.off{opacity:.45}
#uni-root .u-tn:hover .u-av{border-color:var(--blue)}
#uni-root .u-flow{stroke-dasharray:4 7;animation:uflow 1.2s linear infinite}
@keyframes uflow{to{stroke-dashoffset:-22}}
/* ports */
#uni-root .u-face{display:flex;align-items:center;gap:18px;padding:16px 20px;background:linear-gradient(180deg,var(--face1),var(--face2));border:1px solid var(--facebd);border-radius:12px}
#uni-root .u-port{display:flex;flex-direction:column;align-items:center;gap:6px;cursor:pointer}
#uni-root .u-port .sq{width:44px;height:36px;border-radius:5px;border:2px solid var(--psq);background:var(--psqbg);display:flex;align-items:flex-end;justify-content:center;padding-bottom:4px;position:relative}
#uni-root .u-port .sq:before{content:"";position:absolute;top:6px;left:12px;right:12px;height:8px;border:2px solid var(--psq2);border-bottom:0}
#uni-root .u-port.up .sq{border-color:var(--green);box-shadow:0 0 0 3px rgba(56,204,101,.12)}
#uni-root .u-port.sel .sq{outline:2px solid var(--blue);outline-offset:3px}
#uni-root .u-port small{font-size:11px;color:var(--tx2)}#uni-root .u-port b{font-size:11.5px;font-weight:500}
/* settings */
#uni-root .u-set{display:grid;grid-template-columns:250px minmax(0,1fr);min-height:100%}
#uni-root .u-sm{background:var(--smbg);border-right:1px solid var(--line);padding:14px 10px;display:flex;flex-direction:column;gap:2px}
#uni-root .u-sm a{display:flex;align-items:center;gap:10px;height:36px;padding:0 12px;border-radius:8px;color:var(--smtx)}
#uni-root .u-sm a:hover{background:var(--hov)}#uni-root .u-sm a.on{background:var(--smon);color:var(--smontx)}
#uni-root .u-sm a .u-i{color:var(--tx2)}#uni-root .u-sm a.on .u-i{color:var(--blue)}
#uni-root .u-sm hr{border:0;border-top:1px solid var(--line);margin:8px 6px}
#uni-root .u-sm h5{margin:8px 12px 4px;font-size:12.5px;color:var(--tx);font-weight:600}
#uni-root .u-sm .u-ver{margin:10px 12px 0;color:var(--tx2);font-size:12px}
#uni-root .u-sc{padding:18px 26px 50px;min-width:0;max-width:1240px}
#uni-root .u-form{display:grid;grid-template-columns:260px minmax(0,1fr);gap:0;border-top:1px solid var(--line)}
#uni-root .u-form>div{padding:11px 0;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:8px;min-width:0}
#uni-root .u-form>div:nth-child(odd){color:var(--formk)}
#uni-root .u-form .u-ro{color:var(--tx)}
#uni-root .u-radio{display:inline-flex;align-items:center;gap:6px;margin-right:16px;color:var(--tx2)}
#uni-root .u-radio i{width:15px;height:15px;border-radius:50%;border:1.5px solid var(--radbd);display:inline-block}
#uni-root .u-radio.on{color:var(--tx)}#uni-root .u-radio.on i{border:4.5px solid var(--blue)}
#uni-root .u-tog{display:inline-flex;align-items:center;width:34px;height:20px;border-radius:10px;background:var(--togbg);padding:2px}
#uni-root .u-tog i{width:16px;height:16px;border-radius:50%;background:var(--togk)}
#uni-root .u-tog.on{background:var(--blue)}#uni-root .u-tog.on i{margin-left:14px;background:#fff}
#uni-root .u-sec-h{display:flex;align-items:center;gap:10px;margin:22px 0 10px}
#uni-root .u-sec-h h2{margin:0;font-size:15px;font-weight:600}
#uni-root .u-na{color:var(--tx3);font-style:italic}
`;
}
