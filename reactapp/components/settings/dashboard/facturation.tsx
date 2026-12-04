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
import EditeurBrouillon from "@/components/settings/dashboard/facturation/editeur-brouillon";
import ConsommationMensuelle from "@/components/settings/dashboard/facturation/consommation-mensuelle";
import NouvelleFacture from "@/components/settings/dashboard/facturation/nouvelle-facture";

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

type Action = "emettre" | "payee" | "avoir" | "supprimer";

// Méthode, chemin, question de confirmation et message de réussite de chaque action
function decrireAction(action: Action, facture: Facture) {
    const nom = facture.numero ?? "ce brouillon";
    switch (action) {
        case "emettre":
            return {
                methode: "POST",
                chemin: `/factures/${facture._id}/emettre`,
                question: `Émettre ${nom} ? Un numéro lui sera attribué et il ne sera plus modifiable.`,
                reussite: "Document émis.",
            };
        case "payee":
            return {
                methode: "POST",
                chemin: `/factures/${facture._id}/marquer-payee`,
                question: `Marquer ${nom} comme payée ? C'est définitif.`,
                reussite: "Facture marquée payée.",
            };
        case "avoir":
            return {
                methode: "POST",
                chemin: `/factures/${facture._id}/avoir`,
                question: `Créer un avoir sur ${nom} ? Ses lignes seront copiées dans un brouillon d'avoir, à émettre ensuite.`,
                reussite: "Brouillon d'avoir créé.",
            };
        case "supprimer":
            return {
                methode: "DELETE",
                chemin: `/factures/${facture._id}`,
                question: `Supprimer ${nom} ? Cette action est définitive.`,
                reussite: "Brouillon supprimé.",
            };
    }
}

// Actions possibles selon le type et le statut du document
function actionsPossibles(facture: Facture): { action: Action; libelle: string }[] {
    if (facture.statut === "brouillon") {
        return [
            { action: "emettre", libelle: "Émettre" },
            { action: "supprimer", libelle: "Supprimer" },
        ];
    }
    if (facture.type === "facture" && facture.statut === "emise") {
        return [
            { action: "payee", libelle: "Marquer payée" },
            { action: "avoir", libelle: "Créer un avoir" },
        ];
    }
    if (facture.type === "facture" && facture.statut === "payee") {
        return [{ action: "avoir", libelle: "Créer un avoir" }];
    }
    return [];
}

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
    const [actionEnCoursId, setActionEnCoursId] = useState<string | null>(null);
    const [reussite, setReussite] = useState<string | null>(null);
    const [brouillonEnEdition, setBrouillonEnEdition] = useState<string | null>(null);
    const [nouvelleFactureOuverte, setNouvelleFactureOuverte] = useState(false);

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

    const executerAction = async (facture: Facture, action: Action) => {
        const { methode, chemin, question, reussite: messageReussite } = decrireAction(action, facture);
        if (!confirm(question)) return;
        setActionEnCoursId(facture._id);
        setErreur(null);
        setReussite(null);
        const resultat = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}${chemin}`, { method: methode });
        if (resultat.success) {
            setReussite(messageReussite);
            await chargerFactures();
        } else {
            setErreur(resultat.error || "L'action a échoué.");
        }
        setActionEnCoursId(null);
    };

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
                {estSuperAdmin && (
                    <ConsommationMensuelle nomsOrganismes={nomsOrganismes} onGenere={chargerFactures} />
                )}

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
                    {estSuperAdmin && (
                        <Button
                            className="ml-auto"
                            disabled={nouvelleFactureOuverte}
                            onClick={() => {
                                setReussite(null);
                                setBrouillonEnEdition(null);
                                setNouvelleFactureOuverte(true);
                            }}
                        >
                            Nouvelle facture
                        </Button>
                    )}
                </div>

                {nouvelleFactureOuverte && (
                    <NouvelleFacture
                        nomsOrganismes={nomsOrganismes}
                        onFermer={() => setNouvelleFactureOuverte(false)}
                        onCree={async (factureId) => {
                            setNouvelleFactureOuverte(false);
                            setErreur(null);
                            setReussite("Brouillon créé : complétez-le ci-dessous, puis émettez-le depuis la liste.");
                            setBrouillonEnEdition(factureId);
                            await chargerFactures();
                        }}
                    />
                )}

                {erreur && (
                    <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                        <p className="text-sm font-medium">{erreur}</p>
                    </div>
                )}
                {reussite && (
                    <div className="bg-emerald-100 border border-emerald-400 text-emerald-800 px-4 py-3 rounded">
                        <p className="text-sm font-medium">{reussite}</p>
                    </div>
                )}

                {brouillonEnEdition && (
                    <EditeurBrouillon
                        key={brouillonEnEdition}
                        factureId={brouillonEnEdition}
                        onFermer={() => setBrouillonEnEdition(null)}
                        onEnregistre={async () => {
                            setBrouillonEnEdition(null);
                            setErreur(null);
                            setReussite("Brouillon enregistré.");
                            await chargerFactures();
                        }}
                    />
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
                            <TableHead className="text-right whitespace-nowrap">Total TTC</TableHead>
                            <TableHead>PDF</TableHead>
                            {estSuperAdmin && <TableHead>Actions</TableHead>}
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
                                {estSuperAdmin && (
                                    <TableCell>
                                        <div className="flex flex-wrap gap-2">
                                            {facture.statut === "brouillon" && (
                                                <Button
                                                    variant="outline"
                                                    size="sm"
                                                    disabled={actionEnCoursId !== null}
                                                    onClick={() => {
                                                        setReussite(null);
                                                        setBrouillonEnEdition(facture._id);
                                                        window.scrollTo({ top: 0, behavior: "smooth" });
                                                    }}
                                                >
                                                    Modifier
                                                </Button>
                                            )}
                                            {actionsPossibles(facture).map(({ action, libelle }) => (
                                                <Button
                                                    key={action}
                                                    variant={action === "supprimer" ? "destructive" : "outline"}
                                                    size="sm"
                                                    disabled={actionEnCoursId !== null}
                                                    onClick={() => executerAction(facture, action)}
                                                >
                                                    {libelle}
                                                </Button>
                                            ))}
                                        </div>
                                    </TableCell>
                                )}
                            </TableRow>
                        ))}
                        {!chargement && factures.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={estSuperAdmin ? 9 : 8} className="text-center text-muted-foreground">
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
