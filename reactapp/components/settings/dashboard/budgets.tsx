"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle, Pencil, Wallet } from "lucide-react";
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
import { useUser } from "@/components/user/UserContext";

const API = process.env.NEXT_PUBLIC_API_BASE_URL;

interface ReglagesGlobaux {
  taux_usd_eur_micros: number;
  marge_bp: number;
  plafond_organisme_centimes: number;
  plafond_utilisateur_centimes: number;
}

interface Surcharges {
  marge_bp?: number;
  plafond_organisme_centimes?: number;
  plafond_utilisateur_centimes?: number;
}

interface SituationOrganisme {
  mois: string;
  consomme_centimes: number;
  reserve_centimes: number;
  engage_centimes: number;
  plafond_centimes: number;
  plafond_utilisateur_centimes: number;
  marge_bp: number;
  lignes_sans_cout: number;
  depasse: boolean;
  en_alerte: boolean;
  surcharges: Surcharges;
}

interface LigneOrganisme extends SituationOrganisme {
  organism_id: string;
  nom: string;
}

type ChampSurchargeable = keyof Surcharges;

// ---------- Conversions entre l'affichage et les unités de l'API ----------

const formaterEuros = (centimes: number): string =>
  (centimes / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });

const formaterMois = (mois: string): string => {
  const [annee, numero] = mois.split("-").map(Number);
  return new Date(annee, numero - 1, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
};

const lireNombre = (texte: string): number => Number(texte.replace(",", ".").trim());

const eurosEnCentimes = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur < 0) return null;
  return Math.round(valeur * 100);
};

const pourcentEnPointsDeBase = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur < 0) return null;
  return Math.round(valeur * 100);
};

const tauxEnMicros = (texte: string): number | null => {
  const valeur = lireNombre(texte);
  if (!Number.isFinite(valeur) || valeur <= 0) return null;
  return Math.round(valeur * 1_000_000);
};

const centimesEnTexte = (centimes: number): string => (centimes / 100).toFixed(2).replace(".", ",");
const pointsDeBaseEnTexte = (pointsDeBase: number): string => (pointsDeBase / 100).toString().replace(".", ",");
const microsEnTexte = (micros: number): string => (micros / 1_000_000).toString().replace(".", ",");

const pourcentageUtilise = (ligne: SituationOrganisme): number => {
  if (ligne.plafond_centimes <= 0) return 100;
  return Math.min(100, Math.round((ligne.engage_centimes / ligne.plafond_centimes) * 100));
};

// ---------- Éléments d'affichage ----------

const StatutBadge: React.FC<{ ligne: SituationOrganisme }> = ({ ligne }) => {
  if (ligne.depasse) {
    return (
      <span className="rounded px-2 py-0.5 text-xs font-medium bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300">
        Plafond atteint
      </span>
    );
  }
  if (ligne.en_alerte) {
    return (
      <span className="rounded px-2 py-0.5 text-xs font-medium bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300">
        Proche du plafond
      </span>
    );
  }
  return (
    <span className="rounded px-2 py-0.5 text-xs font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-300">
      Normal
    </span>
  );
};

const ChampTexte: React.FC<{
  id: string;
  libelle: string;
  valeur: string;
  onChange: (valeur: string) => void;
  suffixe: string;
  aide?: string;
  disabled?: boolean;
}> = ({ id, libelle, valeur, onChange, suffixe, aide, disabled }) => (
  <div className="grid gap-1">
    <label htmlFor={id} className="text-sm font-medium">
      {libelle}
    </label>
    <div className="flex items-center gap-2">
      <input
        id={id}
        inputMode="decimal"
        value={valeur}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="w-36 rounded-md border border-input bg-transparent px-3 py-1.5 text-sm text-foreground disabled:cursor-not-allowed disabled:opacity-50"
      />
      <span className="text-sm text-muted-foreground">{suffixe}</span>
    </div>
    {aide && <p className="text-xs text-muted-foreground">{aide}</p>}
  </div>
);

const Message: React.FC<{ type: "erreur" | "succes"; texte: string }> = ({ type, texte }) => (
  <div
    className={
      type === "erreur"
        ? "flex items-center gap-2 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800 dark:border-red-800 dark:bg-red-900/20 dark:text-red-300"
        : "flex items-center gap-2 rounded border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800 dark:border-emerald-800 dark:bg-emerald-900/20 dark:text-emerald-300"
    }
  >
    {type === "erreur" ? <AlertCircle className="h-4 w-4" /> : <CheckCircle className="h-4 w-4" />}
    {texte}
  </div>
);

// ---------- Réglages globaux (SuperAdmin) ----------

const ReglagesGlobauxCard: React.FC<{ onSaved: () => void }> = ({ onSaved }) => {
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

// ---------- Modification des surcharges d'un organisme (SuperAdmin) ----------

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

const SurchargesOrganisme: React.FC<{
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

// ---------- Tableau des organismes (SuperAdmin) ----------

const TableauOrganismes: React.FC<{ rechargement: number; onSaved: () => void }> = ({ rechargement, onSaved }) => {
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

// ---------- Vue d'un Admin sur son organisme (lecture seule) ----------

const BudgetOrganismeAdmin: React.FC<{ organismId: string }> = ({ organismId }) => {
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

// ---------- Page ----------

const Budgets: React.FC = () => {
  const { user } = useUser();
  const [rechargement, setRechargement] = useState(0);
  const estSuperAdmin = user?.roles?.includes("SuperAdmin");
  const estAdmin = user?.roles?.includes("Admin");

  return (
    <div className="grid gap-6">
      <div className="flex items-center gap-2">
        <Wallet className="h-5 w-5" />
        <h1 className="text-xl font-semibold">Budgets et tarifs</h1>
      </div>
      {estSuperAdmin && (
        <>
          <ReglagesGlobauxCard onSaved={() => setRechargement((precedent) => precedent + 1)} />
          <TableauOrganismes
            rechargement={rechargement}
            onSaved={() => setRechargement((precedent) => precedent + 1)}
          />
        </>
      )}
      {!estSuperAdmin && estAdmin && user?.organism_id && <BudgetOrganismeAdmin organismId={user.organism_id} />}
      {!estSuperAdmin && !estAdmin && <p className="text-sm text-muted-foreground">Accès réservé aux administrateurs.</p>}
    </div>
  );
};

export default Budgets;
