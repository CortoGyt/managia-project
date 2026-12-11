"use client";

import React, { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import {
  eurosEnCentimes,
  pourcentEnPointsDeBase,
  tauxEnMicros,
  centimesEnTexte,
  pointsDeBaseEnTexte,
  microsEnTexte,
} from "@/lib/budgets";
import { ChampTexte, Message } from "./elements";
import { API, type ReglagesGlobaux } from "./types";

export const ReglagesGlobauxCard: React.FC<{ onSaved: () => void }> = ({ onSaved }) => {
  const authFetch = useAuthFetch();
  const [taux, setTaux] = useState("");
  const [marge, setMarge] = useState("");
  const [plafondOrganisme, setPlafondOrganisme] = useState("");
  const [plafondUtilisateur, setPlafondUtilisateur] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  const remplir = (reglages: ReglagesGlobaux) => {
    setTaux(microsEnTexte(reglages.taux_usd_eur_micros));
    setMarge(pointsDeBaseEnTexte(reglages.marge_bp));
    setPlafondOrganisme(centimesEnTexte(reglages.plafond_organisme_centimes));
    setPlafondUtilisateur(centimesEnTexte(reglages.plafond_utilisateur_centimes));
  };

  useEffect(() => {
    const charger = async () => {
      const resultat = await authFetch<ReglagesGlobaux>(`${API}/reglages`, { method: "GET" });
      if (resultat.success && resultat.data) {
        remplir(resultat.data);
      } else {
        setErreur(resultat.error || "Échec du chargement des réglages");
      }
    };
    charger();
  }, [authFetch]);

  const enregistrer = async () => {
    setErreur(null);
    setSucces(null);
    const tauxMicros = tauxEnMicros(taux);
    const margeBp = pourcentEnPointsDeBase(marge);
    const centimesOrganisme = eurosEnCentimes(plafondOrganisme);
    const centimesUtilisateur = eurosEnCentimes(plafondUtilisateur);
    if (tauxMicros === null || margeBp === null || centimesOrganisme === null || centimesUtilisateur === null) {
      setErreur("Une des valeurs saisies n'est pas un nombre valide (le taux doit être supérieur à 0).");
      return;
    }
    setEnCours(true);
    const resultat = await authFetch<ReglagesGlobaux>(`${API}/reglages`, {
      method: "PUT",
      body: JSON.stringify({
        taux_usd_eur_micros: tauxMicros,
        marge_bp: margeBp,
        plafond_organisme_centimes: centimesOrganisme,
        plafond_utilisateur_centimes: centimesUtilisateur,
      }),
    });
    setEnCours(false);
    if (resultat.success && resultat.data) {
      remplir(resultat.data);
      setSucces("Réglages globaux enregistrés.");
      onSaved();
    } else {
      setErreur(resultat.error || "Échec de l'enregistrement");
    }
  };

  return (
    <Card className="p-6">
      <h2 className="mb-1 text-lg font-semibold">Réglages globaux</h2>
      <p className="mb-4 text-sm text-muted-foreground">
        Valeurs appliquées à tous les organismes, sauf surcharge. Le prix facturé est le coût du fournisseur (en
        dollars) × taux × (1 + marge).
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        <ChampTexte
          id="taux"
          libelle="Taux de change"
          valeur={taux}
          onChange={setTaux}
          suffixe="€ pour 1 $"
          aide="Commun à tous les organismes."
        />
        <ChampTexte
          id="marge"
          libelle="Marge"
          valeur={marge}
          onChange={setMarge}
          suffixe="%"
          aide="Ajoutée au coût converti."
        />
        <ChampTexte
          id="plafond-organisme"
          libelle="Plafond mensuel par organisme"
          valeur={plafondOrganisme}
          onChange={setPlafondOrganisme}
          suffixe="€"
          aide="Bloque les requêtes de tous les utilisateurs de l'organisme."
        />
        <ChampTexte
          id="plafond-utilisateur"
          libelle="Plafond mensuel par utilisateur"
          valeur={plafondUtilisateur}
          onChange={setPlafondUtilisateur}
          suffixe="€"
          aide="Avertit l'utilisateur à 95 %, ne bloque jamais."
        />
      </div>
      <div className="mt-4 grid gap-3">
        {erreur && <Message type="erreur" texte={erreur} />}
        {succes && <Message type="succes" texte={succes} />}
        <div>
          <Button onClick={enregistrer} disabled={enCours}>
            {enCours ? "Enregistrement..." : "Enregistrer"}
          </Button>
        </div>
      </div>
    </Card>
  );
};
