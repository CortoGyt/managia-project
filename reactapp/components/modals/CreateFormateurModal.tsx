"use client";

import React, { useState, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AlertCircle, X } from "lucide-react";
import { useUser } from "@/components/user/UserContext";
import { useOrganismes } from "@/hooks/useOrganismes";
import { messageErreur } from "@/lib/erreurs";
import { OrganismeSelect } from "@/components/group/OrganismeSelect";

interface CreateFormateurModalProps {
  email: string;
  // Valeurs lues dans le CSV, pour pré-remplir le formulaire (modifiables)
  nomInitial?: string;
  prenomInitial?: string;
  organism_id: string | undefined;
  onSuccess: () => void;
  onClose: () => void;
}

const CreateFormateurModal: React.FC<CreateFormateurModalProps> = ({
  email,
  nomInitial = "",
  prenomInitial = "",
  organism_id,
  onSuccess,
  onClose,
}) => {
  const authFetch = useAuthFetch();

  const [nom, setNom] = useState(nomInitial);
  const [prenom, setPrenom] = useState(prenomInitial);
  const [selectedRole, setSelectedRole] = useState("Formateur");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSuccess, setIsSuccess] = useState(false);

  const { user } = useUser();
  const estSuperAdmin = user?.roles?.includes("SuperAdmin") ?? false;
  // Admin : organisme reçu du parent (celui de son compte).
  // SuperAdmin : il choisit toujours l'organisme dans la liste, sans valeur par défaut (il importe pour un organisme client, pas pour le sien).
  const organismeRecu = organism_id ? organism_id.trim() : "";
  const afficherChoixOrganisme = estSuperAdmin;
  const [organismeChoisi, setOrganismeChoisi] = useState("");
  const { organismes, isLoading: chargementOrganismes } = useOrganismes(afficherChoixOrganisme);
  const organismeEffectif = afficherChoixOrganisme ? organismeChoisi : organismeRecu;
  const hasOrgContext = organismeEffectif !== "";

  const handleSubmit = useCallback(async () => {
    if (!hasOrgContext) {
      setError(afficherChoixOrganisme ? "Choisissez un organisme" : "Aucun organisme associé à cet utilisateur");
      return;
    }

    if (!nom.trim()) {
      setError("Le nom est obligatoire");
      return;
    }

    if (!prenom.trim()) {
      setError("Le prénom est obligatoire");
      return;
    }

    setIsSubmitting(true);
    setError(null);

    try {
      const response = await authFetch(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/create`,
        {
          method: "POST",
          body: JSON.stringify({
            email,
            roles: [selectedRole],
            is_active: true,
            organism_id: organismeEffectif,
            nom: nom.trim(),
            prenom: prenom.trim(),
          }),
        }
      );

      if (response.success) {
        setIsSuccess(true);
        invaliderUtilisateurs();
        // Bref état de succès avant l'appel du callback
        setTimeout(() => {
          onSuccess();
        }, 800);
      } else {
        setError(response.error || "Échec de la création du formateur");
      }
    } catch (err: unknown) {
      setError(messageErreur(err, "Erreur lors de la création du formateur"));
    } finally {
      setIsSubmitting(false);
    }
  }, [email, nom, prenom, selectedRole, organismeEffectif, hasOrgContext, afficherChoixOrganisme, authFetch, onSuccess]);

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <Card className="w-full max-w-md mx-4 p-6">
        {/* En-tête */}
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-lg font-semibold">Créer Formateur</h2>
          <button
            onClick={onClose}
            aria-label="Fermer"
            title="Fermer"
            className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            <X size={20} />
          </button>
        </div>

        {isSuccess ? (
          <div className="text-center py-6">
            <div className="text-green-600 dark:text-green-400 mb-2">✓</div>
            <p className="text-sm text-green-700 dark:text-green-300">
              Formateur créé avec succès
            </p>
          </div>
        ) : (
          <>
            {/* Email (lecture seule) */}
            <div className="mb-4">
              <label className="block text-sm font-medium mb-1">Email</label>
              <Input
                type="email"
                value={email}
                disabled
                className="bg-gray-100 dark:bg-gray-900 text-gray-600 dark:text-gray-400 cursor-not-allowed"
              />
            </div>

            {/* Nom (obligatoire) */}
            <div className="mb-4">
              <label className="block text-sm font-medium mb-1">Nom <span className="text-red-500">*</span></label>
              <Input
                type="text"
                value={nom}
                onChange={(e) => setNom(e.target.value)}
                placeholder="Nom du formateur"
              />
            </div>

            {/* Prénom (obligatoire) */}
            <div className="mb-4">
              <label className="block text-sm font-medium mb-1">Prénom <span className="text-red-500">*</span></label>
              <Input
                type="text"
                value={prenom}
                onChange={(e) => setPrenom(e.target.value)}
                placeholder="Prénom du formateur"
              />
            </div>

            {/* Organisme (affichage en lecture seule) */}
            <div className="mb-4">
              <label className="block text-sm font-medium mb-1">
                Organisme
              </label>
              {afficherChoixOrganisme ? (
                <OrganismeSelect
                  organismes={organismes}
                  value={organismeChoisi}
                  onChange={setOrganismeChoisi}
                  isLoading={chargementOrganismes}
                />
              ) : hasOrgContext ? (
                <div className="px-3 py-2 bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-md text-sm text-gray-700 dark:text-gray-300">
                  {user?.organism_name || "Votre organisme"}
                </div>
              ) : (
                <div className="px-3 py-2 bg-gray-50 dark:bg-gray-900 border border-gray-200 dark:border-gray-700 rounded-md text-sm text-gray-500 dark:text-gray-400">
                  Aucun organisme associé
                </div>
              )}
            </div>

            {/* Rôle (liste modifiable) */}
            <div className="mb-6">
              <label className="block text-sm font-medium mb-1">Rôle</label>
              <Select value={selectedRole} onValueChange={setSelectedRole}>
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Formateur">Formateur</SelectItem>
                  <SelectItem value="Formé">Formé</SelectItem>
                </SelectContent>
              </Select>
            </div>

            {/* Message de protection si aucun organisme n'est associé */}
            {!hasOrgContext && !afficherChoixOrganisme && (
              <div className="mb-4 p-3 bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-md flex gap-2">
                <AlertCircle size={16} className="text-yellow-600 dark:text-yellow-400 flex-shrink-0 mt-0.5" />
                <p className="text-sm text-yellow-700 dark:text-yellow-300">
                  Aucun organisme associé : un organisme doit être affecté à cet utilisateur
                  avant de pouvoir créer un formateur ici.
                </p>
              </div>
            )}

            {/* Message d'erreur */}
            {error && (
              <div className="mb-4 p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-md flex gap-2">
                <AlertCircle size={16} className="text-red-600 dark:text-red-400 flex-shrink-0 mt-0.5" />
                <p className="text-sm text-red-700 dark:text-red-300">{error}</p>
              </div>
            )}

            {/* Boutons d'action */}
            <div className="flex gap-2 justify-end">
              <Button
                variant="outline"
                onClick={onClose}
                disabled={isSubmitting}
              >
                Annuler
              </Button>
              <Button
                onClick={handleSubmit}
                disabled={isSubmitting}
                className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-400 text-white"
              >
                {isSubmitting ? "En cours..." : "Créer"}
              </Button>
            </div>
          </>
        )}
      </Card>
    </div>
  );
};

export default CreateFormateurModal;
