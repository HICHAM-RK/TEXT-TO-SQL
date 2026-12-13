import {useMemo, useState} from 'react';
import {graphlib, layout} from '@dagrejs/dagre';
import {
  Background,
  Handle,
  Panel,
  Position,
  ReactFlow,
  useReactFlow,
  useViewport,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {VStack, HStack} from '@astryxdesign/core/Layout';
import {Button} from '@astryxdesign/core/Button';
import {Icon} from '@astryxdesign/core/Icon';
import {Text} from '@astryxdesign/core/Text';
import {
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Ellipsis,
  LayoutGrid,
  Maximize2,
  Minus,
  Plus,
  Table2,
} from 'lucide-react';
import type {CsvSourceResponse} from '../api';
import {mono, surface} from './schemaStyles';
import {observedCardinality, type Link} from './relationshipDetails';
import {stitchTokens} from './tokens';

export type Relation = CsvSourceResponse['catalog']['relations'][number];
const floating = {...surface, boxShadow: 'var(--schema-shadow)', padding: 'var(--spacing-1)'};
const tones = ['blue', 'sage', 'peach'];
type TableNode = Node<
  {
    table: Relation;
    tone: string;
    active: boolean;
    connected: boolean;
    collapsed: boolean;
    toggle: () => void;
    inspect: () => void;
    search: string;
  },
  'relation'
>;

function RelationNode({data}: NodeProps<TableNode>) {
  const {table, tone, active, connected, collapsed, search} = data;
  const highlight = search && table.name.toLowerCase().includes(search);
  return (
    <VStack
      gap={0}
      style={{
        ...surface,
        width: 'var(--schema-node)',
        outline: active
          ? '0.125rem solid var(--stitch-icon-blue)'
          : connected
            ? 'thin solid var(--stitch-chart-blue)'
            : undefined,
      }}
    >
      <Handle type="target" position={Position.Left} style={{opacity: 0}} />
      <HStack
        gap={1}
        vAlign="center"
        style={{
          background: highlight ? stitchTokens.colors.butter : `var(--workspace-card-${tone})`,
          borderRadius: collapsed ? 'inherit' : 'var(--radius-container) var(--radius-container) 0 0',
          borderBottom: 'var(--stitch-border)',
          padding: 'var(--spacing-1) var(--spacing-2)',
        }}
      >
        <Icon icon={Table2} size="sm" />
        <Text weight="medium" style={{...mono, flex: 1}}>
          {table.name}
        </Text>
        <Button
          isIconOnly
          size="sm"
          style={{width: '1.5rem', height: '1.75rem', padding: 0}}
          label={`${collapsed ? 'Expand' : 'Collapse'} ${table.name}`}
          variant="ghost"
          icon={<Icon icon={collapsed ? ChevronRight : ChevronDown} size="sm" />}
          onClick={data.toggle}
        />
        <Button
          isIconOnly
          size="sm"
          style={{width: '1.5rem', height: '1.75rem', padding: 0}}
          label={`Inspect ${table.name}`}
          variant="ghost"
          icon={<Icon icon={Ellipsis} size="sm" />}
          onClick={data.inspect}
        />
      </HStack>
      {!collapsed && (
        <VStack gap={0} style={{padding: 'var(--spacing-1) var(--spacing-3)'}}>
          {table.fields.map((field, i) => (
            <HStack
              key={field.name}
              gap={2}
              hAlign="between"
              vAlign="center"
              style={{
                paddingBlock: 'var(--spacing-1)',
                borderTop: i ? 'var(--stitch-border)' : undefined,
                background:
                  search && field.name.toLowerCase().includes(search)
                    ? stitchTokens.colors.butter
                    : undefined,
              }}
            >
              <Text style={mono}>{field.name}</Text>
              <Text type="supporting" style={mono}>
                {field.data_type.toLowerCase()}
              </Text>
            </HStack>
          ))}
        </VStack>
      )}
      <Handle type="source" position={Position.Right} style={{opacity: 0}} />
    </VStack>
  );
}
const nodeTypes = {relation: RelationNode};

function MapTools({
  arrange,
  collapsed,
  toggle,
}: {
  arrange: () => void;
  collapsed: boolean;
  toggle: () => void;
}) {
  const flow = useReactFlow();
  const {zoom} = useViewport();
  return (
    <Panel position="bottom-left" style={{maxWidth: 'calc(100% - 2rem)'}}>
      <HStack gap={1} vAlign="center" wrap="wrap" style={floating}>
        <Button
          label="Zoom out"
          size="sm"
          variant="ghost"
          isIconOnly
          icon={<Icon icon={Minus} size="sm" />}
          onClick={() => void flow.zoomOut()}
        />
        <Text type="supporting">{Math.round(zoom * 100)}%</Text>
        <Button
          label="Zoom in"
          size="sm"
          variant="ghost"
          isIconOnly
          icon={<Icon icon={Plus} size="sm" />}
          onClick={() => void flow.zoomIn()}
        />
        <Button
          label="Fit"
          size="sm"
          variant="ghost"
          icon={<Icon icon={Maximize2} size="sm" />}
          onClick={() => void flow.fitView({padding: '8%', maxZoom: 1})}
        />
        <Button
          label="Auto layout"
          size="sm"
          variant="ghost"
          icon={<Icon icon={LayoutGrid} size="sm" />}
          onClick={arrange}
        />
        <Button
          label={collapsed ? 'Expand all' : 'Collapse all'}
          size="sm"
          variant="ghost"
          icon={<Icon icon={ChevronsUpDown} size="sm" />}
          onClick={toggle}
        />
      </HStack>
    </Panel>
  );
}

function place(tables: Relation[], links: Link[], collapsed: Set<string>) {
  const graph = new graphlib.Graph().setGraph({rankdir: 'LR', nodesep: 50, ranksep: 72});
  tables.forEach((t) =>
    graph.setNode(t.name, {width: 206, height: collapsed.has(t.name) ? 48 : 56 + t.fields.length * 32}),
  );
  links.forEach((l) => graph.setEdge(l.left_relation, l.right_relation, {}));
  if (!links.length) {
    const columns = Math.ceil(Math.sqrt(tables.length));
    const stride = Math.max(...tables.map((t) => graph.node(t.name).height)) + 50;
    return tables.map((_, i) => ({x: (i % columns) * 260, y: Math.floor(i / columns) * stride}));
  }
  layout(graph);
  return tables.map((t) => {
    const {x, y, width, height} = graph.node(t.name);
    return {x: x - width / 2, y: y - height / 2};
  });
}

export function SchemaMap({
  tables,
  links,
  selected,
  inspect,
  selectedLink,
  inspectLink,
  search,
}: {
  tables: Relation[];
  links: Link[];
  selected?: string;
  inspect: (name: string) => void;
  selectedLink?: string;
  inspectLink: (id: string, trigger: SVGElement) => void;
  search: string;
}) {
  const [collapsed, setCollapsed] = useState(new Set<string>());
  const [revision, setRevision] = useState(0);
  const [geometry, setGeometry] = useState<TableNode[]>([]);
  const positions = useMemo(() => place(tables, links, collapsed), [tables, links, collapsed]);
  const edges: Edge[] = links.map((l) => {
    const active = selectedLink === l.proposal_id || selected === l.left_relation || selected === l.right_relation;
    const cardinality = observedCardinality(l);
    return {
      id: l.proposal_id,
      source: l.left_relation,
      target: l.right_relation,
      label: cardinality ?? '?',
      labelStyle: {fill: 'var(--color-text-primary)'},
      labelBgStyle: {fill: 'var(--color-background-surface)'},
      ariaLabel: `${l.manual ? "Approved manual mapping" : "Approved inference"}: ${l.left_relation}.${l.left_field} to ${l.right_relation}.${l.right_field}. ${cardinality ? `Observed cardinality ${cardinality.replaceAll('*', 'many').replace(':', ' to ')}` : 'Cardinality unknown'}`,
      domAttributes: {
        onKeyDown: (event) => {
          if (event.key !== 'Enter' && event.key !== ' ') return;
          event.preventDefault();
          event.stopPropagation();
          inspectLink(l.proposal_id, event.currentTarget);
        },
      },
      style: {
        stroke: active ? stitchTokens.colors['chart-1'] : stitchTokens.colors['border-control'],
        strokeWidth: 1.6,
      },
    };
  });
  const nodes: TableNode[] = tables.map((table, i) => ({
    ...geometry[i],
    id: table.name,
    type: 'relation',
    position: geometry[i]?.position ?? positions[i],
    ariaLabel: `Table ${table.name}`,
    data: {
      table,
      tone: tones[i % tones.length],
      search,
      active: selected === table.name,
      connected: edges.some(
        (e) =>
          (e.source === selected && e.target === table.name) ||
          (e.target === selected && e.source === table.name),
      ),
      collapsed: collapsed.has(table.name),
      inspect: () => inspect(table.name),
      toggle: () => {
        const next = new Set(collapsed);
        if (next.has(table.name)) next.delete(table.name);
        else next.add(table.name);
        setCollapsed(next);
      },
    },
  }));
  const allCollapsed = collapsed.size === tables.length;
  return (
    <ReactFlow<TableNode>
      key={revision}
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      nodesConnectable={false}
      deleteKeyCode={null}
      minZoom={0.03}
      fitView
      fitViewOptions={{maxZoom: 1, padding: '8%'}}
      onEdgeClick={(event, edge) => {
        if (event.currentTarget instanceof SVGElement) inspectLink(edge.id, event.currentTarget);
      }}
      onNodeClick={(event, node) => {
        if (!(event.target instanceof Element && event.target.closest('button'))) inspect(node.id);
      }}
      onNodesChange={(changes) =>
        setGeometry((previous) => changes.applyTo(previous.length ? previous : nodes))
      }
    >
      <Background gap={20} size={2} color="var(--schema-dot)" bgColor={stitchTokens.colors.paper} />
      <Panel position="top-left">
        <HStack
          style={{
            ...surface,
            borderRadius: 'var(--radius-full)',
            padding: 'var(--spacing-2) var(--spacing-3)',
          }}
        >
          <Text type="supporting">
            {tables.length} {tables.length === 1 ? 'table' : 'tables'} · {links.length} approved{' '}
            {links.length === 1 ? 'link' : 'links'}
          </Text>
        </HStack>
      </Panel>
      <MapTools
        collapsed={allCollapsed}
        arrange={() => {
          setGeometry([]);
          setRevision(revision + 1);
        }}
        toggle={() => {
          setCollapsed(new Set(allCollapsed ? [] : tables.map((t) => t.name)));
          setGeometry([]);
          setRevision(revision + 1);
        }}
      />
    </ReactFlow>
  );
}
