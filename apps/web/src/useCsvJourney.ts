import {useRef, useState} from 'react';

import {
  addCsvFile,
  approveReviewedQuery,
  deleteCsvSource,
  executeReviewedQuery,
  getReviewedQuery,
  getReviewedQueryProgress,
  getReviewedQueryResultPage,
  openProgressStream,
  reviewCatalog,
  reviseSqlCandidate,
  startReviewedQuery,
  submitQueryFeedback,
  uploadCsv,
} from './api';
import type {
  CsvSourceResponse,
  FeedbackRating,
  FeedbackSubmissionResponse,
  ProgressEvent,
  QueryResultPage,
  ReviewedQueryResponse,
} from './api';

export const WORKSPACE_ID = 'local-workspace';
export const REVIEWED_QUESTION = 'What is net revenue by region?';
export const REVIEWED_JOIN_QUESTION = 'What is net revenue by customer segment?';
export const RESULT_PAGE_SIZE = 20;

export type JourneyPhase =
  | 'idle'
  | 'uploading'
  | 'adding_file'
  | 'reviewing'
  | 'activating'
  | 'ready'
  | 'submitting'
  | 'awaiting_approval'
  | 'executing'
  | 'succeeded'
  | 'failed'
  | 'blocked'
  | 'abstained'
  | 'deleting'
  | 'error';

export function useCsvJourney() {
  const [phase, setPhase] = useState<JourneyPhase>('idle');
  const [source, setSource] = useState<CsvSourceResponse | null>(null);
  const [query, setQuery] = useState<ReviewedQueryResponse | null>(null);
  const [resultPage, setResultPage] = useState<QueryResultPage | null>(null);
  const [resultError, setResultError] = useState<string | null>(null);
  const [progressEvents, setProgressEvents] = useState<ProgressEvent[]>([]);
  const [isProgressConnected, setIsProgressConnected] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackSubmissionResponse | null>(null);
  const [isSubmittingFeedback, setIsSubmittingFeedback] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const commandKeys = useRef(new Map<string, string>());

  const upload = async (files: File[]) => {
    if (!files.length) return false;
    setError(null);
    setPhase('uploading');
    let staged: CsvSourceResponse | null = null;
    let index = 0;
    try {
      for (const file of files) {
        staged = staged ? await addCsvFile(WORKSPACE_ID, staged.source.source_id,file)
          : await uploadCsv(WORKSPACE_ID,file);
        index++;
      }
      setSource(staged);
      clearAnalysis();
      setPhase('reviewing');
    } catch (cause) {
      if(staged){setSource(staged);clearAnalysis();}
      fail(new Error(`${files[index].name}: ${messageFrom(cause)}. ${index} of ${files.length} files staged for review.`));
    }
    return staged != null;
  };

  const activateCatalog = async (approvedRelationshipIds: string[] = []) => {
    if (source == null) {
      fail(new Error('Upload a CSV before approving its catalog.'));
      return false;
    }
    setError(null);
    setPhase('activating');
    try {
      const activeSource = await reviewCatalog(
        WORKSPACE_ID,
        source,
        approvedRelationshipIds,
      );
      setSource(activeSource);
      clearAnalysis();
      setPhase('ready');
      return true;
    } catch (cause) {
      fail(cause);
      return false;
    }
  };

  const askQuestion = async (question: string, useModel = false) => {
    if (source?.source.status !== 'active') {
      fail(new Error('Approve the current catalog before asking a question.'));
      return;
    }
    const normalizedQuestion = question.trim();
    if (normalizedQuestion.length === 0) {
      fail(new Error('Enter a question about the active CSV source.'));
      return;
    }
    setError(null);
    setResultError(null);
    setResultPage(null);
    setProgressEvents([]);
    setPhase('submitting');
    try {
      const parent = query?.session.state === "succeeded" && /^(?:(?:now |instead |what about |group (?:it |that )?)?by )/i.test(normalizedQuestion) ? query.session.session_id : undefined;
      const nextQuery = await startReviewedQuery(
        WORKSPACE_ID,
        source.source.source_id,
        normalizedQuestion,
        keyFor(
          commandKeys.current,
          `start:${source.source.source_id}:${source.catalog.version}:${useModel}:${parent ?? ""}:${normalizedQuestion}`,
        ),
        parent,
        useModel,
      );
      setQuery(nextQuery);
      await refreshProgress(nextQuery.session.session_id);
      setPhase(phaseFrom(nextQuery));
    } catch (cause) {
      fail(cause);
    }
  };

  const addFile = async (file: File) => {
    if (source == null) {
      fail(new Error('Upload the first CSV before adding a related file.'));
      return;
    }
    setError(null);
    setPhase('adding_file');
    try {
      const nextSource = await addCsvFile(
        WORKSPACE_ID,
        source.source.source_id,
        file,
        source.catalog.version,
      );
      setSource(nextSource);
      clearAnalysis();
      setPhase('reviewing');
    } catch (cause) {
      fail(cause);
    }
  };

  const approveAndExecute = async () => {
    if (query == null) {
      fail(new Error('No validated Query Session is available.'));
      return;
    }
    setError(null);
    setResultError(null);
    setPhase('executing');
    let latest = query;
    let closeProgress: () => void = () => undefined;
    try {
      if (latest.approval == null) {
        latest = await approveReviewedQuery(
          WORKSPACE_ID,
          query.session.session_id,
          keyFor(
            commandKeys.current,
            `approve:${query.session.session_id}:${query.session.candidate_revision}`,
          ),
        );
        setQuery(latest);
      }
      setIsProgressConnected(true);
      closeProgress = openProgressStream(
        WORKSPACE_ID,
        query.session.session_id,
        appendProgress,
        () => setIsProgressConnected(false),
      );
      const completed = await executeReviewedQuery(
        WORKSPACE_ID,
        query.session.session_id,
        keyFor(
          commandKeys.current,
          `execute:${query.session.session_id}:${query.session.candidate_revision}`,
        ),
      );
      setQuery(completed);
      await refreshProgress(completed.session.session_id);
      setPhase(phaseFrom(completed));
      if (completed.session.state === 'succeeded') {
        await loadResultPage(completed.session.session_id, 0, RESULT_PAGE_SIZE);
      }
    } catch (cause) {
      setError(messageFrom(cause));
      try {
        latest = await getReviewedQuery(
          WORKSPACE_ID,
          query.session.session_id,
        );
        setQuery(latest);
        setPhase(phaseFrom(latest));
      } catch (refreshCause) {
        setQuery(latest);
        setError(
          `${messageFrom(cause)} ${messageFrom(refreshCause)}`,
        );
        setPhase('error');
      }
    } finally {
      closeProgress();
      setIsProgressConnected(false);
    }
  };

  const reviseSql = async (sql: string) => {
    if (query?.candidate == null) {
      fail(new Error('No SQL Candidate is available to revise.'));
      return;
    }
    const revisedSql = sql.trim();
    if (revisedSql.length === 0) {
      fail(new Error('SQL cannot be empty.'));
      return;
    }
    setError(null);
    setResultError(null);
    setResultPage(null);
    setProgressEvents([]);
    setPhase('submitting');
    try {
      const revised = await reviseSqlCandidate(
        WORKSPACE_ID,
        query.session.session_id,
        revisedSql,
        keyFor(
          commandKeys.current,
          `revise:${query.session.session_id}:${query.session.candidate_revision}:${revisedSql}`,
        ),
      );
      setQuery(revised);
      await refreshProgress(revised.session.session_id);
      setFeedback(null);
      setPhase(phaseFrom(revised));
    } catch (cause) {
      fail(cause);
    }
  };

  const submitFeedback = async (
    rating: FeedbackRating,
    correction: {correctedMeaning?: string; correctedSql?: string} = {},
  ) => {
    if (query == null) {
      fail(new Error('No completed Query Session is available for feedback.'));
      return;
    }
    setError(null);
    setIsSubmittingFeedback(true);
    try {
      const submitted = await submitQueryFeedback(
        WORKSPACE_ID,
        query.session.session_id,
        rating,
        keyFor(
          commandKeys.current,
          `feedback:${query.session.session_id}:${rating}:${correction.correctedMeaning ?? ''}:${correction.correctedSql ?? ''}`,
        ),
        correction,
      );
      setFeedback(submitted);
    } catch (cause) {
      setError(messageFrom(cause));
    } finally {
      setIsSubmittingFeedback(false);
    }
  };

  const changeResultPage = async (page: number) => {
    if (query == null || page < 1) return;
    await loadResultPage(
      query.session.session_id,
      (page - 1) * RESULT_PAGE_SIZE,
      RESULT_PAGE_SIZE,
    );
  };

  const resetAnalysis = () => {
    clearAnalysis();
    commandKeys.current.clear();
    setError(null);
    setPhase(source?.source.status === 'active' ? 'ready' : 'idle');
  };

  const deleteSource = async () => {
    if (source == null) return;
    setError(null);
    setPhase('deleting');
    try {
      await deleteCsvSource(WORKSPACE_ID, source.source.source_id);
      setSource(null);
      clearAnalysis();
      commandKeys.current.clear();
      setPhase('idle');
    } catch (cause) {
      fail(cause);
      throw cause;
    }
  };

  function clearAnalysis() {
    setQuery(null);
    setResultPage(null);
    setResultError(null);
    setProgressEvents([]);
    setFeedback(null);
  }

  function fail(cause: unknown) {
    setError(messageFrom(cause));
    setPhase('error');
  }

  function appendProgress(event: ProgressEvent) {
    setProgressEvents((current) =>
      current.some((item) => item.eventId === event.eventId)
        ? current
        : [...current, event].sort((left, right) => left.eventId - right.eventId),
    );
  }

  async function loadResultPage(sessionId: string, offset: number, limit: number) {
    try {
      const page = await getReviewedQueryResultPage(
        WORKSPACE_ID,
        sessionId,
        offset,
        limit,
      );
      setResultPage(page);
      setResultError(null);
    } catch (cause) {
      setResultPage(null);
      setResultError(messageFrom(cause));
    }
  }

  async function refreshProgress(sessionId: string) {
    try {
      setProgressEvents(await getReviewedQueryProgress(WORKSPACE_ID, sessionId));
    } catch {
      // Progress is supplementary; authoritative Query Session state still renders.
    }
  }

  function selectCollection(next: CsvSourceResponse | null) {
    clearAnalysis();
    commandKeys.current.clear();
    setSource(next);
    setError(null);
    setPhase(next ? (next.source.status === 'active' ? 'ready' : 'reviewing') : 'idle');
  }

  async function restoreHistoricalQuery(source: CsvSourceResponse, historical: ReviewedQueryResponse) {
    clearAnalysis();
    commandKeys.current.clear();
    setError(null);
    setSource(source);
    setQuery(historical);
    setPhase(phaseFrom(historical));
    await refreshProgress(historical.session.session_id);
    if (historical.session.state === 'succeeded') {
      await loadResultPage(historical.session.session_id,0,RESULT_PAGE_SIZE);
    }
  }

  return {
    restoreHistoricalQuery,
    selectCollection,
    activateCatalog,
    addFile,
    approveAndExecute,
    askQuestion,
    changeResultPage,
    deleteSource,
    error,
    feedback,
    isProgressConnected,
    isSubmittingFeedback,
    phase,
    progressEvents,
    query,
    reviseSql,
    resetAnalysis,
    resultError,
    resultPage,
    source,
    submitFeedback,
    upload,
  };
}

function phaseFrom(query: ReviewedQueryResponse): JourneyPhase {
  switch (query.session.state) {
    case 'awaiting_approval':
      return 'awaiting_approval';
    case 'succeeded':
      return 'succeeded';
    case 'failed':
      return 'failed';
    case 'blocked':
    case 'needs_clarification':
      return 'blocked';
    case 'abstained':
      return 'abstained';
    case 'executing':
      return 'executing';
    default:
      return 'submitting';
  }
}

function keyFor(keys: Map<string, string>, command: string): string {
  const existing = keys.get(command);
  if (existing != null) return existing;
  const created = crypto.randomUUID();
  keys.set(command, created);
  return created;
}

function messageFrom(cause: unknown): string {
  return cause instanceof Error
    ? cause.message
    : 'The request could not be completed.';
}
