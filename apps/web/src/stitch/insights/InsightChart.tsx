import {useRef} from 'react';
import {VStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Text} from '@astryxdesign/core/Text';
import type {InsightCard} from '../../api';
export function InsightPlot({item, full = false}: {item: Pick<InsightCard,'preview'|'columns'|'row_count'> & {record: Pick<InsightCard['record'],'chart'>}; full?: boolean}) {
  const ref = useRef<SVGSVGElement>(null),
    {preview, record} = item;
  if (!preview.length)
    return (
      <Text type="supporting">
        {record.chart.kind === 'table'
          ? 'Table snapshot'
          : item.row_count
            ? 'Chart preview unavailable'
            : 'No rows returned'}
      </Text>
    );
  const w = 400,
    h = 170,
    gutter = 18,
    span = w - gutter * 2,
    slot = span / preview.length;
  const max = Math.max(0, ...preview.map((p) => p[1])),
    min = Math.min(0, ...preview.map((p) => p[1]));
  const y = (n: number) => h - 32 - ((n - min) / (max - min || 1)) * (h - 50);
  const x = (i: number) => gutter + (i + 0.5) * slot;
  const label = item.columns[record.chart.measure] + ' by ' + item.columns[record.chart.category];
  function download() {
    const el = ref.current;
    if (!el) return;
    const copy = el.cloneNode(true) as SVGSVGElement;
    copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    copy.setAttribute('width', String(w));
    copy.setAttribute('height', String(h));
    for (const name of ['--stitch-chart-blue', '--color-text-secondary', '--color-border'])
      copy.style.setProperty(name, getComputedStyle(el).getPropertyValue(name));
    const url = URL.createObjectURL(
      new Blob([new XMLSerializer().serializeToString(copy)], {type: 'image/svg+xml'}),
    );
    const a = document.createElement('a');
    a.href = url;
    a.download = 'insight-chart.svg';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return (
    <VStack gap={2} style={{width: '100%'}}>
      <svg ref={ref} role="img" aria-label={label} width="100%" viewBox={'0 0 ' + w + ' ' + h}>
        <title>{label}</title>
        <line x1={gutter} x2={w - gutter} y1={y(0)} y2={y(0)} stroke="var(--color-border)" />
        {record.chart.kind === 'line' && (
          <polyline
            fill="none"
            stroke="var(--stitch-chart-blue)"
            strokeWidth="3"
            points={preview.map((p, i) => x(i) + ',' + y(p[1])).join(' ')}
          />
        )}
        {preview.map(([name, value], i) => (
          <g key={i}>
            <title>
              {name} · {value}
            </title>
            {record.chart.kind === 'line' ? (
              <circle cx={x(i)} cy={y(value)} r="4" fill="var(--stitch-chart-blue)" />
            ) : (
              <rect
                x={x(i) - slot * 0.32}
                width={slot * 0.64}
                y={Math.min(y(value), y(0))}
                height={Math.abs(y(value) - y(0))}
                rx="4"
                fill="var(--stitch-chart-blue)"
                opacity={0.45 + (0.55 * (i + 1)) / preview.length}
              />
            )}
            {full && (
              <text
                x={x(i)}
                y={h - 10}
                textAnchor="middle"
                fill="var(--color-text-secondary)"
                fontSize="10"
              >
                {name.slice(0, Math.max(3, Math.floor(slot / 6)))}
              </text>
            )}
          </g>
        ))}
      </svg>
      {full && <Button size="sm" label="Export visualization" onClick={download} />}
    </VStack>
  );
}
