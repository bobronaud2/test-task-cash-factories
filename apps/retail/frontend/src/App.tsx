import { Placeholder, MissingPage } from '@portfolio/ui';
import { Route, Routes } from 'react-router-dom';

export default function App() {
  return (
    <Routes>
      <Route
        index
        element={
          <Placeholder
            kind="retail"
            title="От ларька до торговой сети"
            tagline="Маленький магазин. Большие планы."
            description="Игра о решениях, учёте и развитии собственного дела."
            features={[
              'Закупки, продажи и остатки',
              'Развитие до торговой сети',
              'Автоматизация и прозрачный учёт',
            ]}
          />
        }
      />
      <Route path="*" element={<MissingPage />} />
    </Routes>
  );
}
