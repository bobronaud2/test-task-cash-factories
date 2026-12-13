export type SpeciesId = 'cat' | 'dog' | 'rabbit';
export interface Signal {
  id: string;
  label: string;
}
export interface Source {
  id: string;
  publisher: string;
  title: string;
  url: string;
  type: string;
  summary: string;
  checked_at: string;
}
export interface Input {
  species: SpeciesId;
  signals: string[];
  contexts: string[];
  note: string;
}
export interface Species {
  id: SpeciesId;
  label: string;
  latin: string;
  description: string;
  signals: Signal[];
  examples: {
    title: string;
    signals: string[];
    contexts: string[];
    note: string;
  }[];
}
export interface Rule {
  id: string;
  species: SpeciesId;
  title: string;
  meaning: string;
  support: Record<string, number>;
  against: string[];
  contexts: string[];
  source_ids: string[];
  limitation: string;
  scope: string;
}
export interface Knowledge {
  version: string;
  checked_at: string;
  sources: Source[];
  contexts: Signal[];
  species: Species[];
  rules: Rule[];
}
export interface Candidate extends Rule {
  matches: { id: string; label: string; weight: number }[];
  against_matches: Signal[];
  context_matches: Signal[];
  score: number;
  bonus: number;
  rank_score: number;
  supported: boolean;
  adaptation_evidence: {
    observation_id: string;
    value: number;
    reason: string;
    updated_at: string;
  }[];
  sources: Source[];
  calculation: {
    start: number;
    signal_sum: number;
    context_count: number;
    against_count: number;
    raw: number;
    cap: number;
    formula: string;
  };
}
export interface Observation {
  id: string;
  created_at: string;
  epoch: number;
  feedback: {
    rule_id: string;
    value: number;
    reason: string;
    updated_at: string;
  }[];
  result: {
    knowledge_version: string;
    species: SpeciesId;
    species_label: string;
    status: 'interpreted' | 'limited' | 'insufficient';
    reasons: string[];
    candidates: Candidate[];
    contradictions: string[][];
    input: Input;
    context_key: string;
    confidence_note: string;
    next_steps: string;
  };
}
export interface Adaptation {
  epoch: number;
  weights: {
    species: SpeciesId;
    context_key: string;
    rule_id: string;
    title: string;
    bonus: number;
    count: number;
    votes: number;
  }[];
  recent: {
    rule_id: string;
    species: SpeciesId;
    context_key: string;
    epoch: number;
    value: number;
    reason: string;
    updated_at: string;
  }[];
  feedback_count: number;
  reason: string;
}
export interface Workspace {
  observations: {
    id: string;
    created_at: string;
    species: SpeciesId;
    status: string;
    title: string;
    score: number | null;
    input: Input;
  }[];
  adaptation: Adaptation;
}
export type Action = (
  label: string,
  operation: () => Promise<void>,
) => Promise<void>;
let workspaceRequest: Promise<Workspace> | undefined;
export function loadWorkspace(): Promise<Workspace> {
  workspaceRequest ??= api<Workspace>('/workspace').finally(() => {
    workspaceRequest = undefined;
  });
  return workspaceRequest;
}

export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch('/api/animals' + path, {
      method,
      credentials: 'same-origin',
      headers:
        body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(
      'Не удалось связаться с сервером. Повторите действие; принятые наблюдения сохранены.',
    );
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(
      'Сервер вернул неподдерживаемый ответ. Повторите действие.',
    );
  }
  if (!response.ok)
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Проверьте выбранный вид, признаки и заполнение полей.',
    );
  return data as T;
}
export function errorText(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'Не удалось выполнить действие. Повторите.';
}
export const statusLabels: Record<string, string> = {
  interpreted: 'Есть согласованные признаки',
  limited: 'Данных мало — сохраняется неопределённость',
  insufficient: 'Недостаточно данных',
};
