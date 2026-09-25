'use client';

import ModelRightsDisplay from '@/components/settings/dashboard/ModelRightsDisplay';

export default function AvailableModelsPage() {
  return (
    <div className="p-6">
      <h1 className="text-3xl font-bold mb-6">Modèles IA Disponibles</h1>
      <ModelRightsDisplay />
    </div>
  );
}
