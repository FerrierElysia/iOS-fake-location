'use strict';
const $=id=>document.getElementById(id);
const glyphs={
 down:'M6 9l6 6 6-6',close:'M6 6l12 12M6 18L18 6',plus:'M5 12h14M12 5v14',minus:'M5 12h14',
 activity:'M2 12h5l3-8 4 16 3-8h5',shield:'M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M8.5 11.5l2.5 2.5 5-5',
 settings:'M4 7h7m4 0h5M4 17h3m4 0h9M15 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
 search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',arrow:'M4 12h16m-6-6 6 6-6 6',
 layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
 fit:'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 hand:'M6 13V6a1.6 1.6 0 0 1 3.2 0v5-7a1.6 1.6 0 0 1 3.2 0v7-6a1.6 1.6 0 0 1 3.2 0v6-4a1.6 1.6 0 0 1 3.2 0v8q0 6-6 6h-1q-4 0-6-4L3 12q-1-3 2-2z',
 pin:'M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13zM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 pen:'M4 15L16 3l5 5-12 12-6 1zM13 6l5 5',nodes:'M3 16h5v5H3zM16 3h5v5h-5zM8 18h3q2 0 2-2V8q0-3 3-3',
 undo:'M9 4L3 10l6 6M3 10h12a5 5 0 0 1 0 10h-2',trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 folder:'M3 5h7l2 3h9v12H3z',route:'M7 6a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M22 18a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M7 6h9a3 3 0 0 1 0 6H8a3 3 0 0 0 0 6h9',
 save:'M4 3h13l4 4v14H4zM8 3v6h8V3M8 21v-8h9v8',import:'M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5',
 export:'M4 15v5h16v-5M12 15V3m-5 5 5-5 5 5',play:'M7 4l13 8-13 8z',pause:'M7 5h3v14H7zM15 5h3v14h-3z',stop:'M5 5h14v14H5z',
 reset:'M4 4v6h6M4 10a8 8 0 1 1 2 8',
 run:'M17 4a1.6 1.6 0 1 1-3.2 0A1.6 1.6 0 1 1 17 4M5 10l3-3 5 1 3 4h5M13 8l-3 6 5 2 1 5M10 14l-3 5H3',
 bike:'M9 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0M23 16a4 4 0 1 1-8 0 4 4 0 1 1 8 0M5 16l4-8h7l-4 8H5M19 16l-4-12h-3M7 6h4',
 car:'M3 11l3-6h12l3 6v7H3zM3 11h18M6 14h2m8 0h2M5 18v2m14-2v2'
};
function icon(name){return '<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" fill="'+(['play','pause','stop'].includes(name)?'currentColor':'none')+'" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+glyphs[name]+'"/></svg>'}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
