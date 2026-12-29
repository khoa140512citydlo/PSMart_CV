// Local, consistent 24-unit strokes. Names are internal constants only.
const strokes = {
  scan:'M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3M8 21H5a2 2 0 0 1-2-2v-3M3 12h18',
  compare:'M12 2v20M8 5H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h4M16 5h4a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-4',
  chart:'M3 3v18h18M8 16v-5m5 5V5m5 11V8',
  'arrow-up':'M12 20V4m-7 7 7-7 7 7','arrow-down':'M12 4v16m-7-7 7 7 7-7',
  next:'m9 5 7 7-7 7',prev:'m15 5-7 7 7 7','chevron-down':'m6 9 6 6 6-6',up:'m6 15 6-6 6 6',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  upload:'M12 16V3M7 8l5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  camera:'M4 6h3l2-3h6l2 3h3a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2M16 13a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  external:'M14 3h7v7m0-7L10 14m0-10H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-5',
  image:'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2M4 17l5-5 4 4 3-3 5 5M16 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
  gallery:'M4 8H3a1 1 0 0 0-1 1v10q0 2 2 2h12M8 3h12q2 0 2 2v10q0 2-2 2H8q-2 0-2-2V5q0-2 2-2M6 14l4-4 4 4 3-3 5 5M17 7h.01',
  close:'M6 6l12 12M6 18 18 6',check:'m5 12 4 4L19 6',minus:'M5 12h14',plus:'M5 12h14M12 5v14',
  expand:'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5',shrink:'M8 3v5H3m13-5v5h5M3 16h5v5m13-5h-5v5',
  fit:'M8 3H3v5m13-5h5v5M3 16v5h5m13-5v5h-5M7 8h10v8H7z',
  focus:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 1v6m0 10v6M1 12h6m10 0h6',
  cpu:'M6 5h12a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1m3 4h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
  timer:'M20 14a8 8 0 1 1-16 0 8 8 0 1 1 16 0M10 2h4m-2 12 3-4m3-2 2-2',
  sliders:'M4 7h5m4 0h7M4 17h10m4 0h2M13 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  sort:'M8 20V4L4 8m12-4v16l4-4',search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 11v5m0-9h.01',
  help:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 4.5 2.6Q12 12 12 14m0 3h.01',
  undo:'M3 10h11a6 6 0 0 1 6 6v3M9 4l-6 6 6 6',grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  eye:'M2 12C7 2 17 2 22 12 17 22 7 22 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hidden:'M3 3l18 18M10 5c5-1 9 2 12 7l-3 4M5 8l-3 4q5 9 13 6',
  flag:'M5 22V4c5-4 9 4 15 0v10c-6 4-10-4-15 0',
  layers:'M12 3 2 8l10 5 10-5-10-5ZM2 12l10 5 10-5M2 16l10 5 10-5',
  swap:'M3 8h17l-4-4m5 12H4l4 4',
};
export function icon(name, size=19) {
  return `<svg class="ui-icon" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${strokes[name] || ''}"/></svg>`;
}
