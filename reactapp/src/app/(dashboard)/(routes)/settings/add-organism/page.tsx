"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { useUser } from "@/components/user/UserContext";
import { useRouter } from "next/navigation";
import { Building2, Plus, CheckCircle, AlertCircle } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface Organisme {
  _id: string;
  nom: string;
  adresse: string;
  ville: string;
  code_postal: string;
  contact: string;
  created_at?: string;
}

const AddOrganismePage: React.FC = () => {
  const { user } = useUser();
  const router = useRouter();
  const authFetch = useAuthFetch();

  // Vérifie l'autorisation
  useEffect(() => {
    if (user && !user.roles.includes("SuperAdmin")) {
      router.push("/dashboard");
    }
  }, [user, router]);

  // État
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const [formData, setFormData] = useState({
    nom: "",
    adresse: "",
    ville: "",
    code_postal: "",
    contact: "",
  });

  // Récupère les organismes
  const fetchOrganismes = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);

      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        { method: "GET" }
      );

      if (!result.success || !result.data) {
        throw new Error(result.error || "Échec du chargement des organismes");
      }

      setOrganismes(result.data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors du chargement des organismes");
    } finally {
      setLoading(false);
    }
  }, [authFetch]);

  useEffect(() => {
    if (user?.roles.includes("SuperAdmin")) {
      fetchOrganismes();
    }
  }, [user, fetchOrganismes]);

  // Crée un organisme
  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.nom || !formData.adresse || !formData.ville || !formData.code_postal || !formData.contact) {
      setError("Tous les champs sont obligatoires");
      return;
    }

    // Validation simple de l'email
    if (!formData.contact.includes("@")) {
      setError("Veuillez saisir une adresse email valide");
      return;
    }

    try {
      setCreating(true);
      setError(null);
      const result = await authFetch<Organisme>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        {
          method: "POST",
          body: JSON.stringify(formData),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Échec de la création de l'organisme");
      }

      setSuccessMessage("✓ Organisme créé avec succès.");
      setFormData({ nom: "", adresse: "", ville: "", code_postal: "", contact: "" });

      setTimeout(() => setSuccessMessage(null), 4000);
      await fetchOrganismes();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur lors de la création de l'organisme");
    } finally {
      setCreating(false);
    }
  };

  // État de chargement
  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <p className="text-muted-foreground">Chargement...</p>
      </div>
    );
  }

  // Utilisateur non SuperAdmin
  if (!user.roles.includes("SuperAdmin")) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Card className="p-8 max-w-md text-center border-red-200 bg-red-50">
          <AlertCircle className="h-12 w-12 text-red-600 mx-auto mb-4" />
          <p className="text-red-900 font-semibold">Accès refusé</p>
          <p className="text-sm text-red-800 mt-2">Seuls les super administrateurs peuvent gérer les organismes</p>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* En-tête */}
      <div>
        <div className="flex items-center gap-3 mb-2">
          <Building2 className="h-8 w-8 text-blue-600" />
          <h1 className="text-3xl font-bold text-slate-900">Créer un organisme</h1>
        </div>
        <p className="text-slate-600">Ajoutez un nouvel organisme au système</p>
      </div>

      {/* Message d'erreur */}
      {error && (
        <Card className="p-4 border-red-200 bg-red-50">
          <div className="flex items-start gap-3">
            <AlertCircle className="h-5 w-5 text-red-600 mt-0.5 flex-shrink-0" />
            <p className="text-red-800 text-sm">{error}</p>
          </div>
        </Card>
      )}

      {/* Message de succès */}
      {successMessage && (
        <Card className="p-4 border-green-200 bg-green-50">
          <div className="flex items-center gap-3">
            <CheckCircle className="h-5 w-5 text-green-600" />
            <p className="text-green-800 text-sm">{successMessage}</p>
          </div>
        </Card>
      )}

      {/* Carte du formulaire */}
      <Card className="p-8 shadow-lg">
        <form onSubmit={handleCreate} className="space-y-6">
          {/* Nom de l'organisme */}
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-2">
              Nom de l&apos;organisme *
            </label>
            <Input
              type="text"
              value={formData.nom}
              onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
              placeholder="ex : Tech Academy Paris"
              className="w-full"
              required
            />
          </div>

          {/* Adresse */}
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-2">
              Adresse *
            </label>
            <Input
              type="text"
              value={formData.adresse}
              onChange={(e) => setFormData({ ...formData, adresse: e.target.value })}
              placeholder="ex : 123 Rue de la Paix"
              className="w-full"
              required
            />
          </div>

          {/* Ville et code postal */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Ville *
              </label>
              <Input
                type="text"
                value={formData.ville}
                onChange={(e) => setFormData({ ...formData, ville: e.target.value })}
                placeholder="ex : Paris"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-semibold text-slate-700 mb-2">
                Code postal *
              </label>
              <Input
                type="text"
                value={formData.code_postal}
                onChange={(e) => setFormData({ ...formData, code_postal: e.target.value })}
                placeholder="ex : 75001"
                required
              />
            </div>
          </div>

          {/* Email de contact */}
          <div>
            <label className="block text-sm font-semibold text-slate-700 mb-2">
              Email de contact *
            </label>
            <Input
              type="email"
              value={formData.contact}
              onChange={(e) => setFormData({ ...formData, contact: e.target.value })}
              placeholder="ex : contact@organisation.com"
              className="w-full"
              required
            />
          </div>

          {/* Bouton de validation */}
          <div className="flex justify-end pt-4">
            <Button
              type="submit"
              disabled={creating}
              className="bg-blue-600 hover:bg-blue-700 text-white px-8"
            >
              {creating ? (
                <>
                  <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2" />
                  Création...
                </>
              ) : (
                <>
                  <Plus className="h-4 w-4 mr-2" />
                  Créer l&apos;organisme
                </>
              )}
            </Button>
          </div>
        </form>
      </Card>

      {/* Liste des organismes existants */}
      <div>
        <h2 className="text-2xl font-bold text-slate-900 mb-4">Organismes existants</h2>

        {loading ? (
          <Card className="p-8 text-center text-muted-foreground">
            <p>Chargement des organismes...</p>
          </Card>
        ) : organismes.length > 0 ? (
          <div className="grid gap-4">
            {organismes.map((org) => (
              <Card key={org._id} className="p-4 hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-900">{org.nom}</h3>
                    <div className="text-sm text-slate-600 mt-2 space-y-1">
                      <p>📍 {org.adresse}</p>
                      <p>🏙️ {org.ville}, {org.code_postal}</p>
                      <p>📧 {org.contact}</p>
                    </div>
                  </div>
                  <div className="text-xs text-slate-500">
                    {org.created_at && new Date(org.created_at).toLocaleDateString()}
                  </div>
                </div>
              </Card>
            ))}
          </div>
        ) : (
          <Card className="p-8 text-center text-muted-foreground">
            <p>Aucun organisme pour le moment. Créez le premier ci-dessus !</p>
          </Card>
        )}
      </div>
    </div>
  );
};

export default AddOrganismePage;
