"use client";

import React, { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Progress } from "@/components/ui/progress";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import {
  formaterEuros,
  formaterMois,
  pourcentageUtilise,
} from "@/lib/budgets";
import { StatutBadge, Message } from "./elements";
import { API, type SituationOrganisme } from "./types";

export const BudgetOrganismeAdmin: React.FC<{ organismId: string }> = ({ organismId }) => {
  const authFetch = useAuthFetch();
  const [situation, setSituation] = useState<SituationOrganisme | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    const charger = async () => {
      const resultat = await authFetch<SituationOrganisme>(`${API}/reglages/organismes/${organismId}/consommation`, {
        method: "GET",
      });
      if (resultat.success && resultat.data) {
        setSituation(resultat.data);
      } else {
        setErreur(resultat.error || "Échec du chargement du budget");
      }
    };
    charger();
  }, [authFetch, organismId]);

  if (erreur) return <Message type="erreur" texte={erreur} />;
  if (!situation) return <p className="text-sm text-muted-foreground">Chargement...</p>;

  return (
    <Card className="p-6">
      <h2 className="mb-1 text-lg font-semibold">Budget de votre organisme — {formaterMois(situation.mois)}</h2>
      <p className="mb-4 text-sm text-muted-foreground">
        Quand le plafond est atteint, les requêtes de tous les utilisateurs de l&apos;organisme sont refusées
        jusqu&apos;au mois suivant. Pour le modifier, contactez le support.
      </p>
      <div className="mb-2 flex items-baseline justify-between">
        <span className="text-2xl font-semibold">{formaterEuros(situation.engage_centimes)}</span>
        <span className="text-sm text-muted-foreground">sur {formaterEuros(situation.plafond_centimes)}</span>
      </div>
      <Progress value={pourcentageUtilise(situation)} className="mb-3 h-2" />
      <div className="flex flex-wrap items-center gap-4 text-sm">
        <StatutBadge ligne={situation} />
        <span>Consommé : {formaterEuros(situation.consomme_centimes)}</span>
        <span>Vidéos en cours : {formaterEuros(situation.reserve_centimes)}</span>
        <span>Plafond par utilisateur : {formaterEuros(situation.plafond_utilisateur_centimes)}</span>
      </div>
    </Card>
  );
};
