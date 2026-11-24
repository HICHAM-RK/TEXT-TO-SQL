const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';

export type SourceStatus = 'reviewing' | 'active';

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
  }>;
}

export interface ReviewedQueryResponse {
  question: string;
  session: {
    session_id: string;
    workspace_id: string;
    state: 'awaiting_approval' | 'succeeded' | 'failed' | 'abstained';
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
  result: null | {
    columns: string[];
    rows: Array<Array<string | number | boolean | null>>;
    is_truncated: boolean;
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
): Promise<CsvSourceResponse> {
  return request<CsvSourceResponse>(
    `/workspaces/${encodeURIComponent(workspaceId)}/sources/${encodeURIComponent(sourceId)}/csv-files`,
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
  return request(
    `/sources/${encodeURIComponent(sourceId)}/deletion`,
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({workspace_id: workspaceId}),
    },
  );
}

export async function startReviewedQuery(
  workspaceId: string,
  sourceId: string,
  question: string,
): Promise<ReviewedQueryResponse> {
  return request<ReviewedQueryResponse>('/query-sessions', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      workspace_id: workspaceId,
      source_id: sourceId,
      question,
    }),
  });
}

export async function approveReviewedQuery(
  workspaceId: string,
  sessionId: string,
): Promise<ReviewedQueryResponse> {
  return sessionCommand(workspaceId, sessionId, 'approvals');
}

export async function executeReviewedQuery(
  workspaceId: string,
  sessionId: string,
): Promise<ReviewedQueryResponse> {
  return sessionCommand(workspaceId, sessionId, 'executions');
}

export async function getReviewedQuery(
  workspaceId: string,
  sessionId: string,
): Promise<ReviewedQueryResponse> {
  const params = new URLSearchParams({workspace_id: workspaceId});
  return request<ReviewedQueryResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}?${params}`,
    {method: 'GET'},
  );
}

export function reviewedQueryExportUrl(
  workspaceId: string,
  sessionId: string,
): string {
  const params = new URLSearchParams({workspace_id: workspaceId});
  return `${API_BASE_URL}/query-sessions/${encodeURIComponent(sessionId)}/export.csv?${params}`;
}

async function sessionCommand(
  workspaceId: string,
  sessionId: string,
  command: 'approvals' | 'executions',
): Promise<ReviewedQueryResponse> {
  return request<ReviewedQueryResponse>(
    `/query-sessions/${encodeURIComponent(sessionId)}/${command}`,
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({workspace_id: workspaceId}),
    },
  );
}

async function request<Response>(
  path: string,
  init: RequestInit,
): Promise<Response> {
  const response = await fetch(`${API_BASE_URL}${path}`, init);
  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const body = (await response.json()) as {detail?: unknown};
      if (typeof body.detail === 'string') message = body.detail;
    } catch {
      // The status remains useful when the server has no JSON error body.
    }
    throw new ApiError(response.status, message);
  }
  return (await response.json()) as Response;
}
