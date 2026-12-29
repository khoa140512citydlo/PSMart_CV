const art={
 clock:'M3 12a9 9 0 1 0 2-5.7L3 8M3 3v5h5M12 7v5l3 2',
 save:'M5 3h12l4 4v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM8 3v6h8V3M7 21v-7h10v7',
 trash:'M3 6h18M10 10v7m4-7v7M5 6l1 14q0 1 2 1h8q2 0 2-1l1-14M9 6V3h6v3',
 print:'M6 8V3h12v5M6 17H3V9h18v8h-3M6 14h12v7H6zM17 11h1',
 store:'M3 8h18M4 8v13h16V8M2 8l3-5h14l3 5M5 11h14M6 15h12M8 15v-3m5 3v-3m3 3v-3M6 18h12',
 arrow:'M4 12h16M14 6l6 6-6 6',back:'M20 12H4M10 6l-6 6 6 6',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM8 3v4m8-4v4M3 10h18',
 copy:'M9 7h11v14H9zM15 4V3H4v13h2',
};
export const glyph=(name,size=19)=>`<svg width="${size}" height="${size}" class="ui-icon" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${art[name]}"/></svg>`;
