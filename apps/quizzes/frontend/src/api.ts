export interface Source {
  title: string;
  url: string;
  excerpt: string;
}
export interface Media {
  url: string;
  page_url?: string;
  author?: string;
  license?: string;
  license_url?: string;
}
export interface Question {
  id: string;
  kind: 'text' | 'image';
  prompt: string;
  options: string[];
  answer?: string;
  explanation?: string;
  sources?: Source[];
  media: Media | null;
}
export interface Quiz {
  id: string;
  batch_id: string;
  revision: number;
  status: 'draft' | 'ready';
  title: string;
  questions: Question[];
}
export interface Topic {
  id: string;
  title: string;
  views: number;
  rank: number;
  period: string;
  mode: 'live' | 'examples';
  url: string;
  metric_url: string;
}
export interface Materials {
  title: string;
  fetched_at: string;
  mode: 'live' | 'examples';
  article: Source;
  candidates: (Omit<Question, 'options'> & { alternatives: string[] })[];
}
export interface Adaptation {
  epoch: number;
  attempt_count: number;
  accuracy: number | null;
  option_count: number;
  reason: string;
}
export interface Workspace {
  batches: {
    id: string;
    topic: Topic;
    option_count: number;
    created_at: string;
    quizzes: Quiz[];
  }[];
  attempts: {
    id: string;
    title: string;
    completed: boolean;
    score: number | null;
    revision: number;
  }[];
  adaptation: Adaptation;
}
export interface TopicList {
  topics: Topic[];
  source: { refreshed_at: number; attempted_at: number; error: string | null };
  mode: 'live' | 'examples';
}
export interface Attempt {
  id: string;
  quiz_id: string;
  revision: number;
  title: string;
  questions: Question[];
  answers: Record<string, number>;
  completed: boolean;
  score: number | null;
}

const stages: Record<string, string> = {
  materials: 'Материалы',
  generation: 'Генерация',
  editing: 'Редактор',
  playing: 'Прохождение',
};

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
  const response = await fetch(`/api/quizzes${path}`, {
    method,
    credentials: 'same-origin',
    headers:
      body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error('Сервер недоступен. Повторите действие.');
  }
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(
      typeof detail === 'string'
        ? detail
        : detail?.message
          ? `${stages[detail.stage] ?? 'Ошибка'}: ${detail.message}`
          : 'Проверьте заполнение полей и повторите действие.',
    );
  }
  return data as T;
}
export function errorText(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Не удалось выполнить действие. Повторите.';
}
