"use client";

import React, { useState, useEffect } from "react";
import { useUser } from "@/components/user/UserContext";
import { Users, Plus } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { User } from "@/types";
import UserImportCSV from "@/components/settings/dashboard/user_import_csv";
import ActivationLinkBox from "@/components/settings/dashboard/ActivationLinkBox";
import { formulaireVide } from "./users-management/types";
import FormulaireCreation from "./users-management/formulaire-creation";
import AideActions from "./users-management/aide-actions";
import TableauUtilisateurs from "./users-management/tableau-utilisateurs";
import { useGestionUtilisateurs } from "./users-management/use-gestion-utilisateurs";

const UsersManagementContent: React.FC = () => {
  const { user: currentUser } = useUser();

  // L'import CSV est réservé aux rôles que le back autorise sur /users/import
  const peutImporterCsv = currentUser?.roles?.some((r: string) => ["SuperAdmin", "Admin"].includes(r)) ?? false;

  // Listes et appels à l'API : voir use-gestion-utilisateurs.ts
  const {
    users,
    organismes,
    groups,
    isLoading,
    isLoadingOrganismes,
    error,
    recupererUtilisateurs,
    recupererGroupes,
    creerUtilisateur,
    mettreAJourUtilisateur,
    envoyerReinitialisation,
    supprimerUtilisateur,
  } = useGestionUtilisateurs({ estSuperAdmin: currentUser?.roles?.includes("SuperAdmin") ?? false });

  const [editingId, setEditingId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showImportCSV, setShowImportCSV] = useState(false);
  // En édition : groupes dont l'utilisateur est déjà membre et qu'on va retirer (checkbox décochée)
  const [groupesARetirer, setGroupesARetirer] = useState<Set<string>>(new Set());
  const [userSearch, setUserSearch] = useState("");
  // Lien d'activation à transmettre (renvoyé par l'API uniquement quand l'envoi de mail est désactivé)
  const [activationLink, setActivationLink] = useState<{ email: string; path: string } | null>(null);

  const [formData, setFormData] = useState(formulaireVide);

  useEffect(() => {
    // Charge les groupes quand l'organisme change ou lors d'une création
    if (formData.organism_id) {
      recupererGroupes(formData.organism_id);
    } else if (!formData.organism_id && currentUser?.organism_id) {
      recupererGroupes(currentUser.organism_id);
    } else {
      recupererGroupes();
    }
  }, [formData.organism_id, currentUser?.organism_id, isCreating, recupererGroupes]);

  useEffect(() => {
    if (!isCreating) return;
    if (!currentUser?.roles?.includes("SuperAdmin") && currentUser?.organism_id) {
      setFormData((previous) => ({ ...previous, organism_id: currentUser.organism_id || "" }));
    }
  }, [isCreating, currentUser]);

  const gererCreationUtilisateur = async () => {
    const isSuperAdminCreation = formData.roles[0] === "SuperAdmin";

    if (!formData.email) {
      alert("L'email est obligatoire");
      return;
    }

    if (!formData.nom || !formData.nom.trim()) {
      alert("Le nom est obligatoire");
      return;
    }

    if (!formData.prenom || !formData.prenom.trim()) {
      alert("Le prénom est obligatoire");
      return;
    }

    if (!isSuperAdminCreation && !formData.organism_id) {
      alert("L'organisme est obligatoire pour ce rôle");
      return;
    }

    const resultat = await creerUtilisateur(formData);
    if (!resultat.ok) {
      alert(resultat.message);
      return;
    }
    const email = formData.email;
    reinitialiserFormulaire();
    if (resultat.donnees.activationPath) {
      setActivationLink({ email, path: resultat.donnees.activationPath });
    }
  };

  const gererMiseAJourUtilisateur = async (email: string) => {
    if (!users.some((u) => u.email === email)) return;

    const resultat = await mettreAJourUtilisateur(email, formData, groupesARetirer);
    if (!resultat.ok) {
      alert(resultat.message);
      return;
    }
    setEditingId(null);
    reinitialiserFormulaire();
  };

  const gererEnvoiReinitialisationMotDePasse = async (email: string) => {
    if (!confirm(`Envoyer un lien de réinitialisation de mot de passe à ${email} ?`)) return;

    const resultat = await envoyerReinitialisation(email);
    if (!resultat.ok) {
      alert(resultat.message);
    } else if (resultat.donnees.activationPath) {
      // Envoi de mail désactivé : l'admin transmet lui-même le lien
      setActivationLink({ email, path: resultat.donnees.activationPath });
    } else {
      alert(resultat.donnees.message || "Email de réinitialisation envoyé");
    }
  };

  const gererSuppressionUtilisateur = async (email: string) => {
    if (!confirm(`Êtes-vous sûr de vouloir supprimer ${email} ?`)) return;

    const resultat = await supprimerUtilisateur(email);
    if (!resultat.ok) alert(resultat.message);
  };

  // Le texte de la recherche de groupe vit dans RechercheGroupe : il repart à vide quand le formulaire
  // ou l'édition se referme (le composant est démonté)
  const reinitialiserFormulaire = () => {
    setFormData(formulaireVide());
    setGroupesARetirer(new Set());
    setEditingId(null);
    setIsCreating(false);
  };

  const commencerEdition = (user: User) => {
    setEditingId(user.email);
    // N'initialise que les champs modifiables en mode mise à jour : roles, is_active (et les groupes)
    // nom, prenom et organism_id sont immuables et ne sont pas affichés dans le formulaire d'édition du tableau
    setFormData({
      email: user.email,  // Affiché dans un champ désactivé pour le contexte
      nom: "",  // Non affiché en mode édition
      prenom: "",  // Non affiché en mode édition
      roles: user.roles || ["Formé"],  // Modifiable
      is_active: user.is_active,  // Modifiable
      organism_id: "",  // Non affiché en mode édition (affiché en lecture seule via user.organism_name)
      group_id: "",  // Ajout à un NOUVEAU groupe : l'appartenance est portée par le groupe
    });
    setGroupesARetirer(new Set());  // Aucun groupe actuel décoché au départ
  };

  const commencerCreation = () => {
    reinitialiserFormulaire();
    setIsCreating(true);
  };

  // Garde de rôle : déplacée dans page.tsx (B3), le composant suppose currentUser déjà autorisé
  if (!currentUser) {
    return null;
  }

  return (
    <div>
      <div className="flex items-center gap-3 p-4 bg-blue-500/10 rounded-lg mb-6">
        <Users className="w-6 h-6 text-blue-500" />
        <div>
          <h2 className="text-lg font-bold">Gestion des Utilisateurs</h2>
          <p className="text-sm text-muted-foreground">Gérez les utilisateurs selon votre rôle et votre organisme</p>
        </div>
      </div>

      {/* Bascule de la section d'import CSV */}
      {peutImporterCsv && (
        <div className="mb-6 flex gap-3 flex-wrap">
          {!showImportCSV && (
            <Button
              onClick={() => {
                setShowImportCSV(true);
                reinitialiserFormulaire();
              }}
              className="bg-green-500 hover:bg-green-600 text-white"
            >
              Importer un CSV
            </Button>
          )}
          {showImportCSV && (
            <Button
              onClick={() => setShowImportCSV(false)}
              variant="outline"
              className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
            >
              Retour à la gestion des utilisateurs
            </Button>
          )}
        </div>
      )}

      {showImportCSV && (
        <Card className="p-6 mb-8 bg-gradient-to-br from-green-50 to-blue-50 dark:from-green-900/20 dark:to-blue-900/20 border-green-200 dark:border-green-700">
          <UserImportCSV
            organism_id={currentUser?.organism_id}
            onImportComplete={() => {
            recupererUtilisateurs();
            setShowImportCSV(false);
          }} />
        </Card>
      )}

      {!showImportCSV && isCreating && (
        <FormulaireCreation
          formData={formData}
          setFormData={setFormData}
          currentUser={currentUser}
          organismes={organismes}
          isLoadingOrganismes={isLoadingOrganismes}
          groupes={groups}
          onCreer={gererCreationUtilisateur}
          onAnnuler={reinitialiserFormulaire}
        />
      )}

      {!showImportCSV && !isCreating && (
        <div className="mb-6">
          <Button onClick={commencerCreation} className="bg-blue-500 hover:bg-blue-600 text-white">
            <Plus className="w-4 h-4 mr-2" />
            Nouvel utilisateur
          </Button>
        </div>
      )}

      {!showImportCSV && activationLink && (
        <ActivationLinkBox
          email={activationLink.email}
          path={activationLink.path}
          onClose={() => setActivationLink(null)}
        />
      )}

      {!showImportCSV && isLoading && (
        <Card className="p-8 text-center">
          <p className="text-gray-500">Chargement des utilisateurs...</p>
        </Card>
      )}

      {!showImportCSV && error && (
        <Card className="p-4 bg-red-50 dark:bg-red-900/20 border-red-200">
          <p className="text-red-600 dark:text-red-400">{error}</p>
        </Card>
      )}

      {!showImportCSV && !isLoading && users.length > 0 && <AideActions />}

      {!showImportCSV && !isLoading && users.length > 0 && (
        <TableauUtilisateurs
          users={users}
          userSearch={userSearch}
          setUserSearch={setUserSearch}
          editingId={editingId}
          formData={formData}
          setFormData={setFormData}
          groupes={groups}
          groupesARetirer={groupesARetirer}
          setGroupesARetirer={setGroupesARetirer}
          estSuperAdmin={currentUser.roles?.includes("SuperAdmin") ?? false}
          emailCourant={currentUser.email}
          onModifier={commencerEdition}
          onEnregistrer={gererMiseAJourUtilisateur}
          onAnnuler={reinitialiserFormulaire}
          onReinitialiserMotDePasse={gererEnvoiReinitialisationMotDePasse}
          onSupprimer={gererSuppressionUtilisateur}
        />
      )}

      {!showImportCSV && !isLoading && users.length === 0 && (
        <Card className="p-8 text-center">
          <Users className="w-12 h-12 mx-auto text-gray-300 mb-4" />
          <p className="text-gray-500 mb-4">Aucun utilisateur trouvé</p>
          <Button onClick={commencerCreation} className="bg-blue-500 hover:bg-blue-600 text-white">
            <Plus className="w-4 h-4 mr-2" />
            Créer le premier utilisateur
          </Button>
        </Card>
      )}
    </div>
  );
};

export default UsersManagementContent;
