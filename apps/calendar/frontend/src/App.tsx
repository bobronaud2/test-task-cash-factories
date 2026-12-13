import { Placeholder, MissingPage } from '@portfolio/ui';
import { Route, Routes } from 'react-router-dom';

export default function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <Placeholder
            kind="calendar"
            title="Личный календарь и новости"
            tagline="Ваш день, собранный в одном месте."
            description="Привычки, планы и новости, которые учитывают ваши интересы."
            features={[
              'Календарь и привычки',
              'Персональная лента новостей',
              'Маленькие ритуалы на каждый день',
            ]}
          />
        }
      />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
