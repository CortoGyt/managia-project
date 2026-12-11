"use client";

import { Card } from "@/components/ui/Card";
import { libelleTypeModele } from "@/lib/modeles";
import type { Modele, TypeModele } from "./types";

// Couleurs des pastilles de type, cohérentes avec l'onglet Consommation
const STYLE_GRIS = 'bg-gray-500/10 text-gray-600 border-gray-500/20 dark:bg-gray-700 dark:text-gray-200 dark:border-gray-600';
const STYLES_TYPE: Record<string, string> = {
  text: STYLE_GRIS,
  image: 'bg-blue-500/10 text-blue-600 border-blue-500/20 dark:bg-blue-950/60 dark:text-blue-200 dark:border-blue-800',
  video: 'bg-purple-500/10 text-purple-600 border-purple-500/20 dark:bg-purple-950/60 dark:text-purple-200 dark:border-purple-800',
};

interface Props {
  type: TypeModele;
  modeles: Modele[];
  selection: string[];
  onBasculer: (modeleId: string, type: TypeModele) => void;
}

/** Cases à cocher des modèles de l'onglet affiché. */
export function GrilleModeles({ type, modeles, selection, onBasculer }: Props) {
  return (
    <Card className="p-6">
      <div className="space-y-4">
        {/* En-tête de l'onglet */}
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold">
            {`Modèles ${libelleTypeModele(type)}`}
          </h3>
          <div className="text-sm text-muted-foreground">
            {selection.length} sélectionné{selection.length > 1 ? "s" : ""} sur {modeles.length}
          </div>
        </div>

        {modeles.length > 0 ? (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {modeles.map((modele) => (
              <div
                key={modele.model_id}
                className="flex items-start gap-3 p-3 border rounded-lg hover:bg-gray-50 dark:bg-gray-800 dark:border-gray-700 dark:hover:bg-gray-700 transition-colors"
              >
                <input
                  type="checkbox"
                  id={modele.model_id}
                  checked={selection.includes(modele.model_id)}
                  onChange={() => onBasculer(modele.model_id, type)}
                  className="mt-1 h-4 w-4 rounded border-gray-300 cursor-pointer"
                />
                <label htmlFor={modele.model_id} className="flex-1 cursor-pointer">
                  <div className="flex items-center gap-2 mb-1">
                    <p className="font-semibold text-sm">{modele.display_name}</p>
                    <span className={`text-xs font-bold uppercase px-2 py-0.5 rounded-full border ${STYLES_TYPE[modele.type] ?? STYLE_GRIS}`}>
                      {libelleTypeModele(modele.type)}
                    </span>
                  </div>
                  {modele.description && (
                    <p className="text-xs text-muted-foreground mt-1">{modele.description}</p>
                  )}
                  {modele.provider && (
                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                      Fournisseur : {modele.provider}
                    </p>
                  )}
                </label>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-center py-8 text-muted-foreground">
            Aucun modèle {libelleTypeModele(type)} disponible
          </p>
        )}
      </div>
    </Card>
  );
}
