"use client";

import React, { useState } from 'react';
import { Upload, FileText, CheckCircle2, AlertCircle, X, Loader2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";

const UserImportCSV = () => {
    const [file, setFile] = useState<File | null>(null);
    const [status, setStatus] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
    const [message, setMessage] = useState("");

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        if (e.target.files && e.target.files[0]) {
            const selectedFile = e.target.files[0];
            if (selectedFile.type !== "text/csv" && !selectedFile.name.endsWith('.csv')) {
                setStatus('error');
                setMessage("Veuillez sélectionner un fichier au format .csv uniquement.");
                return;
            }
            setFile(selectedFile);
            setStatus('idle');
            setMessage("");
        }
    };

    const handleUpload = async () => {
        if (!file) return;

        setStatus('uploading');
        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/usage/upload-csv`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${localStorage.getItem('token')}`
                },
                body: formData,
            });

            if (!response.ok) throw new Error("Erreur lors de l'importation");

            setStatus('success');
            setMessage("Les données ont été importées avec succès.");
            setFile(null); 
        } catch (error) {
            setStatus('error');
            setMessage("Une erreur est survenue lors de l'envoi du fichier.");
        }
    };

    const removeFile = () => {
        setFile(null);
        setStatus('idle');
        setMessage("");
    };

    return (
        <div className="space-y-6 animate-in fade-in duration-500">
            <div>
                <h2 className="text-2xl font-bold tracking-tight">Importation de données</h2>
                <p className="text-muted-foreground">Mettez à jour vos statistiques de consommation via un fichier CSV.</p>
            </div>

            <Card className="p-10 border-dashed border-2 flex flex-col items-center justify-center space-y-4 bg-gray-50/50 dark:bg-gray-800/10 transition-colors border-black/10 dark:border-white/10">
                {status === 'success' ? (
                    <div className="text-center space-y-3">
                        <div className="flex justify-center">
                            <CheckCircle2 className="w-12 h-12 text-green-500" />
                        </div>
                        <p className="font-semibold text-green-600">{message}</p>
                        <Button onClick={() => setStatus('idle')} variant="outline" size="sm">
                            Importer un autre fichier
                        </Button>
                    </div>
                ) : (
                    <>
                        <div className="p-4 bg-blue-500/10 rounded-full text-blue-600">
                            <Upload className="w-10 h-10" />
                        </div>

                        {!file ? (
                            <div className="text-center">
                                <label className="relative cursor-pointer">
                                    <span className="bg-slate-900 dark:bg-white dark:text-black text-white px-6 py-2 rounded-lg font-bold hover:opacity-90 transition inline-block">
                                        Choisir un fichier CSV
                                    </span>
                                    <input 
                                        type="file" 
                                        accept=".csv" 
                                        className="hidden" 
                                        onChange={handleFileChange} 
                                    />
                                </label>
                                <p className="mt-4 text-xs text-muted-foreground uppercase tracking-widest font-bold">
                                    Glissez-déposez ou cliquez pour parcourir
                                </p>
                            </div>
                        ) : (
                            <div className="flex flex-col items-center gap-4 w-full max-w-xs">
                                <div className="flex items-center gap-3 p-3 bg-white dark:bg-slate-900 border rounded-xl w-full">
                                    <FileText className="w-8 h-8 text-blue-500" />
                                    <div className="flex-1 min-w-0">
                                        <p className="text-sm font-bold truncate">{file.name}</p>
                                        <p className="text-[10px] text-muted-foreground">{(file.size / 1024).toFixed(2)} KB</p>
                                    </div>
                                    <button onClick={removeFile} className="hover:text-red-500 transition">
                                        <X className="w-4 h-4" />
                                    </button>
                                </div>
                                
                                <Button 
                                    onClick={handleUpload} 
                                    disabled={status === 'uploading'}
                                    className="w-full bg-blue-600 hover:bg-blue-700 text-white"
                                >
                                    {status === 'uploading' ? (
                                        <>
                                            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                                            Importation...
                                        </>
                                    ) : "Confirmer l'import"}
                                </Button>
                            </div>
                        )}
                    </>
                )}

                {status === 'error' && (
                    <div className="flex items-center gap-2 text-red-500 text-sm font-medium">
                        <AlertCircle className="w-4 h-4" />
                        {message}
                    </div>
                )}
            </Card>

            <div className="p-4 bg-amber-50 dark:bg-amber-900/10 border border-amber-200 dark:border-amber-900/30 rounded-lg">
                <h4 className="text-sm font-bold text-amber-800 dark:text-amber-400 mb-1">ℹ️ Format de fichier requis</h4>
                <p className="text-xs text-amber-700 dark:text-amber-500 leading-relaxed">
                    {/* Utilisation des accolades pour éviter l'erreur d'apostrophe sur "L'encodage" */}
                    {"Le fichier doit contenir les colonnes suivantes : "}
                    <code className="font-mono bg-amber-100 dark:bg-amber-900/40 px-1">date, model, tokens_in, tokens_out, cost</code>.
                    {" L'encodage doit être en UTF-8."}
                </p>
            </div>
        </div>
    );
};

export default UserImportCSV;