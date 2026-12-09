"use client";

import React, { useState } from 'react';
import { Upload, FileText, CheckCircle2, AlertCircle, X, Loader2, Download, Table as TableIcon, Send } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import CreateFormateurModal from "@/components/modals/CreateFormateurModal";
import ActivationLinksList, { ActivationLinkItem } from "@/components/settings/dashboard/ActivationLinksList";
import CsvImportGuide, { CSV_HEADERS, CSV_EXAMPLE_ROWS } from "@/components/settings/dashboard/CsvImportGuide";
import { messageErreur } from "@/lib/erreurs";
import { FormateurRefuse, LigneApercu, ReponseApercu, ReponseConfirmation } from "./import-csv-types";

interface UserImportCSVProps {
    onImportComplete?: () => void;
    // pour les tests : permet d'injecter des données d'aperçu afin que l'interface affiche le bouton de création sans téléverser de fichier
    initialPreviewData?: LigneApercu[];
    // Contexte d'organisme pour créer les formateurs manquants
    organism_id?: string;
}

const UserImportCSV = ({ onImportComplete, initialPreviewData, organism_id }: UserImportCSVProps) => {
    const [file, setFile] = useState<File | null>(null);
    const [status, setStatus] = useState<'idle' | 'uploading' | 'preview' | 'confirming' | 'success' | 'error' | 'missing_formateurs'>('idle');
    const [message, setMessage] = useState("");
    const [previewData, setPreviewData] = useState<LigneApercu[]>(initialPreviewData || []);
    const [formateurs_validation, setFormateurs_validation] = useState<ReponseApercu["formateurs_validation"]>(null);
    // Liens d'activation des formés créés (renvoyés par l'API uniquement quand l'envoi de mail est désactivé)
    const [activationLinks, setActivationLinks] = useState<ActivationLinkItem[]>([]);
    const authFetch = useAuthFetch();

    // État du modal CreateFormateurModal
    const [showFormateurModal, setShowFormateurModal] = useState(false);
    const [selectedMissingFormateur, setSelectedMissingFormateur] = useState<FormateurRefuse | null>(null);

    const telechargerTemplate = () => {
        const lines = [CSV_HEADERS.join(",")];
        for (const row of CSV_EXAMPLE_ROWS) {
            lines.push(row.join(","));
        }
        const csvContent = lines.join("\n");
        const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.setAttribute("download", "modele_import_utilisateurs.csv");
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
    };

    const gererChangementFichier = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
            setStatus('idle');
            setMessage("");
        }
    };

    const gererEnvoiInitial = async () => {
        if (!file) return;
        setStatus('uploading');
        const formData = new FormData();
        formData.append('file', file);

        try {
            // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
            const result = await authFetch<ReponseApercu>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/import/process`, {
                method: 'POST',
                body: formData,
            });

            // Vérifie si la validation des formateurs a échoué (formateurs manquants)
            const rapport = result.data?.formateurs_validation;
            if (rapport && (rapport.missing_formateurs?.length ?? 0) > 0) {
                setFormateurs_validation(rapport);
                setStatus('missing_formateurs');
                return;
            }

            if (!result.success || !result.data) {
                throw new Error(result.error || "Erreur d'analyse");
            }

            setPreviewData(result.data.preview);
            setStatus('preview');
        } catch (error: unknown) {
            setStatus('error');
            setMessage(messageErreur(error, "Erreur d'analyse"));
        }
    };

    const gererConfirmationImport = async () => {
        setStatus('confirming');
        try {
            // Utilise le hook useAuthFetch : le jeton est envoyé via un cookie HttpOnly
            const result = await authFetch<ReponseConfirmation>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/import/confirm`, {
                method: 'POST',
                body: JSON.stringify(previewData),
            });

            if (!result.success) {
                throw new Error(result.error || "Erreur lors de l'enregistrement final");
            }

            // Même avec des erreurs de ligne, l'import a pu créer des utilisateurs et des groupes
            invaliderUtilisateurs();

            // Si le backend signale des erreurs dans les détails, on traite cela comme un échec et on les affiche à l'utilisateur
            const details: Partial<ReponseConfirmation> = result.data?.details || (result.data || {});
            if (details && Array.isArray(details.errors) && details.errors.length > 0) {
                // garde l'utilisateur sur l'aperçu et affiche les erreurs pour qu'il puisse traiter le formateur manquant
                setStatus('preview');
                setMessage(details.errors.map((erreur) => (
                    typeof erreur === 'string'
                        ? erreur
                        : `${erreur.error_message}${erreur.row_context ? ` (${erreur.row_context})` : ''}`
                )).join('\n'));
                return;
            }

            setStatus('success');
            setMessage("Données enregistrées, organismes liés et groupes mis à jour.");

            // Liens d'activation à transmettre : on reste sur l'écran de succès jusqu'au clic sur « Terminer »,
            // sinon le callback masquerait la liste au bout de 1,5 s, alors qu'elle n'est affichée qu'une fois.
            const links: ActivationLinkItem[] = Array.isArray(details.activation_links) ? details.activation_links : [];
            if (links.length > 0) {
                setActivationLinks(links);
                return;
            }

            // Appelle le callback une fois l'import réussi
            if (onImportComplete) {
                setTimeout(() => onImportComplete(), 1500);
            }
        } catch (error: unknown) {
            setStatus('error');
            setMessage(messageErreur(error, "Erreur lors de l'enregistrement final"));
        }
    };

    const reset = () => {
        setFile(null);
        setPreviewData([]);
        setFormateurs_validation(null);
        setActivationLinks([]);
        setStatus('idle');
        setMessage("");
        setShowFormateurModal(false);
        setSelectedMissingFormateur(null);
    };


    return (
        <div className="space-y-6 animate-in fade-in duration-500 pb-10">
            {/* En-tête */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h2 className="text-2xl font-bold tracking-tight text-foreground">Importation massive</h2>
                    <p className="text-muted-foreground">Gestion des utilisateurs, organismes et groupes via CSV.</p>
                </div>
                <Button onClick={telechargerTemplate} variant="outline" className="flex items-center gap-2 border-blue-200 dark:border-blue-900 text-blue-600 dark:text-blue-400">
                    <Download className="w-4 h-4" /> Template CSV
                </Button>
            </div>

            {(status === 'idle' || status === 'uploading' || status === 'error') && <CsvImportGuide />}

            {status === 'idle' || status === 'uploading' || status === 'error' ? (
                <Card className="p-10 border-dashed border-2 flex flex-col items-center justify-center space-y-4 bg-muted/20">
                    <div className="p-4 bg-blue-500/10 rounded-full text-blue-600"><Upload className="w-10 h-10" /></div>
                    {!file ? (
                        <label className="cursor-pointer">
                            <span className="bg-primary text-primary-foreground px-6 py-2 rounded-lg font-bold inline-block hover:opacity-90 transition-opacity">Choisir un fichier</span>
                            <input type="file" accept=".csv" className="hidden" onChange={gererChangementFichier} />
                        </label>
                    ) : (
                        <div className="flex flex-col items-center gap-4">
                            <div className="flex items-center gap-3 p-3 bg-background border border-border rounded-xl min-w-[280px] shadow-sm">
                                <FileText className="w-8 h-8 text-blue-500" />
                                <div className="flex-1 overflow-hidden">
                                    <p className="text-sm font-bold text-foreground truncate">
                                        {file.name}
                                    </p>
                                    <p className="text-[10px] text-muted-foreground">{"Prêt pour l'analyse"}</p>
                                </div>
                                <X
                                    className="w-4 h-4 cursor-pointer text-muted-foreground hover:text-destructive transition-colors"
                                    onClick={() => setFile(null)}
                                />
                            </div>
                            <Button onClick={gererEnvoiInitial} disabled={status === 'uploading'} className="w-full">
                                {status === 'uploading' ? <Loader2 className="animate-spin mr-2" /> : <TableIcon className="mr-2 w-4 h-4" />}
                                Analyser le fichier
                            </Button>
                        </div>
                    )}
                    {status === 'error' && <p className="text-destructive text-sm flex items-center gap-2 font-medium"><AlertCircle className="w-4 h-4"/> {message}</p>}
                </Card>
            ) : status === 'missing_formateurs' ? (
                <div className="space-y-4">
                    <Card className="p-6 border-orange-500/30 bg-orange-500/5">
                        <div className="flex items-start gap-3">
                            <AlertCircle className="w-5 h-5 text-orange-600 mt-0.5 flex-shrink-0" />
                            <div>
                                <h3 className="font-semibold text-orange-900 dark:text-orange-100">Formateurs à corriger</h3>
                                <p className="text-sm text-orange-800 dark:text-orange-200 mt-1">
                                    {formateurs_validation?.total_missing_formateurs} formateur(s) bloque(nt) l&apos;importation. Créez ceux qui n&apos;existent pas, corrigez les autres dans le fichier, puis relancez l&apos;analyse.
                                </p>
                            </div>
                        </div>
                    </Card>

                    <div className="border rounded-xl bg-card text-card-foreground shadow-sm overflow-x-auto">
                        <table className="w-full text-sm text-left border-collapse">
                            <thead className="bg-muted border-b">
                                <tr>
                                    <th className="p-4 font-bold text-muted-foreground">Formateur</th>
                                    <th className="p-4 font-bold text-muted-foreground">Groupes Affectés</th>
                                    <th className="p-4 font-bold text-muted-foreground">Total Formés</th>
                                    <th className="p-4 font-bold text-muted-foreground">Action</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-border">
                                {formateurs_validation?.missing_formateurs?.map((missing, idx) => (
                                    <tr key={idx} className="hover:bg-muted/30 transition-colors">
                                        <td className="p-4 text-sm">
                                            {(missing.formateur_nom || missing.formateur_prenom) && (
                                                <div>
                                                    <span className="font-semibold">{missing.formateur_nom}</span> {missing.formateur_prenom}
                                                </div>
                                            )}
                                            <div className="font-mono text-muted-foreground">{missing.formateur_email}</div>
                                        </td>
                                        <td className="p-4 text-sm">
                                            <div className="space-y-1">
                                                {missing.affected_groups?.map((group, gIdx) => (
                                                    <div key={gIdx} className="text-muted-foreground">
                                                        {group.groupe_name} ({group.eleve_count} formé{group.eleve_count !== 1 ? 's' : ''})
                                                    </div>
                                                ))}
                                            </div>
                                        </td>
                                        <td className="p-4 font-semibold text-center">{missing.total_eleves}</td>
                                        <td className="p-4 text-center">
                                            {(!missing.reason || missing.reason === 'not_found') ? (
                                                <Button
                                                    size="sm"
                                                    className="bg-blue-600 hover:bg-blue-700 text-white"
                                                    onClick={() => {
                                                        setSelectedMissingFormateur(missing);
                                                        setShowFormateurModal(true);
                                                    }}
                                                >
                                                    Créer Formateur
                                                </Button>
                                            ) : (
                                                <span className="text-sm text-muted-foreground">
                                                    {missing.reason === 'not_formateur'
                                                        ? "Ce compte n'a pas le rôle Formateur"
                                                        : 'Ce formateur appartient à un autre organisme'}
                                                </span>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    <div className="flex gap-3 justify-between">
                        <Button variant="ghost" onClick={reset}>Annuler</Button>
                    </div>
                </div>
            ) : status === 'preview' || status === 'confirming' ? (
                <div className="space-y-4">
                    <div className="flex justify-between items-center bg-blue-500/10 p-4 rounded-lg border border-blue-500/20">
                        <p className="text-sm text-blue-600 dark:text-blue-400 font-medium">
                            <CheckCircle2 className="inline w-4 h-4 mr-2" />
                            {`Analyse terminée : ${previewData.length} utilisateurs vont être importés.`}
                        </p>
                        <div className="flex gap-3">
                            <Button variant="ghost" size="sm" onClick={reset}>Annuler</Button>
                            <Button onClick={gererConfirmationImport} disabled={status === 'confirming'} className="bg-green-600 hover:bg-green-700 text-white">
                                {status === 'confirming' ? <Loader2 className="animate-spin mr-2" /> : <Send className="mr-2 w-4 h-4" />}
                                {"Confirmer l'importation"}
                            </Button>
                        </div>
                    </div>

                        {message && (
                            <div className="p-3 rounded-md bg-destructive/10 text-destructive text-sm whitespace-pre-wrap">
                                {message}
                            </div>
                        )}

                        <div className="border rounded-xl bg-card text-card-foreground shadow-sm overflow-y-auto max-h-[700px]">
                        <table className="w-full text-[12px] text-left border-collapse">
                            <thead className="bg-muted sticky top-0 z-10 border-b">
                                <tr>
                                    <th className="p-3 font-bold text-muted-foreground">{"Détails de l'importation"}</th>
                                    <th className="p-3 font-bold text-muted-foreground">Rôle</th>
                                    <th className="p-3 font-bold text-muted-foreground">Email</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-border">
                                    {Array.from(new Set(previewData.map(d => d.Groupe))).map((groupName) => {
                                    const formateur = previewData.find(d => d.Groupe === groupName && d.type === 'formateur');
                                    const eleves = previewData.filter(d => d.Groupe === groupName && d.type === 'eleve');

                                    return (
                                        <React.Fragment key={groupName}>
                                            <tr className="bg-muted/50">
                                                <td colSpan={3} className="p-3 font-bold text-blue-600 dark:text-blue-400">
                                                    Groupe : {groupName}
                                                </td>
                                            </tr>
                                            {formateur && (
                                                <tr className="hover:bg-muted/30 transition-colors">
                                                    <td className="p-3 pl-8 text-foreground">
                                                        <span className="text-muted-foreground mr-2">┗</span>
                                                        <span className="font-semibold">{formateur.Formateur_NOM}</span> {formateur.Formateur_Prénom}
                                                    </td>
                                                    <td className="p-3"><span className="text-orange-600 dark:text-orange-400 font-medium">Formateur</span></td>
                                                    <td className={`p-3 font-mono ${formateur.formateur_email_error ? 'text-destructive font-bold' : 'text-muted-foreground'}`}>
                                                        {formateur.Formateur_mail}
                                                        {formateur.formateur_email_error && " ⚠️ format invalide"}
                                                    </td>
                                                </tr>
                                            )}
                                            {eleves.map((eleve, idx) => (
                                                <tr key={`${groupName}-eleve-${idx}`} className="hover:bg-muted/30 transition-colors border-b border-border/50">
                                                    <td className="p-3 pl-8 text-foreground">
                                                        <span className="text-muted-foreground mr-2">┗</span>
                                                        <span className="font-semibold">{eleve.Eleve_NOM}</span> {eleve.Eleve_Prenom}
                                                    </td>
                                                    <td className="p-3"><span className="text-green-600 dark:text-green-400 font-medium">Formé</span></td>
                                                    <td className={`p-3 font-mono ${eleve.email_error ? 'text-destructive font-bold' : 'text-muted-foreground'}`}>
                                                        {eleve.Eleve_Mail}
                                                        {eleve.email_error && " ⚠️ format invalide"}
                                                    </td>
                                                </tr>
                                            ))}
                                        </React.Fragment>
                                    );
                                })}
                            </tbody>
                        </table>
                    </div>

                </div>
            ) : (
                <Card className="p-20 text-center space-y-4 bg-card text-card-foreground">
                    <CheckCircle2 className="w-16 h-16 text-green-500 mx-auto" />
                    <h3 className="text-xl font-bold">Importation réussie !</h3>
                    <p className="text-muted-foreground">{message}</p>
                    {activationLinks.length > 0 && <ActivationLinksList links={activationLinks} />}
                    <Button
                        onClick={() => {
                            const hadLinks = activationLinks.length > 0;
                            reset();
                            if (hadLinks && onImportComplete) {
                                onImportComplete();
                            }
                        }}
                        variant="outline"
                    >
                        Terminer
                    </Button>
                </Card>
            )}

            {/* Modal de création d'un formateur manquant : superposition rendue au niveau supérieur, en dehors des conditions de statut */}
            {showFormateurModal && selectedMissingFormateur && (
                <CreateFormateurModal
                    email={selectedMissingFormateur.formateur_email}
                    nomInitial={selectedMissingFormateur.formateur_nom}
                    prenomInitial={selectedMissingFormateur.formateur_prenom}
                    organism_id={organism_id}
                    onSuccess={() => {
                        setShowFormateurModal(false);
                        gererEnvoiInitial(); // Revalide le CSV avec le même fichier, détecte automatiquement si tous les formateurs existent désormais
                    }}
                    onClose={() => {
                        setShowFormateurModal(false);
                        setSelectedMissingFormateur(null);
                    }}
                />
            )}
        </div>
    );
};

export default UserImportCSV;
