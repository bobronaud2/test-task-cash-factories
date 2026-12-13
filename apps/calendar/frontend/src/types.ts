export interface Profile {
  name: string;
  birth_date: string | null;
  timezone: string;
  interests: string[];
  age: number | null;
  zodiac: string | null;
  today: string;
}
export interface Habit {
  id: number;
  title: string;
  completed: boolean;
  archived: boolean;
  writable: boolean;
}
export interface Day {
  date: string;
  habits: Habit[];
  tarot: { index: number; name: string; theme: string; text: string } | null;
  dice: number | null;
  rolls: number;
  affirmation: string;
  horoscope: string;
}
export interface History {
  days: { date: string; completed: number }[];
  archived: {
    id: number;
    title: string;
    created_on: string;
    archived_on: string;
  }[];
}
export interface Adaptation {
  epoch: number;
  weights: Record<string, number>;
  active_count: number;
  archived_count: number;
  recent: { topic: string; value: number; title: string; updated_at: string }[];
  topics: Record<string, string>;
}
export interface Article {
  id: string;
  source: string;
  title: string;
  url: string;
  topic: string;
  published_at: string;
  feedback: number;
  score: number;
  reason: { interest: number; learned: number; freshness: number };
}
export interface News {
  articles: Article[];
  adaptation: Adaptation;
  sources: {
    id: string;
    name: string;
    url: string;
    updated_at: string | null;
    error: string | null;
    stale: boolean;
    retry_after: number;
  }[];
  mode: 'live' | 'examples';
}
