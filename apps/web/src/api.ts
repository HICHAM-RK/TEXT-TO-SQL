const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';

export type SourceStatus = 'reviewing' | 'active';
export type QuerySessionState =
  | 'received'
  | 'understanding'
  | 'needs_clarification'
  | 'retrieving'
  | 'planning'
  | 'validating'
  | 'blocked'
  | 'awaiting_approval'
  | 'executing'
  | 'succeeded'
  | 'failed'
  | 'abstained';
export type ScalarValue = string | number | boolean | null;
export type FeedbackRating = 'correct' | 'incorrect' | 'needs_correction';

export interface CsvSourceResponse {
  source: {
    source_id: string;
    workspace_id: string;
    kind: 'csv';
    dialect: 'duckdb';
    status: SourceStatus;
  };
  catalog: {
    version: string;
    relations: Array<{
      name: string;
      fields: Array<{
        name: string;
        data_type: string;
        is_nullable: boolean;
      }>;
    }>;
    relationship_count: number;
    relationship_ids: string[];
  };
  upload: {
    upload_id: string;
    original_name: string;
    size_bytes: number;
  };
  files: Array<{
    table_id:string;
    row_count?: number | null;
    delimiter?: string | null;
    input_encoding?:string;
    relation_name: string;
    upload_id: string;
    original_name: string;
    size_bytes: number;
  }>;
  relationship_proposals: Array<{
    proposal_id: string;
    left_relation: string;
    left_field: string;
    right_relation: string;
    right_field: string;
    manual?: boolean;
    evidence?: {
      left_non_null: number; left_distinct: number;
      right_non_null: number; right_distinct: number;
      shared_distinct: number;
    } | null;
  }>;
}

export interface QueryResult {
  columns: string[];
  rows: ScalarValue[][];
  is_truncated: boolean;
}

export interface QueryResultSummary {
  columns: string[];
  row_count: number;
  is_truncated: boolean;
  display_summary: string;
  export_reference: string | null;
}

export interface QueryResultPage {
  columns: string[];
  rows: ScalarValue[][];
  offset: number;
  returned_count: number;
  total_row_count: number;
  has_more: boolean;
}

export interface ReviewedQueryResponse {
  presentation?: InsightChart | null;
  resolved_question?:string|null;
  parent_session_id?:string|null;
  question: string;
  session: {
    session_id: string;
    workspace_id: string;
    state: QuerySessionState;
    candidate_revision: number;
  };
  evidence: null | {
    bundle_id: string;
    references: Array<{
      reference_id: string;
      kind: string;
      owner_id: string;
      version: string;
      excerpt: string;
      retrieval_reason: string;
    }>;
  };
  plan: null | {
    plan_id: string;
    source_id: string;
    catalog_version: string;
    relation_names: string[];
    relationship_ids: string[];
    selected_fields: string[];
    unresolved_assumptions: string[];
  };
  candidate: null | {
    candidate_id: string;
    sql: string;
    dialect: string;
    fingerprint: string;
    source_id: string;
    catalog_version: string;
    semantic_version: string;
    policy_version: string;
  };
  validation: null | {
    disposition: 'passed' | 'needs_clarification' | 'rejected';
    checks: string[];
    warnings: string[];
  };
  approval: null | {
    approval_id: string;
    status: 'granted' | 'consumed';
    granted_at: string;
    consumed_at: string | null;
  };
  result: QueryResult | null;
  result_summary: QueryResultSummary | null;
}

export interface ProgressEvent {
  eventId: number;
  stage:
    | 'understand'
    | 'retrieve'
    | 'plan'
    | 'validate'
    | 'explain'
    | 'await_approval'
    | 'execute';
  status:
    | 'started'
    | 'completed'
    | 'blocked'
    | 'failed'
    | 'unknown'
    | 'awaiting_approval';
  displayMessage: string;
  artifactReference: string | null;
  occurredAt: string;
}

export interface FeedbackSubmissionResponse {
  feedback: {
    feedback_id: string;
    session_id: string;
    rating: FeedbackRating;
    corrected_meaning: string | null;
    corrected_sql: string | null;
  };
  review_candidate: null | {
    review_id: string;
    feedback_id: string;
    session_id: string;
    corrected_meaning: string | null;
    corrected_sql: string | null;
    status: 'pending' | 'approved' | 'rejected';
  };
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function uploadCsv(
  workspaceId: string,
  file: File,
): Promise<CsvSourceResponse> {
  return request<CsvSourceResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/sources/csv`,
    {
      method: 'POST',
      headers: {
        'Content-Type': file.type || 'text/csv',
        'X-Filename': file.name,
      },
      body: file,
    },
  );
}

export async function reviewCatalog(
  workspaceId: string,
  source: CsvSourceResponse,
  approvedRelationshipIds: string[] = source.catalog.relationship_ids,
): Promise<CsvSourceResponse> {
  return request<CsvSourceResponse>(
    `/sources/${encodeURIComponent(source.source.source_id)}/catalog/review`,
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        workspace_id: workspaceId,
        catalog_version: source.catalog.version,
        approved_relationship_ids: approvedRelationshipIds,
      }),
    },
  );
}

export async function addCsvFile(
  workspaceId: string,
  sourceId: string,
  file: File,
  version?:string,
): Promise<CsvSourceResponse> {
  return request<CsvSourceResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/sources/${encodeURIComponent(sourceId)}/csv-files`+(version?"?"+new URLSearchParams({version}):""),
    {
      method: 'POST',
      headers: {
        'Content-Type': file.type || 'text/csv',
        'X-Filename': file.name,
      },
      body: file,
    },
  );
}

export async function deleteCsvSource(
  workspaceId: string,
  sourceId: string,
): Promise<{source_id: string; status: 'deleted'; audit_event_id: string}> {
  return request(`/sources/${encodeURIComponent(sourceId)}/deletion`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({workspace_id: workspaceId}),
  });
}

export async function startReviewedQuery(
  workspaceId: string,
  sourceId: string,
  question: string,
  idempotencyKey: string,
  parentSessionId?: string,
  useModel = false,
): Promise<ReviewedQueryResponse> {
  return request<ReviewedQueryResponse>('/query-sessions', {
    method: 'POST',
    headers: commandHeaders(idempotencyKey),
    body: JSON.stringify({
      workspace_id: workspaceId,
      source_id: sourceId,
      question,
      parent_session_id:parentSessionId,
      use_model: useModel,
    }),
  });
}

export async function reviseSqlCandidate(
  workspaceId: string,
  sessionId: string,
  sql: string,
  idempotencyKey: string,
): Promise<ReviewedQueryResponse> {
  return request<ReviewedQueryResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}/sql-candidates`,
    {
      method: 'POST',
      headers: commandHeaders(idempotencyKey),
      body: JSON.stringify({workspace_id: workspaceId, sql}),
    },
  );
}

export async function approveReviewedQuery(
  workspaceId: string,
  sessionId: string,
  idempotencyKey: string,
): Promise<ReviewedQueryResponse> {
  return sessionCommand(workspaceId, sessionId, 'approvals', idempotencyKey);
}

export async function executeReviewedQuery(
  workspaceId: string,
  sessionId: string,
  idempotencyKey: string,
): Promise<ReviewedQueryResponse> {
  return sessionCommand(workspaceId, sessionId, 'executions', idempotencyKey);
}

export async function getReviewedQuery(
  workspaceId: string,
  sessionId: string,
): Promise<ReviewedQueryResponse> {
  const params = new URLSearchParams({workspace_id: workspaceId});
  return request<ReviewedQueryResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}?${params.toString()}`,
    {method: 'GET'},
  );
}

export async function getReviewedQueryResultPage(
  workspaceId: string,
  sessionId: string,
  offset: number,
  limit: number,
): Promise<QueryResultPage> {
  const params = new URLSearchParams({
    workspace_id: workspaceId,
    offset: String(offset),
    limit: String(limit),
  });
  return request<QueryResultPage>(
    `/query-sessions/${encodeURIComponent(sessionId)}/results?${params.toString()}`,
    {method: 'GET'},
  );
}

export async function getReviewedQueryProgress(
  workspaceId: string,
  sessionId: string,
): Promise<ProgressEvent[]> {
  const params = new URLSearchParams({workspace_id: workspaceId, follow: 'false'});
  const response = await fetch(
    `${API_BASE_URL}/query-sessions/${encodeURIComponent(sessionId)}/events?${params.toString()}`,
  );
  if (!response.ok) {
    throw await errorFromResponse(response);
  }
  return parseProgressStream(await response.text());
}

export async function submitQueryFeedback(
  workspaceId: string,
  sessionId: string,
  rating: FeedbackRating,
  idempotencyKey: string,
  correction: {correctedMeaning?: string; correctedSql?: string} = {},
): Promise<FeedbackSubmissionResponse> {
  return request<FeedbackSubmissionResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}/feedback`,
    {
      method: 'POST',
      headers: commandHeaders(idempotencyKey),
      body: JSON.stringify({
        workspace_id: workspaceId,
        rating,
        corrected_meaning: correction.correctedMeaning ?? null,
        corrected_sql: correction.correctedSql ?? null,
      }),
    },
  );
}

export function openProgressStream(
  workspaceId: string,
  sessionId: string,
  onProgress: (event: ProgressEvent) => void,
  onConnectionError: () => void,
): () => void {
  const params = new URLSearchParams({workspace_id: workspaceId, follow: 'true'});
  const source = new EventSource(
    `${API_BASE_URL}/query-sessions/${encodeURIComponent(sessionId)}/events?${params.toString()}`,
  );
  source.addEventListener('progress', (message) => {
    const event = message as MessageEvent<string>;
    const parsed = JSON.parse(event.data) as {
      stage: ProgressEvent['stage'];
      status: ProgressEvent['status'];
      display_message: string;
      artifact_reference: string | null;
      occurred_at: string;
    };
    onProgress({
      eventId: Number(event.lastEventId),
      stage: parsed.stage,
      status: parsed.status,
      displayMessage: parsed.display_message,
      artifactReference: parsed.artifact_reference,
      occurredAt: parsed.occurred_at,
    });
  });
  source.onerror = onConnectionError;
  return () => source.close();
}

export function reviewedQueryExportUrl(
  workspaceId: string,
  sessionId: string,
): string {
  const params = new URLSearchParams({workspace_id: workspaceId});
  return `${API_BASE_URL}/query-sessions/${encodeURIComponent(sessionId)}/export.csv?${params.toString()}`;
}

async function sessionCommand(
  workspaceId: string,
  sessionId: string,
  command: 'approvals' | 'executions',
  idempotencyKey: string,
): Promise<ReviewedQueryResponse> {
  return request<ReviewedQueryResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}/${command}`,
    {
      method: 'POST',
      headers: commandHeaders(idempotencyKey),
      body: JSON.stringify({workspace_id: workspaceId}),
    },
  );
}

function commandHeaders(idempotencyKey: string): HeadersInit {
  return {
    'Content-Type': 'application/json',
    'Idempotency-Key': idempotencyKey,
  };
}

async function request<Response>(
  path: string,
  init: RequestInit,
): Promise<Response> {
  const response = await fetch(`${API_BASE_URL}${path}`, init).catch((error: unknown) => {
    if (error instanceof TypeError && !init.signal?.aborted) {
      throw new ApiError(0, 'Could not reach the workspace API. Check the connection and reopen the current view before trying again.');
    }
    throw error;
  });
  if (!response.ok) {
    throw await errorFromResponse(response);
  }
  return (await response.json()) as Response;
}

async function errorFromResponse(response: Response): Promise<ApiError> {
  const body = (await response
    .json()
    .catch(() => null)) as {detail?: unknown} | null;
  const message =
    typeof body?.detail === 'string'
      ? body.detail
      : `Request failed with status ${response.status}`;
  return new ApiError(response.status, message);
}

function parseProgressStream(stream: string): ProgressEvent[] {
  return stream
    .split('\n\n')
    .map((block) => {
      const lines = block.split('\n');
      const id = lines.find((line) => line.startsWith('id: '))?.slice(4);
      const data = lines.find((line) => line.startsWith('data: '))?.slice(6);
      if (id == null || data == null) return null;
      const parsed = JSON.parse(data) as {
        stage: ProgressEvent['stage'];
        status: ProgressEvent['status'];
        display_message: string;
        artifact_reference: string | null;
        occurred_at: string;
      };
      return {
        eventId: Number(id),
        stage: parsed.stage,
        status: parsed.status,
        displayMessage: parsed.display_message,
        artifactReference: parsed.artifact_reference,
        occurredAt: parsed.occurred_at,
      } satisfies ProgressEvent;
    })
    .filter((event): event is ProgressEvent => event != null);
}

export function readCatalog(source: CsvSourceResponse, signal: AbortSignal) {
  const {source_id, workspace_id} = source.source;
  const query = new URLSearchParams({workspace_id});
  return request<CsvSourceResponse>(`/sources/${encodeURIComponent(source_id)}/catalog?${query}`, {signal, cache: 'no-store'});
}

export function prepareTablePreview(source: CsvSourceResponse, relation: string) {
  return request<ReviewedQueryResponse>(
    `/sources/${encodeURIComponent(source.source.source_id)}/catalog/preview`,
    {
      method: 'POST',
      headers: commandHeaders(crypto.randomUUID()),
      body: JSON.stringify({workspace_id: source.source.workspace_id, relation}),
    },
  );
}

export type StudioAction = 'generate' | 'explain' | 'modify' | 'fix' | 'optimize';
export type StudioReview = {query: ReviewedQueryResponse; max_rows: number; timeout_seconds: number};
export type StudioSuggestion = {sql: string; explanation: string};

export function studioCommand<T extends 'validate' | 'assist'>(
  source: CsvSourceResponse, operation: T, sql: string,
  assistance?: {action: StudioAction; prompt: string; use_model: boolean},
) {
  return request<T extends 'validate' ? StudioReview : StudioSuggestion>(
    `/sources/${encodeURIComponent(source.source.source_id)}/studio/${operation}`,
    {method: 'POST', headers: commandHeaders(crypto.randomUUID()), body: JSON.stringify({
      workspace_id: source.source.workspace_id, catalog_version: source.catalog.version, sql, ...assistance,
    })},
  );
}

export type HistoryItem = {
  session_id: string; source_id: string; title: string; kind: 'AI Analysis' | 'SQL Studio';
  state: QuerySessionState; timestamp: string; duration_ms: number | null; catalog_version: string | null;
};
export type HistoryPage = {
  items: HistoryItem[]; sources: Record<string,string>; total: number; succeeded: number;
  failed: number; matched: number; next_cursor: string | null;
};
export function getHistory(workspace: string, filters: URLSearchParams, signal: AbortSignal) {
  const params=new URLSearchParams(filters);
  const search=params.get('search')??'';
  params.delete('search');
  return request<HistoryPage>(`/workspaces/${encodeURIComponent(workspace)}/history/search?${params}`, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({search}),signal,cache:'no-store'});
}
export async function removeHistory(workspace: string, id: string) {
  const response = await fetch(`${API_BASE_URL}/workspaces/${encodeURIComponent(workspace)}/history/${encodeURIComponent(id)}`,{method:'DELETE'});
  if(!response.ok) throw await errorFromResponse(response);
}
export function lookupCatalog(workspace: string, id:string) {
  return request<CsvSourceResponse>(`/sources/${encodeURIComponent(id)}/catalog?${new URLSearchParams({workspace_id:workspace,verify_uploads:"true"})}`,{cache:'no-store'});
}

export type InsightChart = {
  kind: 'bar' | 'line' | 'table';
  category: number;
  measure: number;
  offset?: number;
  sort_column?: number;
  descending?: boolean;
};
export type InsightRecord = {
  insight_id: string;
  workspace_id: string;
  original_session: string;
  current_session: string;
  origin: {
    question: string;
    sql: string;
    revision: number;
    fingerprint: string;
    catalog_version: string;
    semantic_version: string;
    policy_version: string;
    tables: string[];
  };
  run: {revision: number; fingerprint: string; duration_ms: number | null};
  source_id: string;
  source_name: string;
  title: string;
  description: string;
  chart: InsightChart;
  retain_preview: boolean;
  created_at: string;
  updated_at: string;
  refreshed_at: string | null;
  version: number;
};
export type InsightCard = {
  record: InsightRecord;
  preview: [string, number][];
  row_count: number;
  columns: string[];
  truncated: boolean;
};
export type InsightLibrary = {
  items: InsightCard[];
  sources: Record<string, string>;
  total: number;
  matched: number;
  next_cursor: string | null;
};
const insightPath = (workspace: string) => '/workspaces/' + encodeURIComponent(workspace) + '/insights';
export function listInsights(workspace: string, filters: URLSearchParams, signal: AbortSignal) {
  return request<InsightLibrary>(insightPath(workspace) + '/search', {
    signal,
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(Object.fromEntries(filters)),
  });
}
export function readInsight(workspace: string, id: string, signal: AbortSignal) {
  return request<InsightCard>(insightPath(workspace) + '/' + encodeURIComponent(id), {
    signal,
    cache: 'no-store',
  });
}
export function saveInsight(
  workspace: string,
  body: {
    insight_id: string;
    session: string;
    revision: number;
    title: string;
    description: string;
    chart: InsightChart;
    retain_preview: boolean;
  },
) {
  return request<InsightCard>(insightPath(workspace), {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body),
  });
}
export function changeInsight<T extends 'edit' | 'prepare' | 'refresh'>(
  record: InsightRecord,
  action: T,
  body: Record<string, unknown>,
  key = crypto.randomUUID(),
) {
  return request<T extends 'prepare' ? StudioReview : InsightCard>(
    insightPath(record.workspace_id) + '/' + encodeURIComponent(record.insight_id) + '/' + action,
    {
      method: 'POST',
      headers: commandHeaders(key),
      body: JSON.stringify({version: record.version, ...body}),
    },
  );
}
export async function deleteInsight(record: InsightRecord) {
  const result = await fetch(
    API_BASE_URL +
      insightPath(record.workspace_id) +
      '/' +
      encodeURIComponent(record.insight_id) +
      '?version=' +
      record.version,
    {method: 'DELETE'},
  );
  if (!result.ok) throw await errorFromResponse(result);
}

export function insightRows(record: InsightRecord) {
  return request<QueryResultPage>(
    insightPath(record.workspace_id) + '/' + record.insight_id + '/rows?version=' + record.version,
    {cache: 'no-store'},
  );
}
export function insightCsv(record: InsightRecord) {
  return (
    API_BASE_URL +
    insightPath(record.workspace_id) +
    '/' +
    record.insight_id +
    '/export.csv?version=' +
    record.version
  );
}

export interface RuntimeSettings {
  max_rows: number;
  timeout_seconds: number;
  csv_max_file_bytes: number;
  metadata_storage: 'memory' | 'postgresql';
  bedrock_configured: boolean;
}

export function readRuntimeSettings(signal: AbortSignal) {
  return request<RuntimeSettings>('/settings', {signal, cache: 'no-store'});
}

export function listCsvSources(workspace: string, signal: AbortSignal) {
  return request<CsvSourceResponse[]>('/workspaces/'+encodeURIComponent(workspace)+'/sources', {signal,cache:'no-store'});
}

export function readImportSample(source:CsvSourceResponse, file:string, signal:AbortSignal) {
  const {workspace_id,source_id}=source.source;
  return request<string[][]>(`/workspaces/${encodeURIComponent(workspace_id)}/sources/${encodeURIComponent(source_id)}/files/${encodeURIComponent(file)}/preview?`+
    new URLSearchParams({version:source.catalog.version}),{signal,cache:'no-store'});
}

export async function editCsvTable(
  source: CsvSourceResponse,
  tableId: string,
  action: 'rename' | 'remove' | 'replace',
  name: string,
  file: File | null,
) {
  const {workspace_id, source_id} = source.source;
  const path = `/workspaces/${encodeURIComponent(workspace_id)}/sources/${encodeURIComponent(source_id)}/tables/${encodeURIComponent(tableId)}`;
  if (action === 'replace') {
    if (!file) throw new Error('Choose a replacement CSV file.');
    const query = new URLSearchParams({version: source.catalog.version});
    return request<CsvSourceResponse>(`${path}/replacement/csv?${query}`, {
      method: 'POST',
      headers: {'Content-Type': 'text/csv', 'X-Filename': file.name},
      body: file,
    });
  }
  return request<CsvSourceResponse>(`${path}/${action}`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({name, catalog_version: source.catalog.version}),
  });
}


export interface ColumnProfile {
  rows_examined: number;
  null_count: number;
  distinct_non_null: number;
}

export function readColumnProfile(source: CsvSourceResponse, tableId: string, field: string, signal: AbortSignal) {
  const {workspace_id, source_id} = source.source;
  const query = new URLSearchParams({version: source.catalog.version, field});
  return request<ColumnProfile>(
    `/workspaces/${encodeURIComponent(workspace_id)}/sources/${encodeURIComponent(source_id)}/tables/${encodeURIComponent(tableId)}/profile?${query}`,
    {signal, cache: 'no-store'},
  );
}

export function editRelationship(
  source: CsvSourceResponse,
  change: {reject: string} | {fields: [string, string, string, string]},
) {
  const {workspace_id, source_id} = source.source;
  return request<CsvSourceResponse>(
    `/workspaces/${encodeURIComponent(workspace_id)}/sources/${encodeURIComponent(source_id)}/relationships`,
    {method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({catalog_version: source.catalog.version, ...change})},
  );
}

export async function saveHistoryPresentation(query: ReviewedQueryResponse, chart: InsightChart) {
  const {workspace_id,session_id,candidate_revision} = query.session;
  const response = await fetch(`${API_BASE_URL}/workspaces/${encodeURIComponent(workspace_id)}/history/${encodeURIComponent(session_id)}/presentation?revision=${candidate_revision}`, {
    method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(chart)
  });
  if (!response.ok) throw await errorFromResponse(response);
}

export type AiProvider = 'openai' | 'anthropic' | 'gemini' | 'groq' | 'openrouter' | 'mistral' | 'deepseek' | 'ollama';
export type AiProviderStatus = {provider: AiProvider; model: string; local_endpoint: string | null; default: boolean; input_tokens: number; output_tokens: number};
export type AiConnectionTest = {connected: boolean; input_tokens: number; output_tokens: number};
export type AiProviderDraft = {provider: AiProvider; model: string; api_key?: string; local_endpoint?: string};
const aiProvidersPath = '/settings/ai-providers';
export function readAiProviders(signal?: AbortSignal) {
  return request<AiProviderStatus[]>(aiProvidersPath, {signal, cache: 'no-store'});
}
export function submitAiProvider<T>(operation: 'save' | 'test' | 'models', draft: AiProviderDraft) {
  return request<T>(aiProvidersPath + (operation === 'save' ? '' : '/' + operation), {
    method: operation === 'save' ? 'PUT' : 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(draft),
  });
}
export function selectAiProvider(provider: AiProvider) {
  return request<AiProviderStatus[]>(`${aiProvidersPath}/${provider}/default`, {method: 'POST'});
}
export async function disconnectAiProvider(provider: AiProvider) {
  const response = await fetch(`${API_BASE_URL}${aiProvidersPath}/${provider}`, {method:'DELETE'});
  if (!response.ok) throw await errorFromResponse(response);
}

export function interpretAnalysis(query: ReviewedQueryResponse) {
  return request<{observation: string}>(`/query-sessions/${encodeURIComponent(query.session.session_id)}/interpretation`, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({workspace_id: query.session.workspace_id, revision: query.session.candidate_revision}),
  });
}
