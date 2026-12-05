(function(){
'use strict';
const P={
coin:'<circle cx="12" cy="12" r="9" fill="none"/><circle cx="12" cy="12" r="6.3" fill="none"/><path d="M15.2 8.8c-.7-.7-1.7-1-3-1-1.6 0-2.6.7-2.6 1.8s1 1.7 2.5 2l.8.2c1.6.4 2.4 1 2.4 2s-1.2 2-3 2c-1.3 0-2.4-.5-3.2-1.3M12 5.5v13"/>',
gift:'<path d="M3 10h18v11H3zM2 6h20v4H2zM12 6v15M12 6H7.5a2.5 2.5 0 110-5C11 1 12 6 12 6Zm0 0h4.5a2.5 2.5 0 100-5C13 1 12 6 12 6Z"/>',
trophy:'<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 01-10 0V4ZM7 6H3v2a4 4 0 004 4m10-6h4v2a4 4 0 01-4 4"/>',
bot:'<rect x="4" y="7" width="16" height="13" rx="3"/><path d="M12 3v4M9 12h.01M15 12h.01M9 16h6M2 12v3m20-3v3"/>',
phone:'<path d="M7 3h10v18H7zM10 6h4M11 18h2"/>',
users:'<path d="M16 20v-1a4 4 0 00-4-4H7a4 4 0 00-4 4v1M9.5 11a3.5 3.5 0 100-7 3.5 3.5 0 000 7ZM17 11a3 3 0 100-6m1 10a4 4 0 013 4v1"/>',
chat:'<path d="M4 5h16v12H9l-5 4zM8 9h8M8 13h5"/>',
mail:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/>',
zap:'<path d="m13 2-9 12h7l-1 8 10-13h-7z"/>',
group:'<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M3 20v-1a6 6 0 0112 0v1M16 15a5 5 0 015 5"/>',
megaphone:'<path d="M3 11v2a2 2 0 002 2h2l10 5V4L7 9H5a2 2 0 00-2 2ZM7 15l2 6h4l-2-4M17 9l4-2v10l-4-2"/>',
star:'<path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1-5.4-2.9-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
ban:'<circle cx="12" cy="12" r="9"/><path d="m6 6 12 12"/>',
ticket:'<path d="M3 7a2 2 0 002-2h14a2 2 0 002 2v3a2 2 0 000 4v3a2 2 0 00-2 2H5a2 2 0 00-2-2v-3a2 2 0 000-4zM12 8v2m0 4v2"/>',
pin:'<path d="M8 3h8l-1 6 3 3v2H6v-2l3-3-1-6zM12 14v7"/>',
lock:'<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/>',
shield:'<path d="M12 3 20 6v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4"/>',
mobile:'<rect x="6" y="2" width="12" height="20" rx="2"/><path d="M10 5h4M11 18h2"/>',
desktop:'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8m-4-4v4"/>',
close:'<path d="m6 6 12 12M18 6 6 18"/>',
plus:'<path d="M12 5v14M5 12h14"/>',
send:'<path d="m22 2-7 20-4-9-9-4zM22 2 11 13"/>',
search:'<circle cx="10.8" cy="10.8" r="7.3"/><path d="m16.2 16.2 5 5"/>',
settings:'<circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.6a8 8 0 01-1.5.9l-.3 1.8h-2.8l-.3-1.8a8 8 0 01-1.5-.9l-1.7.6-1.4-2.4 1.4-1.1a7 7 0 010-1.8l-1.4-1.1 1.4-2.4 1.7.6a8 8 0 011.5-.9l.3-1.8h2.8l.3 1.8a8 8 0 011.5.9l1.7-.6 1.4 2.4-1.4 1.1a7 7 0 010 1.8Z"/>',
camera:'<path d="M4 7h3l2-3h6l2 3h3a2 2 0 012 2v10H2V9a2 2 0 012-2Z"/><circle cx="12" cy="13" r="3.5"/>',
paperclip:'<path d="m8 12.5 6.5-6.5a3.5 3.5 0 015 5l-8.2 8.2a5 5 0 01-7.1-7.1l8.1-8.1"/>',
mic:'<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v4m-4 0h8"/>',
video:'<rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10 5-3v10l-5-3z"/>',
music:'<path d="M9 18V5l12-2v13M9 18a3 3 0 11-6 0 3 3 0 016 0zm12-2a3 3 0 11-6 0 3 3 0 016 0z"/>',
home:'<path d="m3 11 9-8 9 8v10h-6v-6H9v6H3z"/>',
profile:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0116 0"/>',
archive:'<path d="M3 7h18v13H3zM2 4h20v3H2zM9 11h6"/>',
menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
check:'<path d="m5 12 4 4L19 6"/>',
qr:'<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM19 14h2v2h-2zM19 19h2v2h-2zM14 19h2v2h-2z"/>',
refresh:'<path d="M20 7v5h-5M4 17v-5h5M5.5 9A7 7 0 0118 6l2 6M4 12l2 6a7 7 0 0012.5-3"/>',
bell:'<path d="M18 9a6 6 0 00-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4"/>',
giftbox:'<path d="M4 10h16v10H4zM3 7h18v3H3zM12 7v13M12 7H8a2 2 0 110-4c3 0 4 4 4 4Zm0 0h4a2 2 0 100-4c-3 0-4 4-4 4Z"/>'
};
function svg(name,size){const body=P[name]||P.star;const n=Math.max(12,Math.min(64,Number(size)||20));return '<svg class="werw-icon" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+body+'</svg>'}
const style=document.createElement('style');style.textContent='.werw-icon{display:inline-block;vertical-align:-.2em;flex:none}';document.head.appendChild(style);
window.WerwIcons=Object.freeze({svg,has:name=>Object.prototype.hasOwnProperty.call(P,name)});
})();