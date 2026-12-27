import { ART, BELT_COLORS } from './data.js';

export function Pixel({ name, size = 3, pal = {}, cls = '' }) {
  const art = ART[name];
  if (!art) return null;
  const colors = { ...art.pal, ...pal };
  const rows = art.rows;
  const w = Math.max(...rows.map((r) => r.length));
  const h = rows.length;
  const rects = [];
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) {
      const ch = row[x];
      if (colors[ch]) rects.push(<rect key={y + '-' + x} x={x} y={y} width="1.06" height="1.06" fill={colors[ch]} />);
    }
  });
  return (
    <svg className={'pxart ' + cls} viewBox={`0 0 ${w} ${h}`} width={Math.round(w * size)} height={Math.round(h * size)}
      shapeRendering="crispEdges" aria-hidden="true" focusable="false">
      {rects}
    </svg>
  );
}

export function BeltIcon({ belt, width = 62 }) {
  const c = BELT_COLORS[belt] || '#fff';
  const outline = belt === 'black' ? '#f5f5ff' : '#000';
  return (
    <svg viewBox="0 0 72 34" width={width} height={Math.round(width * 34 / 72)} aria-hidden="true" shapeRendering="crispEdges">
      <rect x="2" y="11" width="68" height="12" fill={c} stroke={outline} strokeWidth="3" />
      <rect x="26" y="6" width="20" height="22" fill="#000" stroke={outline} strokeWidth="2" />
      <rect x="31" y="11" width="10" height="12" fill={c} stroke={outline} strokeWidth="2" />
    </svg>
  );
}
