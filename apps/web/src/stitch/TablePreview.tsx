import {useState} from 'react';
import {Button} from '@astryxdesign/core/Button';
import {VStack} from '@astryxdesign/core/Layout';
import {Text} from '@astryxdesign/core/Text';
import {
  approveReviewedQuery,
  executeReviewedQuery,
  getReviewedQueryResultPage,
  prepareTablePreview,
  type CsvSourceResponse,
  type QueryResultPage,
} from '../api';
import {mono, surface} from './schemaStyles';

type Review = {id: string; sql: string; approveKey: string; executeKey: string};

export function TablePreview({source, name}: {source: CsvSourceResponse; name: string}) {
  const [review, setReview] = useState<Review>();
  const [page, setPage] = useState<QueryResultPage>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const {workspace_id: workspace, source_id: id} = source.source;

  async function prepare() {
    setBusy(true);
    setError('');
    try {
      const query = await prepareTablePreview(source, name);
      if (
        query.session.state !== 'awaiting_approval' ||
        query.validation?.disposition !== 'passed' ||
        query.candidate?.source_id !== id ||
        query.candidate.catalog_version !== source.catalog.version ||
        query.plan?.relation_names.length !== 1 ||
        query.plan.relation_names[0] !== name
      ) {
        setError('Sample unavailable. Refresh the schema and check the approved columns.');
        return;
      }
      setReview({
        id: query.session.session_id,
        sql: query.candidate.sql,
        approveKey: crypto.randomUUID(),
        executeKey: crypto.randomUUID(),
      });
    } catch {
      setError('Could not prepare the sample. Check your connection and retry.');
    } finally {
      setBusy(false);
    }
  }

  async function run(current: Review) {
    setBusy(true);
    setError('');
    try {
      await approveReviewedQuery(workspace, current.id, current.approveKey);
      const response = await executeReviewedQuery(workspace, current.id, current.executeKey);
      if (response.session.state !== 'succeeded') {
        setReview(undefined);
        setError('Sample failed. Refresh the schema before reviewing again.');
        return;
      }
      setPage(await getReviewedQueryResultPage(workspace, current.id, 0, 3));
    } catch {
      setError('Could not retrieve the sample. Retry to check the same request.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <VStack gap={2}>
      <Text type="label">Sample rows</Text>
      {error && (
        <Text role="alert" type="supporting">
          {error}
        </Text>
      )}
      {page ? (
        <VStack style={{...surface, overflowX: 'auto'}}>
          {page.rows.length ? (
            <table
              style={{
                ...mono,
                whiteSpace: 'nowrap',
                borderSpacing: 'var(--spacing-2)',
                borderCollapse: 'separate',
              }}
              aria-label="Sample rows"
            >
              <thead>
                <tr>
                  {page.columns.map((column) => (
                    <th key={column} scope="col">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {page.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((value, j) => (
                      <td key={j}>{value === null ? 'NULL' : String(value)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <Text type="supporting">This table is empty.</Text>
          )}
        </VStack>
      ) : review ? (
        <>
          <Text type="supporting">Validated read-only SQL · Up to 3 rows</Text>
          <Text style={mono}>{review.sql}</Text>
          <Button
            label={error ? 'Retry sample request' : 'Approve sample once'}
            isLoading={busy}
            onClick={() => void run(review)}
          />
        </>
      ) : (
        <>
          <Text type="supporting">Review up to 4 columns and 3 rows from this table.</Text>
          <Button label="Review sample SQL" isLoading={busy} onClick={() => void prepare()} />
        </>
      )}
    </VStack>
  );
}
