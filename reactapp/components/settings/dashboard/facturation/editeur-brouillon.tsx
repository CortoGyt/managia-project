"use client";

import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuthFetch } from "@/hooks/useAuthFetch";

// Brouillon tel que renvoyé par GET /factures/{id} (champs modifiables ici)
interface Brouillon {
    _id: string;
    type: "facture" | "avoir";
    lignes: { description: string; quantite_centiemes: number; prix_unitaire_ht_cents: number; taux_tva_bp: number }[];
    date_prestation: string | null;
    date_echeance: string | null;
    categorie_operation: string | null;
    conditions_paiement: string | null;
    taux_penalites_retard_bp: number | null;
    indemnite_recouvrement_cents: number | null;
    mention_tva: string | null;
}

// Ligne telle que saisie (texte ; montants en euros, quantité en unités)
interface LigneSaisie {
    description: string;
    quantite: string;
    prix: string;
    taux_tva_bp: number;
}

const TAUX_TVA = [
    { bp: 2000, libelle: "20 %" },
    { bp: 1000, libelle: "10 %" },
    { bp: 550, libelle: "5,5 %" },
    { bp: 210, libelle: "2,1 %" },
    { bp: 0, libelle: "0 % (exonéré)" },
];

const CATEGORIES = [
    { valeur: "", libelle: "Non précisée" },
    { valeur: "prestation_services", libelle: "Prestation de services" },
    { valeur: "livraison_biens", libelle: "Livraison de biens" },
    { valeur: "mixte", libelle: "Mixte" },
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

// Valeur stockée en centièmes (centimes, centièmes d'unité, points de base) -> texte saisi
function versTexte(centiemes: number | null): string {
    return centiemes == null ? "" : String(centiemes / 100).replace(".", ",");
}

interface EditeurBrouillonProps {
    factureId: string;
    onFermer: () => void;
    onEnregistre: () => void;
}

// Éditeur d'un brouillon (facture ou avoir) : lignes, dates et mentions, enregistrés par PATCH.
const EditeurBrouillon = ({ factureId, onFermer, onEnregistre }: EditeurBrouillonProps) => {
    const authFetch = useAuthFetch();
    const [brouillon, setBrouillon] = useState<Brouillon | null>(null);
    const [lignes, setLignes] = useState<LigneSaisie[]>([]);
    const [datePrestation, setDatePrestation] = useState("");
    const [dateEcheance, setDateEcheance] = useState("");
    const [categorie, setCategorie] = useState("");
    const [conditions, setConditions] = useState("");
    const [penalites, setPenalites] = useState("");
    const [indemnite, setIndemnite] = useState("");
    const [mentionTva, setMentionTva] = useState("");
    const [erreur, setErreur] = useState<string | null>(null);
    const [enregistrement, setEnregistrement] = useState(false);

    useEffect(() => {
        const charger = async () => {
            const resultat = await authFetch<Brouillon>(
                `${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/${factureId}`,
                { method: "GET" }
            );
            if (!resultat.success || !resultat.data) {
                setErreur(resultat.error || "Impossible de charger le brouillon.");
                return;
            }
            const doc = resultat.data;
            setBrouillon(doc);
            setLignes(doc.lignes.map((ligne) => ({
                description: ligne.description,
                quantite: versTexte(ligne.quantite_centiemes),
                prix: versTexte(ligne.prix_unitaire_ht_cents),
                taux_tva_bp: ligne.taux_tva_bp,
            })));
            setDatePrestation(doc.date_prestation ?? "");
            setDateEcheance(doc.date_echeance ?? "");
            setCategorie(doc.categorie_operation ?? "");
            setConditions(doc.conditions_paiement ?? "");
            setPenalites(versTexte(doc.taux_penalites_retard_bp));
            // 40 € : minimum légal de l'indemnité forfaitaire, proposé quand rien n'est saisi
            setIndemnite(doc.indemnite_recouvrement_cents != null ? versTexte(doc.indemnite_recouvrement_cents) : "40");
            setMentionTva(doc.mention_tva ?? "");
        };
        charger();
    }, [authFetch, factureId]);

    const modifierLigne = (index: number, champ: keyof LigneSaisie, valeur: string | number) => {
        setLignes((avant) => avant.map((ligne, i) => (i === index ? { ...ligne, [champ]: valeur } : ligne)));
    };

    const enregistrer = async () => {
        setErreur(null);
        if (!brouillon) return;
        if (lignes.length === 0) {
            setErreur("Le document doit comporter au moins une ligne.");
            return;
        }

        const lignesEnvoyees = [];
        for (const [index, ligne] of lignes.entries()) {
            const quantite = lireNombre(ligne.quantite);
            const prix = lireNombre(ligne.prix);
            if (!ligne.description.trim()) {
                setErreur(`Ligne ${index + 1} : description manquante.`);
                return;
            }
            if (quantite === null || !Number.isFinite(quantite) || quantite <= 0) {
                setErreur(`Ligne ${index + 1} : quantité invalide.`);
                return;
            }
            if (prix === null || !Number.isFinite(prix) || prix < 0) {
                setErreur(`Ligne ${index + 1} : prix invalide.`);
                return;
            }
            lignesEnvoyees.push({
                description: ligne.description.trim(),
                quantite_centiemes: Math.round(quantite * 100),
                prix_unitaire_ht_cents: Math.round(prix * 100),
                taux_tva_bp: ligne.taux_tva_bp,
            });
        }

        const corps: Record<string, unknown> = {
            lignes: lignesEnvoyees,
            categorie_operation: categorie || null,
            conditions_paiement: conditions.trim() || null,
            mention_tva: mentionTva.trim() || null,
        };

        if (brouillon.type === "facture") {
            const taux = lireNombre(penalites);
            const montant = lireNombre(indemnite);
            if (taux !== null && (!Number.isFinite(taux) || taux < 0 || taux > 100)) {
                setErreur("Taux des pénalités de retard invalide (pourcentage entre 0 et 100).");
                return;
            }
            if (montant !== null && (!Number.isFinite(montant) || montant < 0)) {
                setErreur("Indemnité de recouvrement invalide.");
                return;
            }
            corps.date_prestation = datePrestation || null;
            corps.date_echeance = dateEcheance || null;
            corps.taux_penalites_retard_bp = taux === null ? null : Math.round(taux * 100);
            corps.indemnite_recouvrement_cents = montant === null ? null : Math.round(montant * 100);
        }

        setEnregistrement(true);
        const resultat = await authFetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/factures/${factureId}`, {
            method: "PATCH",
            body: JSON.stringify(corps),
        });
        setEnregistrement(false);
        if (resultat.success) {
            onEnregistre();
        } else {
            setErreur(resultat.status === 422
                ? "Valeurs refusées par le serveur : vérifiez les lignes, les montants et les dates."
                : resultat.error || "L'enregistrement a échoué.");
        }
    };

    const estFacture = brouillon?.type === "facture";

    return (
        <Card className="p-6 space-y-5">
            <h3 className="text-lg font-bold">
                Modifier le brouillon {brouillon?.type === "avoir" ? "d'avoir" : "de facture"}
            </h3>

            {erreur && (
                <div className="bg-red-100 border border-red-400 text-red-700 px-4 py-3 rounded">
                    <p className="text-sm font-medium">{erreur}</p>
                </div>
            )}

            {brouillon && (
                <>
                    <div className="space-y-3">
                        <h4 className="font-semibold">Lignes</h4>
                        {lignes.map((ligne, index) => (
                            <div key={index} className="grid grid-cols-12 gap-2 items-end">
                                <div className="col-span-12 md:col-span-5">
                                    <label className={CLASSE_LIBELLE}>Description</label>
                                    <Input className={CLASSE_CHAMP} value={ligne.description}
                                        onChange={(e) => modifierLigne(index, "description", e.target.value)} />
                                </div>
                                <div className="col-span-4 md:col-span-2">
                                    <label className={CLASSE_LIBELLE}>Quantité</label>
                                    <Input className={CLASSE_CHAMP} value={ligne.quantite} inputMode="decimal"
                                        onChange={(e) => modifierLigne(index, "quantite", e.target.value)} />
                                </div>
                                <div className="col-span-4 md:col-span-2">
                                    <label className={CLASSE_LIBELLE}>Prix unitaire HT (€)</label>
                                    <Input className={CLASSE_CHAMP} value={ligne.prix} inputMode="decimal"
                                        onChange={(e) => modifierLigne(index, "prix", e.target.value)} />
                                </div>
                                <div className="col-span-3 md:col-span-2">
                                    <label className={CLASSE_LIBELLE}>TVA</label>
                                    <select className={CLASSE_SELECT} value={ligne.taux_tva_bp}
                                        onChange={(e) => modifierLigne(index, "taux_tva_bp", Number(e.target.value))}>
                                        {TAUX_TVA.map((taux) => (
                                            <option key={taux.bp} value={taux.bp}>{taux.libelle}</option>
                                        ))}
                                    </select>
                                </div>
                                <div className="col-span-1">
                                    <Button variant="outline" size="icon" title="Retirer la ligne"
                                        onClick={() => setLignes((avant) => avant.filter((_, i) => i !== index))}>
                                        <Trash2 className="h-4 w-4" />
                                    </Button>
                                </div>
                            </div>
                        ))}
                        <Button variant="outline" size="sm"
                            onClick={() => setLignes((avant) => [...avant, { description: "", quantite: "1", prix: "", taux_tva_bp: 2000 }])}>
                            <Plus className="h-4 w-4 mr-1" /> Ajouter une ligne
                        </Button>
                    </div>

                    {estFacture && (
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <div>
                                <label className={CLASSE_LIBELLE}>Date de prestation</label>
                                <Input type="date" className={CLASSE_CHAMP} value={datePrestation}
                                    onChange={(e) => setDatePrestation(e.target.value)} />
                            </div>
                            <div>
                                <label className={CLASSE_LIBELLE}>Date d&apos;échéance</label>
                                <Input type="date" className={CLASSE_CHAMP} value={dateEcheance}
                                    onChange={(e) => setDateEcheance(e.target.value)} />
                            </div>
                            <div>
                                <label className={CLASSE_LIBELLE}>Taux des pénalités de retard (%)</label>
                                <Input className={CLASSE_CHAMP} value={penalites} inputMode="decimal" placeholder="ex : 10"
                                    onChange={(e) => setPenalites(e.target.value)} />
                            </div>
                            <div>
                                <label className={CLASSE_LIBELLE}>Indemnité forfaitaire de recouvrement (€)</label>
                                <Input className={CLASSE_CHAMP} value={indemnite} inputMode="decimal" placeholder="40 minimum"
                                    onChange={(e) => setIndemnite(e.target.value)} />
                            </div>
                        </div>
                    )}

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                            <label className={CLASSE_LIBELLE}>Catégorie d&apos;opération</label>
                            <select className={CLASSE_SELECT} value={categorie} onChange={(e) => setCategorie(e.target.value)}>
                                {CATEGORIES.map((c) => (
                                    <option key={c.valeur} value={c.valeur}>{c.libelle}</option>
                                ))}
                            </select>
                        </div>
                        <div>
                            <label className={CLASSE_LIBELLE}>Mention de TVA (obligatoire si une ligne est à 0 %)</label>
                            <Input className={CLASSE_CHAMP} value={mentionTva}
                                placeholder="ex : TVA non applicable, art. 261-4-4° du CGI"
                                onChange={(e) => setMentionTva(e.target.value)} />
                        </div>
                    </div>

                    {estFacture && (
                        <div>
                            <label className={CLASSE_LIBELLE}>Conditions de paiement</label>
                            <textarea
                                className="w-full min-h-[70px] px-3 py-2 text-sm border border-input rounded-md bg-background text-foreground"
                                value={conditions}
                                placeholder="ex : paiement à 30 jours par virement"
                                onChange={(e) => setConditions(e.target.value)}
                            />
                        </div>
                    )}
                </>
            )}

            <div className="flex gap-3 justify-end">
                <Button variant="outline" onClick={onFermer} disabled={enregistrement}>Annuler</Button>
                <Button onClick={enregistrer} disabled={!brouillon || enregistrement}>
                    {enregistrement ? "Enregistrement..." : "Enregistrer"}
                </Button>
            </div>
        </Card>
    );
};

export default EditeurBrouillon;
