"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Pencil } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import {
  formaterEuros,
  formaterMois,
  pourcentageUtilise,
} from "@/lib/budgets";
import { StatutBadge, Message } from "./elements";
import { SurchargesOrganisme } from "./surcharges-organisme";
import { API, type LigneOrganisme } from "./types";

export const TableauOrganismes: React.FC<{ rechargement: number; onSaved: () => void }> = ({ rechargement, onSaved }) => {
  const authFetch = useAuthFetch();
  const [lignes, setLignes] = useState<LigneOrganisme[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [edition, setEdition] = useState<string | null>(null);

  const charger = useCallback(async () => {
    setChargement(true);
    const resultat = await authFetch<LigneOrganisme[]>(`${API}/reglages/consommation`, { method: "GET" });
    if (resultat.success && resultat.data) {
      setLignes(resultat.data);
      setErreur(null);
    } else {
      setErreur(resultat.error || "Échec du chargement de la consommation");
    }
    setChargement(false);
  }, [authFetch]);

  useEffect(() => {
    charger();
  }, [charger, rechargement]);

  const ligneEnEdition = lignes.find((ligne) => ligne.organism_id === edition);
  const mois = lignes.length > 0 ? formaterMois(lignes[0].mois) : "";

  return (
    <div className="grid gap-4">
      <Card className="p-6">
        <h2 className="mb-1 text-lg font-semibold">Consommation des organismes{mois ? ` — ${mois}` : ""}</h2>
        <p className="mb-4 text-sm text-muted-foreground">
          Prix facturé du mois en cours (UTC), marge comprise. « Réservé » correspond aux vidéos en cours de
          génération.
        </p>
        {erreur && <Message type="erreur" texte={erreur} />}
        {chargement ? (
          <p className="text-sm text-muted-foreground">Chargement...</p>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Organisme</TableHead>
                <TableHead className="text-right">Consommé</TableHead>
                <TableHead className="text-right">Réservé</TableHead>
                <TableHead className="text-right">Plafond</TableHead>
                <TableHead className="w-40">Utilisation</TableHead>
                <TableHead>Statut</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {lignes.map((ligne) => (
                <TableRow key={ligne.organism_id}>
                  <TableCell className="font-medium">
                    {ligne.nom}
                    {Object.keys(ligne.surcharges).length > 0 && (
                      <span className="ml-2 text-xs text-muted-foreground">(réglages propres)</span>
                    )}
                    {ligne.lignes_sans_cout > 0 && (
                      <span
                        className="ml-2 text-xs text-amber-700 dark:text-amber-300"
                        title="Appels dont le fournisseur n'a pas renvoyé de coût : non comptés dans le total"
                      >
                        {ligne.lignes_sans_cout} sans coût
                      </span>
                    )}
                  </TableCell>
                  <TableCell className="text-right">{formaterEuros(ligne.consomme_centimes)}</TableCell>
                  <TableCell className="text-right">{formaterEuros(ligne.reserve_centimes)}</TableCell>
                  <TableCell className="text-right">{formaterEuros(ligne.plafond_centimes)}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Progress value={pourcentageUtilise(ligne)} className="h-2" />
                      <span className="w-10 text-xs text-muted-foreground">{pourcentageUtilise(ligne)} %</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    <StatutBadge ligne={ligne} />
                  </TableCell>
                  <TableCell>
                    <Button variant="ghost" size="sm" onClick={() => setEdition(ligne.organism_id)}>
                      <Pencil className="mr-1 h-3 w-3" />
                      Modifier
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
              {lignes.length === 0 && (
                <TableRow>
                  <TableCell colSpan={7} className="text-center text-sm text-muted-foreground">
                    Aucun organisme.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        )}
      </Card>
      {ligneEnEdition && (
        <SurchargesOrganisme
          ligne={ligneEnEdition}
          onClose={() => setEdition(null)}
          onSaved={() => {
            onSaved();
            charger();
          }}
        />
      )}
    </div>
  );
};
