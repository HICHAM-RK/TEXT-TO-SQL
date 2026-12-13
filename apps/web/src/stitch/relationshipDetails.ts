import type {CsvSourceResponse} from '../api';

export type Link = CsvSourceResponse['relationship_proposals'][number];

export function observedCardinality({evidence}: Link, reverse = false) {
  if (!evidence?.shared_distinct) return null;
  const left = evidence.left_distinct === evidence.left_non_null ? '1' : '*';
  const right = evidence.right_distinct === evidence.right_non_null ? '1' : '*';
  return reverse ? `${right}:${left}` : `${left}:${right}`;
}
