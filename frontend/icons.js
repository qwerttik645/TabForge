const paths={
 folder:'M3 19V5h7l2 3h9v11z M3 12h18',
 save:'M4 3h13l4 4v14H4z M8 3v6h8V3 M8 21v-8h9v8',
 upload:'M4 15v5h16v-5 M12 15V3m-5 5 5-5 5 5',
 import:'M4 15v5h16v-5 M12 3v12m-5-5 5 5 5-5',
 gear:'M10 3h4l.6 2.4 2 .9 2.4-.8 2 3.5-1.8 1.7v2.6L21 15l-2 3.5-2.4-.8-2 .9L14 21h-4l-.6-2.4-2-.9-2.4.8L3 15l1.8-1.7v-2.6L3 9l2-3.5 2.4.8 2-.9z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 wave:'M2 10v4m4-8v12m4-16v20m4-15v10m4-13v16m4-10v4',
 sliders:'M3 6h4m4 0h10M3 12h10m4 0h4M3 18h4m4 0h10M7 4h4v4H7zM13 10h4v4h-4zM7 16h4v4H7z',
 spark:'M10 3 12 10 19 12 12 14 10 21 8 14 1 12 8 10zM19 2v6m-3-3h6',
 minus:'M5 12h14',plus:'M5 12h14M12 5v14',fit:'M3 5v14M21 5v14M6 12h12m-9-3-3 3 3 3m6-6 3 3-3 3',
 tab:'M3 5h18M3 10h18M3 15h18M3 20h18M8 3v19',
 neck:'M2 6h20v12H2zM2 12h20M8 6v12m7-12v12',
 undo:'M9 5 3 11l6 6M3 11h11q7 0 7 8',redo:'M15 5l6 6-6 6M21 11H10q-7 0-7 8',
 play:'M6 3 20 12 6 21z',pause:'M6 4h4v16H6zM14 4h4v16h-4z',
 home:'M5 4v16M19 4 8 12l11 8z', stop:'M5 5h14v14H5z',
 loop:'M3 11V9q0-3 3-3h14m-4-4 4 4-4 4M21 13v2q0 3-3 3H4m4 4-4-4 4-4',
 volume:'M3 9h4l5-5v16l-5-5H3z M16 9q3 3 0 6m3-9q6 6 0 12',
 trash:'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3'
}
export const icon=k=>'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[k]+'"/></svg>'
document.querySelectorAll('[data-i]').forEach(x=>x.insertAdjacentHTML('afterbegin',icon(x.dataset.i)))
