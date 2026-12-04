"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuthFetch } from "@/hooks/useAuthFetch";

const TAUX_TVA = [
    { bp: 2000, libelle: "20 %" },
    { bp: 1000, libelle: "10 %" },
    { bp: 550, libelle: "5,5 %" },
    { bp: 210, libelle: "2,1 %" },
    { bp: 0, libelle: "0 % (exonéré)" },
];

// mt-0 : annule la marge haute du composant Input commun, pour s'aligner sur les listes déroulantes
const CLASSE_CHAMP = "h-10 mt-0";
const CLASSE_SELECT = "h-10 w-full px-3 text-sm border border-input rounded-md bg-background text-foreground";
const CLASSE_LIBELLE = "block text-sm font-semibold mb-1";

// « 12,5 » ou « 1 250 » -> 12.5 / 1250 ; null si vide ; NaN si illisible
function lireNombre(texte: string): number | null {
    const propre = texte.replace(/\s/g, "").replace(",", ".");
    if (!propre) return null;
    return Number(propre);
}

interface NouvelleFactureProps {
    nomsOrganismes: Record<string, string>;
    onFermer: () => void;
    onCree: (factureId: string) => void;
}

// Formulaire court de création d'une facture : émetteur, client et première ligne. Le reste se complète
// ensuite dans l'éditeur de brouillon.
const NouvelleFacture = ({ nomsOrganismes, onFermer, onCree }: NouvelleFactureProps) => {
    const authFetch = useAuthFetch();
    const [emetteurId, setEmetteurId] = useState("");
    const [clientId, setClientId] = useState("");
    const [description, setDescription] = useState("");
    const [quantite, setQuantite] = useState("1");
    const [prix, setPrix] = useState("");
    const [tauxTvaBp, setTauxTvaBp] = useState(2000);
    const [erreur, setErreur] = useState<string | null>(null);
    const [enCours, setEnCours] = useState(false);

    // Émetteur proposé : celui des factures de consommation, s'il est défini
    useEffect(() => {
        const lireEmetteur = async () => {
            const resultat = await authFetch<{ emetteur_id: string | null }>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/reglages/facturation`,
                { method: "GET" }
            );
            if (resultat.success && resultat.data?.emetteur_id) {
                setEmetteurId(resultat.data.emetteur_id);
            }
        };
        lireEmetteur();
    }, [authFetch]);

    const organismesTries = Object.entries(nomsOrganismes).sort((a, b) => a[1].localeCompare(b[1], "fr"));

    const creer = async () => {
        setErreur(null);
        const valeurQuantite = lireNombre(quantite);
        const valeurPrix = lireNombre(prix);
        if (!emetteurId || !clientId) {
            setErreur("Choisissez l'organisme émetteur et le client.");
            return;
        }
        if (emetteurId === clientId) {
            setErreur("L'émetteur et le client doivent être différents.");
            return;
        }
        if (!description.trim()) {
            setErreur("Description de la ligne manquante.");
            return;
        }
        if (valeurQuantite === null || !Number.isFinite(valeurQuantite) || valeurQuantite <= 0) {
            setErreur("Quantité invalide.");
            return;
        }
        if (valeurPrix === null || !Number.isFinite(valeurPrix) || valeurPrix < 0) {
            setErreur("Prix invalide.");
            return;
        }

        setEnCours(true);
        const resultat = await authFetch<{ _id: string }>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/`, {
            method: "POST",
            body: JSON.stringify({
                emetteur_id: emetteurId,
                client_id: clientId,
                lignes: [{
                    description: description.trim(),
                    quantite_centiemes: Math.round(valeurQuantite * 100),
                    prix_unitaire_ht_cents: Math.round(valeurPrix * 100),
                    taux_tva_bp: tauxTvaBp,
                }],
            }),
        });
        setEnCours(false);
        if (resultat.success && resultat.data?._id) {
            onCree(resultat.data._id);
        } else {
            setErreur(resultat.status === 422
                ? "Valeurs refusées par le serveur : vérifiez la ligne et les montants."
                : resultat.error || "La création a échoué.");
        }
    };

    return (
        <Card className="p-6 space-y-5">
            <h3 className="text-lg font-bold">Nouvelle facture</h3>
            <p className="text-xs text-muted-foreground">
                Une première ligne suffit : le brouillon s&apos;ouvre ensuite pour ajouter les autres lignes, les
                dates et les conditions, avant de l&apos;émettre.
            </p>

            {erreur && (
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                    <p className="text-sm font-medium">{erreur}</p>
                </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                    <label htmlFor="nf-emetteur" className={CLASSE_LIBELLE}>Organisme émetteur</label>
                    <select id="nf-emetteur" className={CLASSE_SELECT} value={emetteurId}
                        onChange={(e) => setEmetteurId(e.target.value)}>
                        <option value="">Choisir…</option>
                        {organismesTries.map(([id, nom]) => (
                            <option key={id} value={id}>{nom}</option>
                        ))}
                    </select>
                </div>
                <div>
                    <label htmlFor="nf-client" className={CLASSE_LIBELLE}>Client</label>
                    <select id="nf-client" className={CLASSE_SELECT} value={clientId}
                        onChange={(e) => setClientId(e.target.value)}>
                        <option value="">Choisir…</option>
                        {organismesTries.filter(([id]) => id !== emetteurId).map(([id, nom]) => (
                            <option key={id} value={id}>{nom}</option>
                        ))}
                    </select>
                </div>
            </div>

            <div className="grid grid-cols-12 gap-2 items-end">
                <div className="col-span-12 md:col-span-6">
                    <label className={CLASSE_LIBELLE}>Description</label>
                    <Input className={CLASSE_CHAMP} value={description} placeholder="ex : Formation IA générative"
                        onChange={(e) => setDescription(e.target.value)} />
                </div>
                <div className="col-span-4 md:col-span-2">
                    <label className={CLASSE_LIBELLE}>Quantité</label>
                    <Input className={CLASSE_CHAMP} value={quantite} inputMode="decimal"
                        onChange={(e) => setQuantite(e.target.value)} />
                </div>
                <div className="col-span-4 md:col-span-2">
                    <label className={CLASSE_LIBELLE}>Prix unitaire HT (€)</label>
                    <Input className={CLASSE_CHAMP} value={prix} inputMode="decimal"
                        onChange={(e) => setPrix(e.target.value)} />
                </div>
                <div className="col-span-4 md:col-span-2">
                    <label className={CLASSE_LIBELLE}>TVA</label>
                    <select className={CLASSE_SELECT} value={tauxTvaBp} onChange={(e) => setTauxTvaBp(Number(e.target.value))}>
                        {TAUX_TVA.map((taux) => (
                            <option key={taux.bp} value={taux.bp}>{taux.libelle}</option>
                        ))}
                    </select>
                </div>
            </div>

            <div className="flex gap-3 justify-end">
                <Button variant="outline" onClick={onFermer} disabled={enCours}>Annuler</Button>
                <Button onClick={creer} disabled={enCours}>{enCours ? "Création..." : "Créer le brouillon"}</Button>
            </div>
        </Card>
    );
};

export default NouvelleFacture;
