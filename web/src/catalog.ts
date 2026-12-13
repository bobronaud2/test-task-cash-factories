import { lazy } from 'react';

export const applications = [
  {
    slug: 'calendar',
    status: 'ready',
    number: '01',
    category: 'РИТМ ЖИЗНИ',
    title: 'Личный календарь\nи новости',
    description:
      'Привычки, планы и ваш взгляд на мир. Всё, что делает день вашим.',
    tags: ['Привычки', 'Новости', 'Персонализация'],
    component: lazy(() => import('@portfolio/calendar')),
  },
  {
    slug: 'quizzes',
    status: 'ready',
    number: '02',
    category: 'ЛЮБОПЫТСТВО В ДЕЛЕ',
    title: 'Фабрика\nопросников',
    description:
      'От актуальной темы до «а вы знали?». Создавайте, редактируйте, играйте.',
    tags: ['Викторины', 'Источники', 'Редактор'],
    component: lazy(() => import('@portfolio/quizzes')),
  },
  {
    slug: 'companion',
    status: 'ready',
    number: '03',
    category: 'СВЯЗЬ И ИСТОРИИ',
    title: 'Живой\nсобеседник',
    description:
      'Не просто ответы. Характер, память и история, которая продолжается.',
    tags: ['Общение', 'Память'],
    component: lazy(() => import('@portfolio/companion')),
  },
  {
    slug: 'animals',
    status: 'ready',
    number: '04',
    category: 'ПО ТУ СТОРОНУ СЛОВ',
    title: 'Переводчик\nживотных',
    description:
      'Что скрывается за этим «мяу»? Сигналы, объяснения и исследования.',
    tags: ['Поведение', 'Исследования'],
    component: lazy(() => import('@portfolio/animals')),
  },
  {
    slug: 'retail',
    status: 'ready',
    number: '05',
    category: 'ПРЕДПРИНИМАТЕЛЬСТВО',
    title: 'От ларька\nдо торговой сети',
    description:
      'Первый товар, первая прибыль, новый магазин. Большое начинается с малого.',
    tags: ['Игра', 'Экономика'],
    component: lazy(() => import('@portfolio/retail')),
  },
] as const;
