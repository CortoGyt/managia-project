"use client";

import React, { useState } from 'react';
import { Upload, FileText, CheckCircle2, AlertCircle, X, Loader2, Download, Table as TableIcon, Send } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";

const UserImportCSV = () => {
    const [file, setFile] = useState<File | null>(null);
    const [status, setStatus] = useState<'idle' | 'uploading' | 'preview' | 'confirming' | 'success' | 'error'>('idle');
    const [message, setMessage] = useState("");
    const [previewData, setPreviewData] = useState<any[]>([]);

    const downloadTemplate = () => {
        const headers = "Organisme,Groupe,Formateur_NOM,Formateur_Prénom,Formateur_mail,Eleve_NOM,Eleve_Prenom,Eleve_Mail";
        const example = "ISEN Ouest Brest,ISEN-M1-02/2024,MARTIN,Alice,alice.martin@ecole.fr,DUPONT,Jean,jean.dupont@eleve.fr";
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
            const selectedFile = e.target.files[0];
            setFile(selectedFile);
            setStatus('idle');
            setMessage("");
        }
    };

    // ÉTAPE 1 : Analyser le fichier et afficher la preview
    const handleInitialUpload = async () => {
        if (!file) return;
        setStatus('uploading');
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/import_user/process`, {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` },
                body: formData,
            });

            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || "Erreur d'analyse");

            setPreviewData(result.preview);
            setStatus('preview');
        } catch (error: any) {
            setStatus('error');
            setMessage(error.message);
        }
    };

    // ÉTAPE 2 : Confirmer l'insertion en base
    const handleConfirmImport = async () => {
        setStatus('confirming');
        try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/import_user/confirm`, {
                method: 'POST',
                headers: { 
                    'Authorization': `Bearer ${localStorage.getItem('token')}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(previewData),
            });

            if (!response.ok) throw new Error("Erreur lors de l'enregistrement final");

            setStatus('success');
            setMessage("Données enregistrées, organismes liés et groupes mis à jour.");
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

    return (
        <div className="space-y-6 animate-in fade-in duration-500 pb-10">
            {/* Header */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                    <h2 className="text-2xl font-bold tracking-tight">Importation massive</h2>
                    <p className="text-muted-foreground">{"Gestion des utilisateurs, organismes et groupes via CSV."}</p>
                </div>
                <Button onClick={downloadTemplate} variant="outline" className="flex items-center gap-2 border-blue-200 text-blue-600">
                    <Download className="w-4 h-4" /> Modèle CSV
                </Button>
            </div>

            {status === 'idle' || status === 'uploading' || status === 'error' ? (
                <Card className="p-10 border-dashed border-2 flex flex-col items-center justify-center space-y-4 bg-gray-50/50 dark:bg-gray-800/10">
                    <div className="p-4 bg-blue-500/10 rounded-full text-blue-600"><Upload className="w-10 h-10" /></div>
                    {!file ? (
                        <label className="cursor-pointer">
                            <span className="bg-slate-900 text-white px-6 py-2 rounded-lg font-bold inline-block">Choisir un fichier</span>
                            <input type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
                        </label>
                    ) : (
                        <div className="flex flex-col items-center gap-4">
                            <div className="flex items-center gap-3 p-3 bg-white border rounded-xl min-w-[250px]">
                                <FileText className="w-8 h-8 text-blue-500" />
                                <div className="flex-1"><p className="text-sm font-bold">{file.name}</p></div>
                                <X className="w-4 h-4 cursor-pointer" onClick={() => setFile(null)} />
                            </div>
                            <Button onClick={handleInitialUpload} disabled={status === 'uploading'} className="w-full">
                                {status === 'uploading' ? <Loader2 className="animate-spin mr-2" /> : <TableIcon className="mr-2 w-4 h-4" />}
                                Analyser le fichier
                            </Button>
                        </div>
                    )}
                    {status === 'error' && <p className="text-red-500 text-sm flex items-center gap-2"><AlertCircle className="w-4 h-4"/> {message}</p>}
                </Card>
            ) : status === 'preview' || status === 'confirming' ? (
                <div className="space-y-4">
                    <div className="flex justify-between items-center bg-blue-50 p-4 rounded-lg border border-blue-100">
                        <p className="text-sm text-blue-700 font-medium">
                            <CheckCircle2 className="inline w-4 h-4 mr-2" />
                            Analyse terminée : {previewData.length} lignes prêtes à être importées.
                        </p>
                        <div className="flex gap-3">
                            <Button variant="ghost" size="sm" onClick={reset}>Annuler</Button>
                            <Button onClick={handleConfirmImport} disabled={status === 'confirming'} className="bg-green-600 hover:bg-green-700 text-white">
                                {status === 'confirming' ? <Loader2 className="animate-spin mr-2" /> : <Send className="mr-2 w-4 h-4" />}
                                {"Confirmer l'importation"}
                            </Button>
                        </div>
                    </div>

                    <div className="border rounded-xl overflow-x-auto bg-white shadow-sm">
                        <table className="w-full text-[12px] text-left">
                            <thead className="bg-slate-50 border-b">
                                <tr>
                                    <th className="p-3">Organisme</th>
                                    <th className="p-3">Groupe</th>
                                    <th className="p-3">Formateur</th>
                                    <th className="p-3">Élève</th>
                                    <th className="p-3">Email Élève</th>
                                </tr>
                            </thead>
                            <tbody>
                                {previewData.map((row, i) => (
                                    <tr key={i} className="border-b hover:bg-slate-50/50">
                                        <td className="p-3">{row.Organisme}</td>
                                        <td className="p-3 font-mono text-blue-600">{row.Groupe}</td>
                                        <td className="p-3">{row.Formateur_NOM} {row.Formateur_Prénom}</td>
                                        <td className="p-3">{row.Eleve_NOM} {row.Eleve_Prenom}</td>
                                        <td className={`p-3 ${row.email_error ? 'text-red-500 font-bold' : ''}`}>
                                            {row.Eleve_Mail}
                                            {row.email_error && " ⚠️ format valide requis"}
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            ) : (
                <Card className="p-20 text-center space-y-4">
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