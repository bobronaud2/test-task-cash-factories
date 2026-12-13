import { Placeholder, MissingPage } from '@portfolio/ui';
import { Route, Routes } from 'react-router-dom';

export default function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <Placeholder
            kind="quizzes"
            title="Фабрика опросников"
            tagline="Из любопытства — в новые знания."
            description="Популярные темы становятся викторинами с проверяемыми источниками."
            features={[
              'От темы к пяти опросникам',
              'Редактор вопросов и ответов',
              'Игровое прохождение',
            ]}
          />
        }
      />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
