"use client";

import React, { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import {
  eurosEnCentimes,
  pourcentEnPointsDeBase,
  centimesEnTexte,
  pointsDeBaseEnTexte,
} from "@/lib/budgets";
import { ChampTexte, Message } from "./elements";
import { API, type SituationOrganisme, type LigneOrganisme, type ChampSurchargeable } from "./types";

interface ChampSurcharge {
  champ: ChampSurchargeable;
  libelle: string;
  suffixe: string;
  versTexte: (valeur: number) => string;
  depuisTexte: (texte: string) => number | null;
  valeurEffective: (ligne: SituationOrganisme) => number;
}

const CHAMPS_SURCHARGEABLES: ChampSurcharge[] = [
  {
    champ: "plafond_organisme_centimes",
    libelle: "Plafond mensuel de l'organisme",
    suffixe: "€",
    versTexte: centimesEnTexte,
    depuisTexte: eurosEnCentimes,
    valeurEffective: (ligne) => ligne.plafond_centimes,
  },
  {
    champ: "plafond_utilisateur_centimes",
    libelle: "Plafond mensuel par utilisateur",
    suffixe: "€",
    versTexte: centimesEnTexte,
    depuisTexte: eurosEnCentimes,
    valeurEffective: (ligne) => ligne.plafond_utilisateur_centimes,
  },
  {
    champ: "marge_bp",
    libelle: "Marge",
    suffixe: "%",
    versTexte: pointsDeBaseEnTexte,
    depuisTexte: pourcentEnPointsDeBase,
    valeurEffective: (ligne) => ligne.marge_bp,
  },
];

export const SurchargesOrganisme: React.FC<{
  ligne: LigneOrganisme;
  onClose: () => void;
  onSaved: () => void;
}> = ({ ligne, onClose, onSaved }) => {
  const authFetch = useAuthFetch();
  const [utiliseGlobal, setUtiliseGlobal] = useState<Record<string, boolean>>({});
  const [valeurs, setValeurs] = useState<Record<string, string>>({});
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  useEffect(() => {
    const global: Record<string, boolean> = {};
    const textes: Record<string, string> = {};
    CHAMPS_SURCHARGEABLES.forEach((definition) => {
      const surcharge = ligne.surcharges[definition.champ];
      global[definition.champ] = surcharge === undefined;
      textes[definition.champ] = definition.versTexte(surcharge ?? definition.valeurEffective(ligne));
    });
    setUtiliseGlobal(global);
    setValeurs(textes);
  }, [ligne]);

  const enregistrer = async () => {
    setErreur(null);
    const corps: Record<string, number | null> = {};
    for (const definition of CHAMPS_SURCHARGEABLES) {
      if (utiliseGlobal[definition.champ]) {
        corps[definition.champ] = null;
        continue;
      }
      const valeur = definition.depuisTexte(valeurs[definition.champ] ?? "");
      if (valeur === null) {
        setErreur(`Valeur invalide pour « ${definition.libelle} ».`);
        return;
      }
      corps[definition.champ] = valeur;
    }
    setEnCours(true);
    const resultat = await authFetch(`${API}/reglages/organismes/${ligne.organism_id}`, {
      method: "PUT",
      body: JSON.stringify(corps),
    });
    setEnCours(false);
    if (resultat.success) {
      onSaved();
      onClose();
    } else {
      setErreur(resultat.error || "Échec de l'enregistrement");
    }
  };

  return (
    <Card className="p-6">
      <h3 className="mb-1 font-semibold">Réglages de « {ligne.nom} »</h3>
      <p className="mb-4 text-sm text-muted-foreground">
        Décochez « Valeur globale » pour fixer une valeur propre à cet organisme. Le taux de change reste global.
      </p>
      <div className="grid gap-4">
        {CHAMPS_SURCHARGEABLES.map((definition) => (
          <div key={definition.champ} className="flex flex-wrap items-end gap-4">
            <ChampTexte
              id={`surcharge-${definition.champ}`}
              libelle={definition.libelle}
              valeur={valeurs[definition.champ] ?? ""}
              onChange={(texte) => setValeurs((precedent) => ({ ...precedent, [definition.champ]: texte }))}
              suffixe={definition.suffixe}
              disabled={utiliseGlobal[definition.champ]}
            />
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input
                type="checkbox"
                checked={utiliseGlobal[definition.champ] ?? true}
                onChange={(e) =>
                  setUtiliseGlobal((precedent) => ({ ...precedent, [definition.champ]: e.target.checked }))
                }
              />
              Valeur globale
            </label>
          </div>
        ))}
      </div>
      <div className="mt-4 grid gap-3">
        {erreur && <Message type="erreur" texte={erreur} />}
        <div className="flex gap-2">
          <Button onClick={enregistrer} disabled={enCours}>
            {enCours ? "Enregistrement..." : "Enregistrer"}
          </Button>
          <Button variant="outline" onClick={onClose} disabled={enCours}>
            Annuler
          </Button>
        </div>
      </div>
    </Card>
  );
};
