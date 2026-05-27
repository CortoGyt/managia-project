"use client";

import React, { useState, useEffect } from 'react';
import { Upload, FileText, CheckCircle2, AlertCircle, X, Loader2, Download, Table as TableIcon, Send } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { useAuthFetch } from "@/hooks/useAuthFetch";

interface UserImportCSVProps {
    onImportComplete?: () => void;
    // for tests: allow injecting preview data so UI renders create button without uploading file
    initialPreviewData?: any[];
}

const UserImportCSV = ({ onImportComplete, initialPreviewData }: UserImportCSVProps) => {
    const [file, setFile] = useState<File | null>(null);
    const [status, setStatus] = useState<'idle' | 'uploading' | 'preview' | 'confirming' | 'success' | 'error'>('idle');
    const [message, setMessage] = useState("");
    const [previewData, setPreviewData] = useState<any[]>(initialPreviewData || []);
    const authFetch = useAuthFetch();

    // Organisations for selector when creating a formateur
    // backend may return { organisations: [...] } or a raw array; accept any shape
    const [organisations, setOrganisations] = useState<any[]>([]);
    useEffect(() => {
        let mounted = true;
        (async () => {
            try {
                const res: any = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/organisations`, { method: 'GET' });
                // Accept both { organisations: [...] } or an array directly
                const payload = res && res.data && (res.data.organisations ?? res.data);
                const orgs = Array.isArray(payload) ? payload : (Array.isArray(res) ? res : []);
                if (mounted && res && res.success && Array.isArray(orgs)) {
                    setOrganisations(orgs);
                }
            } catch (e) {
                // ignore failures silently (UI will show empty select)
            }
        })();
        return () => { mounted = false; };
    }, []);

    const downloadTemplate = () => {
        const headers = "Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail";
        const example = "ISEN-M1-02/2024,MARTIN,Alice,alice.martin@ecole.fr,DUPONT,Jean,jean.dupont@eleve.fr";
        const csvContent = headers + "\n" + example;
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

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            setFile(e.target.files[0]);
            setStatus('idle');
            setMessage("");
        }
    };

    const handleInitialUpload = async () => {
        if (!file) return;
        setStatus('uploading');
        const formData = new FormData();
        formData.append('file', file);

        try {
            // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
            const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/import/process`, {
                method: 'POST',
                body: formData,
            });

            if (!result.success || !result.data) {
                throw new Error(result.error || "Erreur d'analyse");
            }

            setPreviewData(result.data.preview);
            setStatus('preview');
        } catch (error: any) {
            setStatus('error');
            setMessage(error.message);
        }
    };

    const handleConfirmImport = async () => {
        setStatus('confirming');
        try {
            // ✅ Using useAuthFetch hook - token sent via HttpOnly cookie
            const result = await authFetch<any>(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/import/confirm`, {
                method: 'POST',
                body: JSON.stringify(previewData),
            });

            if (!result.success) {
                throw new Error(result.error || "Erreur lors de l'enregistrement final");
            }

            // If backend reports errors in details, treat as failure and show errors to user
            const details = result.data?.details || (result.data || {});
            if (details && Array.isArray(details.errors) && details.errors.length > 0) {
                // keep user in preview view and display errors so they can address missing formateur
                setStatus('preview');
                setMessage(details.errors.join('\n'));
                return;
            }

            setStatus('success');
            setMessage("Données enregistrées, organismes liés et groupes mis à jour.");
            
            // Call the callback after import succeeds
            if (onImportComplete) {
                setTimeout(() => onImportComplete(), 1500);
            }
        } catch (error: any) {
            setStatus('error');
            setMessage(error.message);
        }
    };

    const reset = () => {
        setFile(null);
        setPreviewData([]);
        setStatus('idle');
        setMessage("");
    };

    // Inline create formateur state
    const [showCreateForm, setShowCreateForm] = useState(false);
    const [createFormData, setCreateFormData] = useState({
        email: '',
        organism_id: '',
        group_id: '',
        is_active: true,
        roles: ['Formateur'] as string[],
    });

    const handleOpenCreateForm = (email: string, suggestedGroup?: string) => {
        setCreateFormData({ ...createFormData, email, group_id: suggestedGroup || '' });
        setShowCreateForm(true);
    };

    const handleCreateFormateur = async () => {
        if (!createFormData.email || !createFormData.organism_id) {
            setMessage('Email et organisme requis pour créer formateur');
            return;
        }
        try {
            const result = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/create`, {
                method: 'POST',
                body: JSON.stringify({
                    email: createFormData.email,
                    roles: createFormData.roles,
                    is_active: createFormData.is_active,
                    organism_id: createFormData.organism_id,
                    group_id: createFormData.group_id || null,
                }),
            });

            if (result.success) {
                setMessage('Formateur créé avec succès. Relancez la confirmation.');
                setShowCreateForm(false);
            } else {
                setMessage(result.error || 'Erreur création formateur');
            }
        } catch (err: any) {
            setMessage(err.message || 'Erreur création formateur');
        }
    };

    return (
        <div className="space-y-6 animate-in fade-in duration-500 pb-10">
            {/* Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h2 className="text-2xl font-bold tracking-tight text-foreground">Importation massive</h2>
                    <p className="text-muted-foreground">Gestion des utilisateurs, organismes et groupes via CSV.</p>
                </div>
                <Button onClick={downloadTemplate} variant="outline" className="flex items-center gap-2 border-blue-200 dark:border-blue-900 text-blue-600 dark:text-blue-400">
                    <Download className="w-4 h-4" /> Modèle CSV
                </Button>
            </div>

            {status === 'idle' || status === 'uploading' || status === 'error' ? (
                <Card className="p-10 border-dashed border-2 flex flex-col items-center justify-center space-y-4 bg-muted/20">
                    <div className="p-4 bg-blue-500/10 rounded-full text-blue-600"><Upload className="w-10 h-10" /></div>
                    {!file ? (
                        <label className="cursor-pointer">
                            <span className="bg-primary text-primary-foreground px-6 py-2 rounded-lg font-bold inline-block hover:opacity-90 transition-opacity">Choisir un fichier</span>
                            <input type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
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
                            <Button onClick={handleInitialUpload} disabled={status === 'uploading'} className="w-full">
                                {status === 'uploading' ? <Loader2 className="animate-spin mr-2" /> : <TableIcon className="mr-2 w-4 h-4" />}
                                Analyser le fichier
                            </Button>
                        </div>
                    )}
                    {status === 'error' && <p className="text-destructive text-sm flex items-center gap-2 font-medium"><AlertCircle className="w-4 h-4"/> {message}</p>}
                </Card>
            ) : status === 'preview' || status === 'confirming' ? (
                <div className="space-y-4">
                    <div className="flex justify-between items-center bg-blue-500/10 p-4 rounded-lg border border-blue-500/20">
                        <p className="text-sm text-blue-600 dark:text-blue-400 font-medium">
                            <CheckCircle2 className="inline w-4 h-4 mr-2" />
                            {`Analyse terminée : ${previewData.length} utilisateurs vont être importés.`}
                        </p>
                        <div className="flex gap-3">
                            <Button variant="ghost" size="sm" onClick={reset}>Annuler</Button>
                            <Button onClick={handleConfirmImport} disabled={status === 'confirming'} className="bg-green-600 hover:bg-green-700 text-white">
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
                                                        <div className="flex items-center justify-between">
                                                            <div>
                                                                {formateur.Formateur_mail}
                                                                {formateur.formateur_email_error && " ⚠️ format invalide"}
                                                            </div>
                                                            <div>
                                                                {/* Create formateur inline action */}
                                                                <button
                                                                    className="ml-4 text-sm text-blue-600 hover:underline"
                                                                    onClick={() => handleOpenCreateForm(formateur.Formateur_mail, groupName)}
                                                                >
                                                                    Create formateur
                                                                </button>
                                                            </div>
                                                        </div>
                                                    </td>
                                                </tr>
                                            )}
                                            {eleves.map((eleve, idx) => (
                                                <tr key={`${groupName}-eleve-${idx}`} className="hover:bg-muted/30 transition-colors border-b border-border/50">
                                                    <td className="p-3 pl-8 text-foreground">
                                                        <span className="text-muted-foreground mr-2">┗</span>
                                                        <span className="font-semibold">{eleve.Eleve_NOM}</span> {eleve.Eleve_Prenom}
                                                    </td>
                                                    <td className="p-3"><span className="text-green-600 dark:text-green-400 font-medium">Élève</span></td>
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
                    {showCreateForm && (
                        <Card className="p-4 mt-4 border">
                            <h3 className="font-semibold mb-2">Create Formateur</h3>
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                                <input className="p-2 border" value={createFormData.email} onChange={e => setCreateFormData({...createFormData, email: e.target.value})} placeholder="email" />
                                <select aria-label="organisation-select" className="p-2 border" value={createFormData.organism_id} onChange={e => setCreateFormData({...createFormData, organism_id: e.target.value})}>
                                    <option value="">Choisir un organisme</option>
                                    {organisations.map(o => (
                                        <option key={o._id || o._id} value={o._id || o._id}>{o.nom || o.name || o._id}</option>
                                    ))}
                                </select>
                                <input className="p-2 border" value={createFormData.group_id} onChange={e => setCreateFormData({...createFormData, group_id: e.target.value})} placeholder="group id (optional)" />
                            </div>
                            <div className="flex gap-2 justify-end mt-3">
                                <Button variant="outline" onClick={() => setShowCreateForm(false)}>Cancel</Button>
                                <Button onClick={handleCreateFormateur} className="bg-blue-600 text-white">Create</Button>
                            </div>
                        </Card>
                    )}
                </div>
            ) : (
                <Card className="p-20 text-center space-y-4 bg-card text-card-foreground">
                    <CheckCircle2 className="w-16 h-16 text-green-500 mx-auto" />
                    <h3 className="text-xl font-bold">Importation réussie !</h3>
                    <p className="text-muted-foreground">{message}</p>
                    <Button onClick={reset} variant="outline">Terminer</Button>
                </Card>
            )}
        </div>
    );
};

export default UserImportCSV;