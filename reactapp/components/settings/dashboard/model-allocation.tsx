"use client";

import React, { useState } from "react";
import { useUser } from "@/components/user/UserContext";
import { Loader2, AlertCircle, CheckCircle2, Save } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { libelleTypeModele } from "@/lib/modeles";
import { TYPES_MODELES, type TypeModele } from "./model-allocation/types";
import { useAllocationModeles } from "./model-allocation/use-allocation-modeles";
import { SelecteurOrganisme } from "./model-allocation/selecteur-organisme";
import { ModelesActifs } from "./model-allocation/modeles-actifs";
import { GrilleModeles } from "./model-allocation/grille-modeles";

const ModelAllocationSettings: React.FC = () => {
  const { user: currentUser } = useUser();
  const estSuperAdmin = !!currentUser?.roles?.includes("SuperAdmin");
  const {
    modeles,
    selection,
    organisations,
    organismeChoisi,
    chargement,
    enregistrement,
    erreur,
    succes,
    choisirOrganisme,
    basculerModele,
    viderType,
    enregistrer,
  } = useAllocationModeles({ estSuperAdmin, organismeUtilisateur: currentUser?.organism_id });

  const [activeTab, setActiveTab] = useState<TypeModele>("text");
  const [disableWarningVisible, setDisableWarningVisible] = useState(true);

  if (chargement) {
    return (
      <Card className="p-6">
        <div className="flex items-center justify-center gap-2">
          <Loader2 className="h-5 w-5 animate-spin" />
          <p>Chargement des paramètres d&apos;allocation des modèles IA...</p>
        </div>
      </Card>
    );
  }

  return (
    <div className="w-full space-y-6">
      {/* En-tête */}
      <div>
        <h2 className="text-2xl font-bold">Allocation des Modèles IA</h2>
        <p className="text-sm text-muted-foreground mt-1">
          Sélectionnez les modèles IA disponibles pour votre organisme
        </p>
      </div>

      {/* Sélecteur d'organisme (SuperAdmin uniquement) */}
      {estSuperAdmin && (
        <SelecteurOrganisme
          organisations={organisations}
          organismeChoisi={organismeChoisi}
          onChoisir={choisirOrganisme}
        />
      )}

      {/* Affiche un message si le SuperAdmin n'a pas d'organisme et n'en a pas sélectionné */}
      {estSuperAdmin &&
        !organismeChoisi &&
        organisations.length > 0 && (
          <Card className="p-4 border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-900">
            <div className="flex items-start gap-3">
              <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
              <div>
                <p className="font-semibold text-amber-900 dark:text-amber-200">
                  Sélectionnez un organisme
                </p>
                <p className="text-sm text-amber-800 dark:text-amber-300">
                  Vous êtes super administrateur. Sélectionnez un organisme dans la liste
                  ci-dessus pour lui allouer des modèles IA.
                </p>
              </div>
            </div>
          </Card>
        )}

      {/* Message d'erreur */}
      {erreur && (
        <Card className="p-4 border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-red-900 dark:text-red-200">Erreur</p>
              <p className="text-sm text-red-800 dark:text-red-300">{erreur}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Message de succès */}
      {succes && (
        <Card className="p-4 border-green-200 bg-green-50 dark:bg-green-950/40 dark:border-green-900">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-green-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="font-semibold text-green-900 dark:text-green-200">Succès</p>
              <p className="text-sm text-green-800 dark:text-green-300">{succes}</p>
            </div>
          </div>
        </Card>
      )}

      {/* Bandeau d'avertissement sur l'arrêt de modèles */}
      {disableWarningVisible && (
        <Card className="p-4 border-amber-200 bg-amber-50 dark:bg-amber-950/40 dark:border-amber-900">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-amber-600 mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="font-semibold text-amber-900 dark:text-amber-200">
                Mises à jour des modèles EdenAI
              </p>
              <p className="text-sm text-amber-800 dark:text-amber-300 mt-1">
                Certains modèles IA peuvent devenir indisponibles en raison de changements chez le fournisseur EdenAI. Contactez votre administrateur si l&apos;allocation d&apos;un modèle échoue à l&apos;exécution. Les modèles désactivés ne peuvent pas être alloués à de nouvelles sessions.
              </p>
            </div>
            <button
              onClick={() => setDisableWarningVisible(false)}
              className="text-amber-600 hover:text-amber-700 font-semibold text-sm mt-0.5"
            >
              ✕
            </button>
          </div>
        </Card>
      )}

      {/* Navigation par onglets */}
      <Card className="p-4">
        <div className="flex gap-2 border-b">
          {TYPES_MODELES.map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 font-semibold capitalize transition-colors ${
                activeTab === tab
                  ? "border-b-2 border-primary text-primary"
                  : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {`Modèles ${libelleTypeModele(tab)}`}
              <span className="ml-2 text-xs bg-primary/10 text-primary px-2 py-1 rounded">
                {selection[tab].length} / {modeles[tab].length}
              </span>
            </button>
          ))}
        </div>
      </Card>

      {/* Résumé des modèles activés (affiché en haut) */}
      <ModelesActifs type={activeTab} selection={selection[activeTab]} modeles={modeles} />

      {/* Grille des modèles */}
      <GrilleModeles
        type={activeTab}
        modeles={modeles[activeTab]}
        selection={selection[activeTab]}
        onBasculer={basculerModele}
      />

      {/* Actions */}
      <Card className="p-4">
        <div className="flex gap-3 justify-end">
          <Button
            variant="outline"
            onClick={() => viderType(activeTab)}
            disabled={selection[activeTab].length === 0 || enregistrement}
          >
            Effacer la sélection
          </Button>
          <Button
            onClick={enregistrer}
            disabled={enregistrement || !organismeChoisi}
            className="bg-blue-600 hover:bg-blue-700"
          >
            {!organismeChoisi ? (
              <>
                <AlertCircle className="h-4 w-4 mr-2" />
                Sélectionnez d&apos;abord un organisme
              </>
            ) : enregistrement ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Enregistrement...
              </>
            ) : (
              <>
                <Save className="h-4 w-4 mr-2" />
                Enregistrer les préférences
              </>
            )}
          </Button>
        </div>
      </Card>

      {/* Résumé */}
      <Card className="p-4 bg-primary/5 border-primary/20">
        <p className="text-sm">
          <strong>Résumé :</strong> Vous avez alloué{" "}
          <strong>
            {selection.text.length + selection.image.length + selection.video.length}
          </strong>{" "}
          modèles au total (
          <span className="text-primary">{selection.text.length} texte</span>,{" "}
          <span className="text-primary">{selection.image.length} image</span>,{" "}
          <span className="text-primary">{selection.video.length} vidéo</span>
          )
        </p>
      </Card>
    </div>
  );
};

export default ModelAllocationSettings;
