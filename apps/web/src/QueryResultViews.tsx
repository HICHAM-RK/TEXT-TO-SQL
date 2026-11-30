import {Banner} from '@astryxdesign/core/Banner';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {Icon} from '@astryxdesign/core/Icon';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Pagination} from '@astryxdesign/core/Pagination';
import {
  Table,
  TableBody,
  TableCell,
  TableHeader,
  TableHeaderCell,
  TableRow,
} from '@astryxdesign/core/Table';
import {Heading} from '@astryxdesign/core/Text';
import {Token} from '@astryxdesign/core/Token';

import {ArrowDownTrayIcon} from '@heroicons/react/24/outline';

import {reviewedQueryExportUrl} from './api';
import type {QueryResultPage, ReviewedQueryResponse} from './api';
import {RESULT_PAGE_SIZE, WORKSPACE_ID} from './useCsvJourney';

export function ResultsView({
  query,
  page,
  error,
  onPageChange,
}: {
  query: ReviewedQueryResponse;
  page: QueryResultPage | null;
  error: string | null;
  onPageChange: (page: number) => Promise<void>;
}) {
  const summary = query.result_summary;
  if (page == null) {
    const hasFailed = query.session.state === 'failed';
    const hasSucceeded = query.session.state === 'succeeded';
    return (
      <Banner
        status={hasFailed || error != null ? 'error' : 'info'}
        title={
          hasFailed
            ? 'Execution failed safely'
            : hasSucceeded
              ? 'Result rows are unavailable'
              : 'No execution result yet'
        }
        description={
          hasFailed
            ? 'No result rows were retained. Prepare a new Query Session before another attempt.'
            : hasSucceeded
              ? `${summary?.display_summary ?? 'The execution completed.'} ${error ?? 'Complete rows are no longer held by this process.'}`
              : 'Approve the exact validated candidate to run it once.'
        }
      />
    );
  }
  return (
    <VStack gap={4}>
      <Banner
        status="success"
        title="Executed within the approved bounds"
        description={
          summary?.display_summary ??
          `The exact approved SQL ran once and returned ${page.total_row_count} rows.`
        }
        endContent={
          <Button
            label="Download safe CSV"
            variant="secondary"
            size="sm"
            icon={<Icon icon={ArrowDownTrayIcon} size="sm" />}
            href={reviewedQueryExportUrl(WORKSPACE_ID, query.session.session_id)}
          />
        }
      />
      <Table density="compact" dividers="grid">
        <TableHeader>
          <TableRow>
            {page.columns.map((column) => (
              <TableHeaderCell key={column}>{columnLabel(column)}</TableHeaderCell>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {page.rows.map((row, rowIndex) => (
            <TableRow key={page.offset + rowIndex}>
              {row.map((value, columnIndex) => (
                <TableCell key={`${page.offset + rowIndex}-${page.columns[columnIndex]}`}>
                  {formatCell(value)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {page.total_row_count > RESULT_PAGE_SIZE && (
        <Pagination
          page={Math.floor(page.offset / RESULT_PAGE_SIZE) + 1}
          pageSize={RESULT_PAGE_SIZE}
          totalItems={page.total_row_count}
          variant="count"
          size="sm"
          label="Query result pages"
          onChange={(nextPage) => void onPageChange(nextPage)}
        />
      )}
    </VStack>
  );
}

export function EvidenceView({query}: {query: ReviewedQueryResponse}) {
  const references = query.evidence?.references ?? [];
  return (
    <VStack gap={4}>
      <Banner
        status="success"
        title={`Grounded in ${references.length} reviewed references`}
        description="Evidence supports the plan; it does not bypass validation or approval."
      />
      <VStack gap={3}>
        <Heading level={3}>Evidence bundle</Heading>
        <Table density="compact" dividers="grid">
          <TableHeader>
            <TableRow>
              <TableHeaderCell>Kind</TableHeaderCell>
              <TableHeaderCell>Evidence</TableHeaderCell>
              <TableHeaderCell>Why retrieved</TableHeaderCell>
              <TableHeaderCell>Version</TableHeaderCell>
            </TableRow>
          </TableHeader>
          <TableBody>
            {references.map((reference) => (
              <TableRow key={reference.reference_id}>
                <TableCell>{reference.kind}</TableCell>
                <TableCell>{reference.excerpt}</TableCell>
                <TableCell>{reference.retrieval_reason}</TableCell>
                <TableCell>{reference.version}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </VStack>
      <Divider />
      <VStack gap={2}>
        <Heading level={3}>Validation checks</Heading>
        <HStack gap={2} wrap="wrap">
          {(query.validation?.checks ?? []).map((check) => (
            <Token key={check} label={check.replaceAll('_', ' ')} />
          ))}
        </HStack>
      </VStack>
    </VStack>
  );
}

function columnLabel(column: string): string {
  return column.replaceAll('_', ' ').replace(/\b\w/g, (character) => character.toUpperCase());
}

function formatCell(value: string | number | boolean | null): string {
  if (value == null) return '—';
  if (typeof value === 'number') {
    return String(value);
  }
  return String(value);
}
