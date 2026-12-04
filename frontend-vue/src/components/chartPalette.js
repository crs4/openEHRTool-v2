// Colors shared by the dashboard charts: they follow the tool's own palette
// (the sidebar green and the dark blue) instead of the chart.js defaults.
export const CHART_PALETTE = [
  '#1e5696',
  '#bad489',
  '#f6c26b',
  '#d98880',
  '#6fa8dc',
  '#b7ddd2',
  '#7f6c99',
  '#a2a2a2',
];

// one color per slice, cycling when a chart has more slices than colors
export function colorsFor(count) {
  return Array.from({ length: count }, (_, i) => CHART_PALETTE[i % CHART_PALETTE.length]);
}

export function withAlpha(color, alpha) {
  const hex = color.replace('#', '');
  const value = hex.length === 3 ? hex.split('').map((c) => c + c).join('') : hex;
  const r = parseInt(value.slice(0, 2), 16);
  const g = parseInt(value.slice(2, 4), 16);
  const b = parseInt(value.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}
