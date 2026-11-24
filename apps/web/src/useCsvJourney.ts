import {useState} from 'react';

import {
  addCsvFile,
  approveReviewedQuery,
  deleteCsvSource,
  executeReviewedQuery,
  getReviewedQuery,
  reviewCatalog,
  startReviewedQuery,
  uploadCsv,
} from './api';
import type {CsvSourceResponse, ReviewedQueryResponse} from './api';

export const WORKSPACE_ID = 'local-workspace';
export const REVIEWED_QUESTION = 'What is net revenue by region?';
export const REVIEWED_JOIN_QUESTION = 'What is net revenue by customer segment?';

export type JourneyPhase =
  | 'idle'
  | 'uploading'
  | 'adding_file'
  | 'reviewing'
  | 'activating'
  | 'awaiting_approval'
  | 'executing'
  | 'succeeded'
  | 'failed'
  | 'abstained'
  | 'deleting'
  | 'error';

export function useCsvJourney() {
  const [phase, setPhase] = useState<JourneyPhase>('idle');
  const [source, setSource] = useState<CsvSourceResponse | null>(null);
  const [query, setQuery] = useState<ReviewedQueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const upload = async (file: File) => {
    setError(null);
    setPhase('uploading');
    try {
      const nextSource = await uploadCsv(WORKSPACE_ID, file);
      setSource(nextSource);
      setQuery(null);
      setPhase('reviewing');
    } catch (cause) {
      setError(messageFrom(cause));
      setPhase('error');
    }
  };

  const activateAndPrepare = async (approvedRelationshipIds: string[] = []) => {
    if (source == null) {
      setError('Upload a CSV before approving its catalog.');
      setPhase('error');
      return;
    }
    setError(null);
    setPhase('activating');
    try {
      const activeSource = await reviewCatalog(
        WORKSPACE_ID,
        source,
        approvedRelationshipIds,
      );
      const question =
        activeSource.files.length > 1
          ? REVIEWED_JOIN_QUESTION
          : REVIEWED_QUESTION;
      const nextQuery = await startReviewedQuery(
        WORKSPACE_ID,
        activeSource.source.source_id,
        question,
      );
      setSource(activeSource);
      setQuery(nextQuery);
      setPhase(
        nextQuery.session.state === 'abstained'
          ? 'abstained'
          : 'awaiting_approval',
      );
    } catch (cause) {
      setError(messageFrom(cause));
      setPhase('error');
    }
  };

  const addFile = async (file: File) => {
    if (source == null) {
      setError('Upload the first CSV before adding a related file.');
      setPhase('error');
      return;
    }
    setError(null);
    setPhase('adding_file');
    try {
      const nextSource = await addCsvFile(
        WORKSPACE_ID,
        source.source.source_id,
        file,
      );
      setSource(nextSource);
      setQuery(null);
      setPhase('reviewing');
    } catch (cause) {
      setError(messageFrom(cause));
      setPhase('error');
    }
  };

  const approveAndExecute = async () => {
    if (query == null) {
      setError('No validated Query Session is available.');
      setPhase('error');
      return;
    }
    setError(null);
    setPhase('executing');
    let latest = query;
    try {
      if (latest.approval == null) {
        latest = await approveReviewedQuery(
          WORKSPACE_ID,
          query.session.session_id,
        );
        setQuery(latest);
      }
      const completed = await executeReviewedQuery(
        WORKSPACE_ID,
        query.session.session_id,
      );
      setQuery(completed);
      setPhase(completed.session.state === 'succeeded' ? 'succeeded' : 'error');
    } catch (cause) {
      setError(messageFrom(cause));
      try {
        latest = await getReviewedQuery(
          WORKSPACE_ID,
          query.session.session_id,
        );
        setQuery(latest);
        setPhase(latest.session.state === 'failed' ? 'failed' : 'error');
      } catch {
        setQuery(latest);
        setPhase('error');
      }
    }
  };

  const resetAnalysis = () => {
    setQuery(null);
    setError(null);
    setPhase(source?.source.status === 'active' ? 'reviewing' : 'idle');
  };

  const deleteSource = async () => {
    if (source == null) return;
    setError(null);
    setPhase('deleting');
    try {
      await deleteCsvSource(WORKSPACE_ID, source.source.source_id);
      setSource(null);
      setQuery(null);
      setPhase('idle');
    } catch (cause) {
      setError(messageFrom(cause));
      setPhase('error');
      throw cause;
    }
  };

  return {
    activateAndPrepare,
    addFile,
    approveAndExecute,
    deleteSource,
    error,
    phase,
    query,
    resetAnalysis,
    source,
    upload,
  };
}

function messageFrom(cause: unknown): string {
  return cause instanceof Error
    ? cause.message
    : 'The request could not be completed.';
}
