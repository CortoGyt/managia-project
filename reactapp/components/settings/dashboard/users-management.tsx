"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { useUser } from "@/components/user/UserContext";
import { Users, Plus } from "lucide-react";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/button";
import { User } from "@/types";
import UserImportCSV from "@/components/settings/dashboard/user_import_csv";
import ActivationLinkBox from "@/components/settings/dashboard/ActivationLinkBox";
import { groupService } from "@/services/groupService";
import { messageErreur } from "@/lib/erreurs";
import { Group, Organisme, formulaireVide } from "./users-management/types";
import FormulaireCreation from "./users-management/formulaire-creation";
import AideActions from "./users-management/aide-actions";
import TableauUtilisateurs from "./users-management/tableau-utilisateurs";

const UsersManagementContent: React.FC = () => {
  const { user: currentUser } = useUser();
  const authFetch = useAuthFetch();

  // L'import CSV est réservé aux rôles que le back autorise sur /users/import
  const peutImporterCsv = currentUser?.roles?.some((r: string) => ["SuperAdmin", "Admin"].includes(r)) ?? false;

  const [users, setUsers] = useState<User[]>([]);
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingOrganismes, setIsLoadingOrganismes] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);
  const [showImportCSV, setShowImportCSV] = useState(false);
  // En édition : groupes dont l'utilisateur est déjà membre et qu'on va retirer (checkbox décochée)
  const [groupesARetirer, setGroupesARetirer] = useState<Set<string>>(new Set());
  const [userSearch, setUserSearch] = useState("");
  // Lien d'activation à transmettre (renvoyé par l'API uniquement quand l'envoi de mail est désactivé)
  const [activationLink, setActivationLink] = useState<{ email: string; path: string } | null>(null);

  const [formData, setFormData] = useState(formulaireVide);

  const recupererUtilisateurs = useCallback(async () => {
    try {
      setIsLoading(true);
      const result = await authFetch<User[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/accessible`
      );

      if (result.success && result.data) {
        setUsers(result.data);
        setError(null);
      } else {
        setError(result.error || "Échec du chargement des utilisateurs");
      }
    } catch (err: unknown) {
      setError(messageErreur(err, "Erreur lors du chargement des utilisateurs"));
    } finally {
      setIsLoading(false);
    }
  }, [authFetch]);

  const recupererOrganismes = useCallback(async () => {
    try {
      setIsLoadingOrganismes(true);
      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`
      );

      if (result.success && result.data) {
        setOrganismes(result.data);
      } else {
        setOrganismes([]);
      }
    } catch {
      setOrganismes([]);
    } finally {
      setIsLoadingOrganismes(false);
    }
  }, [authFetch]);

  const recupererGroupes = useCallback(async (organizeId?: string) => {
    try {
      const endpoint = organizeId
        ? `${process.env.NEXT_PUBLIC_API_BASE_URL}/groups/all?organism_id=${organizeId}`
        : `${process.env.NEXT_PUBLIC_API_BASE_URL}/groups/all`;

      // Groupe tel que renvoyé par /groups/all (id ou _id selon l'ancienneté du document)
      const result = await authFetch<{ id?: string; _id?: string; name?: string; organism_id?: string }[]>(endpoint);

      if (result.success && result.data) {
        const groupList: Group[] = result.data.map((g) => ({
          id: g.id || g._id || "",
          name: g.name || g.id || "",
          organism_id: g.organism_id,
        }));
        setGroups(groupList);
      } else {
        setGroups([]);
      }
    } catch {
      setGroups([]);
    }
  }, [authFetch]);

  useEffect(() => {
    recupererUtilisateurs();
  }, [recupererUtilisateurs]);

  useEffect(() => {
    if (currentUser?.roles?.includes("SuperAdmin")) {
      recupererOrganismes();
    }
  }, [currentUser, recupererOrganismes]);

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
    const selectedRole = formData.roles[0];
    const isSuperAdminCreation = selectedRole === "SuperAdmin";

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

    try {
      const createUrl = isSuperAdminCreation
        ? `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/register`
        : `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/create`;

      const result = await authFetch<User & { activation_path?: string }>(
        createUrl,
        {
          method: "POST",
          body: JSON.stringify({
            email: formData.email,
            nom: formData.nom.trim(),
            prenom: formData.prenom.trim(),
            roles: formData.roles,
            is_active: formData.is_active,
            organism_id: isSuperAdminCreation ? null : formData.organism_id,
          }),
        }
      );

      if (result.success && result.data) {
        const activationPath = result.data.activation_path;
        setUsers([...users, result.data]);
        await ajouterAuGroupe(result.data.id, formData.group_id);
        await recupererUtilisateurs();
        invaliderUtilisateurs();
        reinitialiserFormulaire();
        if (activationPath) {
          setActivationLink({ email: formData.email, path: activationPath });
        }
      } else {
        alert(result.error || "Échec de la création de l'utilisateur");
      }
    } catch (err: unknown) {
      alert(messageErreur(err, "Erreur lors de la création de l'utilisateur"));
    }
  };

  // L'appartenance à un groupe est portée par le groupe : l'utilisateur y est ajouté après son enregistrement
  const ajouterAuGroupe = async (userId?: string, groupId?: string) => {
    if (!userId || !groupId) return;
    try {
      await groupService.addMember(groupId, userId);
    } catch (err: unknown) {
      alert(messageErreur(err, "L'utilisateur est enregistré, mais son ajout au groupe a échoué"));
    }
  };

  // Applique en une fois l'ajout à un nouveau groupe et les retraits des groupes décochés,
  // puis ne recharge la liste qu'une seule fois (évite un recupererUtilisateurs par appel de groupe).
  const appliquerChangementsDeGroupe = async (
    userId?: string,
    nouveauGroupId?: string,
    groupesARetirerIds?: Set<string>
  ) => {
    if (!userId) return;
    const retraits = Array.from(groupesARetirerIds || []);
    if (!nouveauGroupId && retraits.length === 0) return;

    if (nouveauGroupId) {
      await ajouterAuGroupe(userId, nouveauGroupId);
    }
    for (const groupId of retraits) {
      try {
        await groupService.removeMember(groupId, userId);
      } catch (err: unknown) {
        alert(messageErreur(err, "Le retrait d'un groupe a échoué"));
      }
    }
    await recupererUtilisateurs();
  };

  const gererMiseAJourUtilisateur = async (email: string) => {
    const user = users.find((u) => u.email === email);
    if (!user) return;

    try {
      const result = await authFetch<User>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/update/${email}`,
        {
          method: "PUT",
          body: JSON.stringify({
            roles: formData.roles,
            is_active: formData.is_active,
          }),
        }
      );

      if (result.success && result.data) {
        const updatedUser = result.data;
        setUsers(users.map((u) => (u.email === email ? updatedUser : u)));
        await appliquerChangementsDeGroupe(updatedUser.id, formData.group_id, groupesARetirer);
        invaliderUtilisateurs();
        setEditingId(null);
        reinitialiserFormulaire();
      } else {
        alert(result.error || "Échec de la mise à jour de l'utilisateur");
      }
    } catch (err: unknown) {
      alert(messageErreur(err, "Erreur lors de la mise à jour de l'utilisateur"));
    }
  };

  const gererEnvoiReinitialisationMotDePasse = async (email: string) => {
    if (!confirm(`Envoyer un lien de réinitialisation de mot de passe à ${email} ?`)) return;

    try {
      const result = await authFetch<{ message?: string; activation_path?: string }>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/send-password-reset/${encodeURIComponent(email)}`,
        { method: "POST" }
      );

      if (result.success && result.data) {
        if (result.data.activation_path) {
          // Envoi de mail désactivé : l'admin transmet lui-même le lien
          setActivationLink({ email, path: result.data.activation_path });
        } else {
          alert(result.data.message || "Email de réinitialisation envoyé");
        }
      } else {
        alert(result.error || "Échec de l'envoi de la réinitialisation");
      }
    } catch (err: unknown) {
      alert(messageErreur(err, "Erreur lors de l'envoi de la réinitialisation"));
    }
  };

  const gererSuppressionUtilisateur = async (email: string) => {
    if (!confirm(`Êtes-vous sûr de vouloir supprimer ${email} ?`)) return;

    try {
      const result = await authFetch<{ success: boolean }>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/users/management/delete/${email}`,
        { method: "DELETE" }
      );

      if (result.success) {
        setUsers(users.filter((u) => u.email !== email));
        invaliderUtilisateurs();
      } else {
        alert(result.error || "Échec de la suppression de l'utilisateur");
      }
    } catch (err: unknown) {
      alert(messageErreur(err, "Erreur lors de la suppression de l'utilisateur"));
    }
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
