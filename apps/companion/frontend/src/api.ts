export type Mode = 'demo' | 'ollama';
export type Style =
  'neutral' | 'shorter' | 'longer' | 'more_initiative' | 'less_initiative';
export interface Article {
  id: string;
  title: string;
  url: string;
  description: string;
  published_at: string;
  mode: 'live' | 'examples';
}
export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  topic: string;
  created_at: string;
  turn_id: string | null;
  status: 'pending' | 'failed' | 'complete' | null;
  error: string | null;
  feedback: { style: Style; topic_vote: number };
  metadata: {
    kind?: 'story' | 'reply';
    mode?: Mode | 'story';
    mood_before?: number;
    mood_after?: number;
    reason?: string;
    article?: Article | null;
    adaptation?: { length: number; initiative: number };
  };
}
export interface Memory {
  id: string;
  kind: string;
  value: string;
  updated_at: string;
  source_message_id: string | null;
}
export interface LifeEvent {
  id: number;
  step: number;
  title: string;
  body: string;
  mood_delta: number;
  mood_after: number;
  reason: string;
  created_at: string;
}
export interface State {
  persona: {
    name: string;
    age: number;
    city: string;
    country: string;
    occupation: string;
    bio: string;
    traits: string[];
    habits: string[];
    friends: { name: string; description: string }[];
    boundaries: string;
  };
  topics: Record<string, string>;
  mode: Mode;
  provider: {
    ollama_configured: boolean;
    model: string | null;
    demo_note: string;
  };
  mood: { value: number; label: string; energy: number };
  adaptation: {
    epoch: number;
    length: number;
    initiative: number;
    weights: Record<string, number>;
    feedback_count: number;
    reason: string;
    observed_topics: Record<string, number>;
    recent: {
      style: string;
      topic: string;
      topic_vote: number;
      updated_at: string;
    }[];
  };
  messages: Message[];
  memories: Memory[];
  events: LifeEvent[];
  story_complete: boolean;
}
export interface News {
  articles: Article[];
  mode: 'live' | 'examples';
  source: {
    name: string;
    scope: string;
    url: string;
    attempted_at: number;
    success_at: number | null;
    error: string | null;
  };
}
let sessionRequest: Promise<State> | undefined;
export function startSession(): Promise<State> {
  sessionRequest ??= api<State>('/session', 'POST').finally(() => {
    sessionRequest = undefined;
  });
  return sessionRequest;
}

export async function api<T>(
  path: string,
  method = 'GET',
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch('/api/companion' + path, {
      method,
      credentials: 'same-origin',
      headers:
        body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(
      'Не удалось связаться с сервером. Принятые сообщения сохранены. Повторите отправку.',
    );
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(
      'Сервер недоступен. Сообщения, принятые сервером, сохранены. Повторите действие.',
    );
  }
  if (!response.ok)
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Проверьте поля и повторите действие.',
    );
  return data as T;
}
export function errorText(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'Не удалось выполнить действие. Повторите.';
}
export const memoryLabels: Record<string, string> = {
  name: 'Имя',
  city: 'Город',
  work: 'Работа',
  likes: 'Интересы',
  note: 'Заметка',
};
export const styleLabels: Record<Style, string> = {
  neutral: 'Без изменения стиля',
  shorter: 'Короче',
  longer: 'Подробнее',
  more_initiative: 'Больше инициативы',
  less_initiative: 'Меньше инициативы',
};
