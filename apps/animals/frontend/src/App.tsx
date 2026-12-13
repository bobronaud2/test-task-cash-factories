import { Placeholder, MissingPage } from '@portfolio/ui';
import { Route, Routes } from 'react-router-dom';

export default function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <Placeholder
            kind="animals"
            title="Переводчик животных"
            tagline="Чуть лучше понимать тех, кто рядом."
            description="Возможные трактовки поведения животных с опорой на исследования."
            features={[
              'Разные виды и сигналы',
              'Объяснения и альтернативы',
              'Источники и границы уверенности',
            ]}
          />
        }
      />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
