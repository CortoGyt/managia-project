"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuthFetch } from "@/hooks/useAuthFetch";

// Compte rendu de POST /factures/consommation/generer
interface CompteRendu {
    periode: string;
    crees: { organism_id: string; nom: string | null; total_ht_cents: number | null; total_ttc_cents: number | null }[];
    deja_factures: { organism_id: string; nom: string | null; statut: string | null }[];
    ignores: { organism_id: string; nom?: string | null; raison: string }[];
}

const FORMAT_EUROS = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });
const CLASSE_SELECT = "h-10 px-3 text-sm border border-input rounded-md bg-background text-foreground";

// Mois précédent au format AAAA-MM (le dernier mois terminé)
function moisPrecedent(): string {
    const maintenant = new Date();
    const date = new Date(maintenant.getFullYear(), maintenant.getMonth() - 1, 1);
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

interface ConsommationMensuelleProps {
    nomsOrganismes: Record<string, string>;
    onGenere: () => void;
}

// Encadré du SuperAdmin : organisme émetteur et génération des brouillons de consommation d'un mois.
const ConsommationMensuelle = ({ nomsOrganismes, onGenere }: ConsommationMensuelleProps) => {
    const authFetch = useAuthFetch();
    const [emetteurId, setEmetteurId] = useState<string>("");
    const [emetteurChoisi, setEmetteurChoisi] = useState<string>("");
    const [emetteurNom, setEmetteurNom] = useState<string | null>(null);
    const [periode, setPeriode] = useState<string>(moisPrecedent());
    const [compteRendu, setCompteRendu] = useState<CompteRendu | null>(null);
    const [erreur, setErreur] = useState<string | null>(null);
    const [enCours, setEnCours] = useState(false);

    useEffect(() => {
        const lireEmetteur = async () => {
            const resultat = await authFetch<{ emetteur_id: string | null; nom: string | null }>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/reglages/facturation`,
                { method: "GET" }
            );
            if (resultat.success && resultat.data) {
                setEmetteurId(resultat.data.emetteur_id ?? "");
                setEmetteurChoisi(resultat.data.emetteur_id ?? "");
                setEmetteurNom(resultat.data.nom);
            }
        };
        lireEmetteur();
    }, [authFetch]);

    const nomDe = (id: string, nom?: string | null) => nom ?? nomsOrganismes[id] ?? id;

    const enregistrerEmetteur = async () => {
        if (!emetteurChoisi || emetteurChoisi === emetteurId) return;
        if (!confirm(`Définir « ${nomDe(emetteurChoisi)} » comme organisme émetteur des factures de consommation ?`)) return;
        setErreur(null);
        setEnCours(true);
        const resultat = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/reglages/facturation`, {
            method: "PUT",
            body: JSON.stringify({ emetteur_id: emetteurChoisi }),
        });
        setEnCours(false);
        if (resultat.success) {
            setEmetteurId(emetteurChoisi);
            setEmetteurNom(nomsOrganismes[emetteurChoisi] ?? null);
        } else {
            setErreur(resultat.error || "L'organisme émetteur n'a pas pu être enregistré.");
        }
    };

    const generer = async () => {
        if (!periode) return;
        if (!confirm(`Générer les brouillons de consommation de ${periode} ? Rien ne sera émis.`)) return;
        setErreur(null);
        setCompteRendu(null);
        setEnCours(true);
        const resultat = await authFetch<CompteRendu>(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/consommation/generer`,
            { method: "POST", body: JSON.stringify({ periode }) }
        );
        setEnCours(false);
        if (resultat.success && resultat.data) {
            setCompteRendu(resultat.data);
            onGenere();
        } else {
            setErreur(resultat.error || "La génération a échoué.");
        }
    };

    const organismesTries = Object.entries(nomsOrganismes).sort((a, b) => a[1].localeCompare(b[1], "fr"));

    return (
        <Card className="p-6 space-y-5">
            <h3 className="text-lg font-bold">Facturation de la consommation</h3>

            {erreur && (
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                    <p className="text-sm font-medium">{erreur}</p>
                </div>
            )}

            <div className="flex flex-wrap items-end gap-3">
                <div>
                    <label htmlFor="emetteur" className="block text-sm font-semibold mb-1">Organisme émetteur</label>
                    <select
                        id="emetteur"
                        className={CLASSE_SELECT}
                        value={emetteurChoisi}
                        onChange={(e) => setEmetteurChoisi(e.target.value)}
                    >
                        <option value="">Non défini</option>
                        {/* L'émetteur enregistré reste visible même s'il n'est pas dans la liste des organismes */}
                        {emetteurId && !nomsOrganismes[emetteurId] && (
                            <option value={emetteurId}>{emetteurNom ?? `Organisme introuvable (${emetteurId})`}</option>
                        )}
                        {organismesTries.map(([id, nom]) => (
                            <option key={id} value={id}>{nom}</option>
                        ))}
                    </select>
                </div>
                <Button
                    variant="outline"
                    disabled={enCours || !emetteurChoisi || emetteurChoisi === emetteurId}
                    onClick={enregistrerEmetteur}
                >
                    Enregistrer l&apos;émetteur
                </Button>
            </div>

            <div className="flex flex-wrap items-end gap-3">
                <div>
                    <label htmlFor="periode" className="block text-sm font-semibold mb-1">Mois à facturer</label>
                    <Input
                        id="periode"
                        type="month"
                        className="h-10 mt-0"
                        value={periode}
                        onChange={(e) => setPeriode(e.target.value)}
                    />
                </div>
                <Button disabled={enCours || !periode || !emetteurId} onClick={generer}>
                    {enCours ? "En cours..." : "Générer les brouillons"}
                </Button>
            </div>
            <p className="text-xs text-muted-foreground">
                Un brouillon par organisme ayant consommé sur le mois (mois terminé seulement). Relancer est sans
                risque : un organisme déjà facturé pour ce mois n&apos;est pas refacturé.
            </p>

            {compteRendu && (
                <div className="text-sm space-y-2 rounded-md border border-black/10 dark:border-white/10 p-4">
                    <p className="font-semibold">Compte rendu pour {compteRendu.periode}</p>
                    <p>Brouillons créés : {compteRendu.crees.length}</p>
                    <ul className="list-disc pl-6">
                        {compteRendu.crees.map((cree) => (
                            <li key={cree.organism_id}>
                                {nomDe(cree.organism_id, cree.nom)} :{" "}
                                {cree.total_ht_cents != null ? FORMAT_EUROS.format(cree.total_ht_cents / 100) : "—"} HT
                            </li>
                        ))}
                    </ul>
                    {compteRendu.deja_factures.length > 0 && (
                        <>
                            <p>Déjà facturés pour ce mois : {compteRendu.deja_factures.length}</p>
                            <ul className="list-disc pl-6">
                                {compteRendu.deja_factures.map((deja) => (
                                    <li key={deja.organism_id}>{nomDe(deja.organism_id, deja.nom)}</li>
                                ))}
                            </ul>
                        </>
                    )}
                    {compteRendu.ignores.length > 0 && (
                        <>
                            <p>Ignorés : {compteRendu.ignores.length}</p>
                            <ul className="list-disc pl-6">
                                {compteRendu.ignores.map((ignore) => (
                                    <li key={ignore.organism_id}>
                                        {nomDe(ignore.organism_id, ignore.nom)} : {ignore.raison}
                                    </li>
                                ))}
                            </ul>
                        </>
                    )}
                    {compteRendu.crees.length === 0 && compteRendu.deja_factures.length === 0 && compteRendu.ignores.length === 0 && (
                        <p className="text-muted-foreground">Aucune consommation sur ce mois.</p>
                    )}
                </div>
            )}
        </Card>
    );
};

export default ConsommationMensuelle;
