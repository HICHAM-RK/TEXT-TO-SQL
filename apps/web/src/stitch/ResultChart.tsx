import {useState} from 'react';
import {VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import type {QueryResultPage} from '../api';
import {chartPoints} from './chart-data';

const format = new Intl.NumberFormat(undefined, {maximumSignificantDigits: 17});

export function ResultChart({page}: {page: QueryResultPage | null}) {
  const [selected, setSelected] = useState<number | null>(null);
  const points = chartPoints(page);
  if (!page || !points.length) return null;
  const minimum = Math.min(0, ...points.map(point => point.value));
  const maximum = Math.max(0, ...points.map(point => point.value));
  const span = (maximum - minimum) || 1;
  const position = (value: number) => 204 - ((value - minimum) / span) * 168;
  const baseline = position(0);
  const step = 560 / points.length;
  const selectedPoint = selected === null ? undefined : points[selected];

  return <VStack gap={1} aria-label="Query result visualization">
    <svg viewBox="0 0 640 244" role="group" aria-label={`${page.columns[1]} by ${page.columns[0]}`}
      style={{width: '100%', height: 'auto', color: 'var(--color-text-secondary)'}}>
      {[0, 0.5, 1].map(fraction => {
        const y = 204 - fraction * 168;
        return <g key={fraction} aria-hidden="true">
          <line x1="62" x2="630" y1={y} y2={y} stroke="var(--color-border)" />
          <text x="54" y={y + 4} textAnchor="end" fill="currentColor" fontSize="12">
            {format.format(minimum + span * fraction)}
          </text>
        </g>;
      })}
      {points.map((point, index) => {
        const x = 64 + index * step;
        const top = Math.min(position(point.value), baseline);
        const height = Math.abs(position(point.value) - baseline);
        const value = format.format(point.value);
        const labelLimit = Math.max(2, Math.floor(step / 8));
        const label = point.label.length > labelLimit ? point.label.slice(0, labelLimit - 1) + '…' : point.label;
        return <g key={index}>
          <title>{point.label}: {value}</title>
          <rect x={x} y="14" width={step} height="222" fill="transparent" />
          <rect x={x + step * .06} y={top} width={step * .88} height={height} rx="4"
            fill={selected === index ? 'var(--stitch-chart-blue)' : 'var(--stitch-blue)'} />
          {value.length * 8 < step && <text x={x + step / 2} y={point.value < 0 ? position(point.value) + 13 : top - 8} textAnchor="middle" fill="currentColor" fontSize="13">{value}</text>}
          <foreignObject x={x} y="12" width={step} height="231">
            <button type="button" aria-label={point.label} aria-pressed={selected === index}
              onClick={() => setSelected(index)}
              style={{display: 'flex', justifyContent: 'center', alignItems: 'flex-end',
                paddingBottom: 'var(--spacing-2)', width: '100%', height: '100%',
                background: 'transparent', border: 0, color: 'inherit', cursor: 'pointer'}}>
              {label}
            </button>
          </foreignObject>
        </g>;
      })}
    </svg>
    {selectedPoint && <Text type="supporting" role="status">{selectedPoint.label}: {format.format(selectedPoint.value)}</Text>}
    {(page.has_more || page.offset > 0) && <Text type="supporting">Chart shows this result page only.</Text>}
  </VStack>;
}
