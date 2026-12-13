import { Placeholder, MissingPage } from '@portfolio/ui';
import { Route, Routes } from 'react-router-dom';

export default function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <Placeholder
            kind="companion"
            title="Живой собеседник"
            tagline="У каждой беседы есть продолжение."
            description="Персонаж со своей историей, настроением и памятью о ваших разговорах."
            features={[
              'Характер и собственная жизнь',
              'Память о важных событиях',
              'Новости и темы для разговора',
            ]}
          />
        }
      />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
