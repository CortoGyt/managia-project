"use client";

import { DatabaseBackup } from "lucide-react";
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
import { useEtatSauvegarde } from "@/hooks/useEtatSauvegarde";
import { formaterDateHeure } from "@/lib/utils";

function formaterTaille(octets: number | null): string {
    if (octets === null) return "—";
    if (octets < 1024 * 1024) return `${(octets / 1024).toFixed(1)} Ko`;
    return `${(octets / (1024 * 1024)).toFixed(1)} Mo`;
}

function formaterAge(heures: number): string {
    if (heures < 48) return `${Math.round(heures)} h`;
    return `${Math.floor(heures / 24)} jours`;
}

// Page /sauvegardes (SuperAdmin) : état de la sauvegarde quotidienne de MongoDB et historique sur 90 jours.
const Sauvegardes = () => {
    const { etat, erreur, recharger } = useEtatSauvegarde(true);

    return (
        <div className="pb-20">
            <Heading
                title="Sauvegardes"
                description="Sauvegarde quotidienne de la base MongoDB, chaque nuit à 2 h (UTC)."
                icon={DatabaseBackup}
                iconColor="text-emerald-500"
            />

            <div className="px-4 lg:px-8 mt-6 space-y-6">
                {erreur && (
                    <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                        <p className="text-sm font-medium">{erreur}</p>
                    </div>
                )}

                {etat && (
                    <div
                        className={
                            etat.en_alerte
                                ? "rounded-md border border-red-400 bg-red-100 px-4 py-3 text-red-700"
                                : "rounded-md border border-black/10 dark:border-white/10 px-4 py-3"
                        }
                    >
                        <p className="font-semibold">
                            {!etat.surveillee
                                ? "Surveillance inactive hors production"
                                : etat.en_alerte
                                    ? "Sauvegarde en retard"
                                    : "Sauvegarde à jour"}
                        </p>
                        <ul className="mt-2 text-sm space-y-1">
                            <li>
                                Dernière sauvegarde réussie :{" "}
                                {etat.derniere_reussite && etat.age_heures !== null
                                    ? `${formaterDateHeure(etat.derniere_reussite)} (il y a ${formaterAge(etat.age_heures)})`
                                    : "aucune enregistrée"}
                            </li>
                            <li>Taille de l&apos;archive : {formaterTaille(etat.taille_octets)}</li>
                            <li>
                                Dernier échec :{" "}
                                {etat.dernier_echec ? formaterDateHeure(etat.dernier_echec) : "aucun enregistré"}
                            </li>
                            <li>Alerte si la dernière réussite date de plus de 26 h (en production seulement).</li>
                            <li>
                                Vérifier sur le serveur :{" "}
                                <code className="text-xs">journalctl -t mongodb-backup --since &quot;2 days ago&quot;</code>
                            </li>
                        </ul>
                    </div>
                )}

                <div className="flex items-center justify-between">
                    <h3 className="text-lg font-semibold">Historique (90 jours)</h3>
                    <Button variant="outline" onClick={() => recharger()}>
                        Actualiser
                    </Button>
                </div>

                <Table>
                    <TableHeader>
                        <TableRow>
                            <TableHead>Date</TableHead>
                            <TableHead>Résultat</TableHead>
                            <TableHead>Taille</TableHead>
                        </TableRow>
                    </TableHeader>
                    <TableBody>
                        {(etat?.historique ?? []).map((ligne, index) => (
                            <TableRow key={`${ligne.date}-${index}`}>
                                <TableCell>{ligne.date ? formaterDateHeure(ligne.date) : "—"}</TableCell>
                                <TableCell
                                    className={ligne.resultat === "echec" ? "text-red-600 font-semibold" : "text-emerald-600"}
                                >
                                    {ligne.resultat === "echec" ? "Échec" : "Réussite"}
                                </TableCell>
                                <TableCell>{formaterTaille(ligne.taille_octets)}</TableCell>
                            </TableRow>
                        ))}
                        {etat && etat.historique.length === 0 && (
                            <TableRow>
                                <TableCell colSpan={3} className="text-center text-muted-foreground">
                                    Aucune sauvegarde enregistrée.
                                </TableCell>
                            </TableRow>
                        )}
                    </TableBody>
                </Table>
            </div>
        </div>
    );
};

export default Sauvegardes;
