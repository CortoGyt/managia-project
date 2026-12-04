"use client";

import { useCallback, useEffect, useState } from "react";
import { Receipt } from "lucide-react";
import { Heading } from "@/components/format/heading";
import { Button } from "@/components/ui/button";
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

// Document renvoyé par GET /factures/ (champs utilisés par la liste)
interface Facture {
    _id: string;
    type: "facture" | "avoir";
    statut: "brouillon" | "emise" | "payee" | "annulee";
    numero: string | null;
    client_id: string | null;
    client: { nom: string } | null;
    total_ht_cents: number;
    total_ttc_cents: number;
    date_emission: string | null;
    created_at: string;
}

interface OrganismeResume {
    _id: string;
    nom: string;
}

const LIBELLES_STATUT: Record<Facture["statut"], string> = {
    brouillon: "Brouillon",
    emise: "Émise",
    payee: "Payée",
    annulee: "Annulée",
};

const COULEURS_STATUT: Record<Facture["statut"], string> = {
    brouillon: "text-slate-500",
    emise: "text-blue-600 dark:text-blue-400",
    payee: "text-emerald-600 dark:text-emerald-400",
    annulee: "text-red-600",
};

const FORMAT_EUROS = new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" });

function formaterMontant(cents: number): string {
    return FORMAT_EUROS.format(cents / 100);
}

function formaterDate(valeur: string | null): string {
    if (!valeur) return "—";
    return new Date(valeur).toLocaleDateString("fr-FR");
}

// Page /facturation : liste des factures et avoirs, filtre par statut, téléchargement du PDF.
const Facturation = () => {
    const authFetch = useAuthFetch();
    const { user } = useUser();
    const estSuperAdmin = user?.roles?.includes("SuperAdmin") ?? false;

    const [factures, setFactures] = useState<Facture[]>([]);
    const [nomsOrganismes, setNomsOrganismes] = useState<Record<string, string>>({});
    const [statut, setStatut] = useState<string>("");
    const [chargement, setChargement] = useState(true);
    const [erreur, setErreur] = useState<string | null>(null);
    const [telechargementId, setTelechargementId] = useState<string | null>(null);

    const chargerFactures = useCallback(async () => {
        setChargement(true);
        const filtre = statut ? `&statut=${statut}` : "";
        const resultat = await authFetch<Facture[]>(
            `${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/?limit=200${filtre}`,
            { method: "GET" }
        );
        if (resultat.success && resultat.data) {
            setFactures(resultat.data);
            setErreur(null);
        } else {
            setErreur("Impossible de charger les factures.");
        }
        setChargement(false);
    }, [authFetch, statut]);

    useEffect(() => {
        chargerFactures();
    }, [chargerFactures]);

    // Un brouillon n'a pas encore de copie figée du client : son nom vient de la liste des organismes
    // (route réservée au SuperAdmin, le seul à voir des brouillons).
    useEffect(() => {
        if (!estSuperAdmin) return;
        const chargerOrganismes = async () => {
            const resultat = await authFetch<OrganismeResume[]>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
                { method: "GET" }
            );
            if (resultat.success && resultat.data) {
                const noms: Record<string, string> = {};
                for (const organisme of resultat.data) noms[organisme._id] = organisme.nom;
                setNomsOrganismes(noms);
            }
        };
        chargerOrganismes();
    }, [authFetch, estSuperAdmin]);

    const nomClient = (facture: Facture): string =>
        facture.client?.nom ?? (facture.client_id ? nomsOrganismes[facture.client_id] ?? facture.client_id : "—");

    const telechargerPdf = async (facture: Facture) => {
        setTelechargementId(facture._id);
        try {
            const reponse = await fetch(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/${facture._id}/pdf`,
                { credentials: "include" }
            );
            if (!reponse.ok) throw new Error(`HTTP ${reponse.status}`);
            const blob = await reponse.blob();
            const url = URL.createObjectURL(blob);
            const lien = document.createElement("a");
            lien.href = url;
            lien.download = `${facture.numero ?? `brouillon-${facture._id}`}.pdf`;
            document.body.appendChild(lien);
            lien.click();
            lien.remove();
            URL.revokeObjectURL(url);
        } catch (e) {
            console.error("Téléchargement du PDF impossible", e);
            alert("Le PDF n'a pas pu être téléchargé.");
        } finally {
            setTelechargementId(null);
        }
    };

    return (
        <div className="pb-20">
            <Heading
                title="Facturation"
                description={
                    estSuperAdmin
                        ? "Factures et avoirs de la plateforme."
                        : "Factures et avoirs adressés à votre organisme."
                }
                icon={Receipt}
                iconColor="text-green-600"
            />

            <div className="px-4 lg:px-8 mt-6 space-y-4">
                <div className="flex items-center gap-3">
                    <label htmlFor="filtre-statut" className="text-sm font-medium">Statut</label>
                    <select
                        id="filtre-statut"
                        value={statut}
                        onChange={(e) => setStatut(e.target.value)}
                        className="px-3 py-2 text-sm border border-input rounded-md bg-background text-foreground"
                    >
                        <option value="">Tous</option>
                        {estSuperAdmin && <option value="brouillon">Brouillons</option>}
                        <option value="emise">Émises</option>
                        <option value="payee">Payées</option>
                    </select>
                </div>

                {erreur && (
                    <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                        <p className="text-sm font-medium">{erreur}</p>
                    </div>
                )}

                <Table>
                    <TableHeader>
                        <TableRow>
                            <TableHead>Numéro</TableHead>
                            <TableHead>Type</TableHead>
                            <TableHead>Statut</TableHead>
                            <TableHead>Client</TableHead>
                            <TableHead>Date</TableHead>
                            <TableHead className="text-right">Total HT</TableHead>
                            <TableHead className="text-right">Total TTC</TableHead>
                            <TableHead>PDF</TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {factures.map((facture) => (
                            <TableRow key={facture._id}>
                                <TableCell>{facture.numero ?? "—"}</TableCell>
                                <TableCell>{facture.type === "avoir" ? "Avoir" : "Facture"}</TableCell>
                                <TableCell className={COULEURS_STATUT[facture.statut]}>
                                    {LIBELLES_STATUT[facture.statut]}
                                </TableCell>
                                <TableCell>{nomClient(facture)}</TableCell>
                                <TableCell>{formaterDate(facture.date_emission ?? facture.created_at)}</TableCell>
                                <TableCell className="text-right">{formaterMontant(facture.total_ht_cents)}</TableCell>
                                <TableCell className="text-right">{formaterMontant(facture.total_ttc_cents)}</TableCell>
                                <TableCell>
                                    <Button
                                        variant="outline"
                                        size="sm"
                                        disabled={telechargementId === facture._id}
                                        onClick={() => telechargerPdf(facture)}
                                    >
                                        {facture.statut === "brouillon" ? "Aperçu" : "Télécharger"}
                                    </Button>
                                </TableCell>
                            </TableRow>
                        ))}
                        {!chargement && factures.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={8} className="text-center text-muted-foreground">
                                    Aucun document.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </div>
        </div>
    );
};

export default Facturation;
