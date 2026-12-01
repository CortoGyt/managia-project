"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { useUser } from "@/components/user/UserContext";
import { Users, Plus, Edit2, Trash2, X, CheckCircle, Save, KeyRound } from "lucide-react";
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
import { User } from "@/types";
import UserImportCSV from "@/components/settings/dashboard/user_import_csv";
import ActivationLinkBox from "@/components/settings/dashboard/ActivationLinkBox";
import { libelleRole } from "@/lib/roles";
import { groupService } from "@/services/groupService";

interface Organisme {
  _id: string;
  nom: string;
  ville?: string;
}

interface Group {
  id: string;
  name: string;
  organism_id?: string;
}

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
  const [groupSearch, setGroupSearch] = useState("");
  const [showGroupSuggestions, setShowGroupSuggestions] = useState(false);
  // En édition : groupes dont l'utilisateur est déjà membre et qu'on va retirer (checkbox décochée)
  const [groupesARetirer, setGroupesARetirer] = useState<Set<string>>(new Set());
  const [userSearch, setUserSearch] = useState("");
  // Lien d'activation à transmettre (renvoyé par l'API uniquement quand l'envoi de mail est désactivé)
  const [activationLink, setActivationLink] = useState<{ email: string; path: string } | null>(null);

  const [formData, setFormData] = useState({
    email: "",
    nom: "",
    prenom: "",
    roles: ["Formé"],
    is_active: true,
    organism_id: "",
    group_id: "",
  });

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
    } catch (err: any) {
      setError(err.message || "Erreur lors du chargement des utilisateurs");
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

      const result = await authFetch<any[]>(endpoint);

      if (result.success && result.data) {
        const groupList: Group[] = result.data.map((g: any) => ({
          id: g.id || g._id,
          name: g.name || g.id,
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

      const result = await authFetch<User>(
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
        const activationPath = (result.data as any).activation_path as string | undefined;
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
    } catch (err: any) {
      alert(err.message || "Erreur lors de la création de l'utilisateur");
    }
  };

  // L'appartenance à un groupe est portée par le groupe : l'utilisateur y est ajouté après son enregistrement
  const ajouterAuGroupe = async (userId?: string, groupId?: string) => {
    if (!userId || !groupId) return;
    try {
      await groupService.addMember(groupId, userId);
    } catch (err: any) {
      alert(err.message || "L'utilisateur est enregistré, mais son ajout au groupe a échoué");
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
      } catch (err: any) {
        alert(err.message || "Le retrait d'un groupe a échoué");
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
    } catch (err: any) {
      alert(err.message || "Erreur lors de la mise à jour de l'utilisateur");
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
    } catch (err: any) {
      alert(err.message || "Erreur lors de l'envoi de la réinitialisation");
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
    } catch (err: any) {
      alert(err.message || "Erreur lors de la suppression de l'utilisateur");
    }
  };

  const reinitialiserFormulaire = () => {
    setFormData({
      email: "",
      nom: "",
      prenom: "",
      roles: ["Formé"],
      is_active: true,
      organism_id: "",
      group_id: "",
    });
    setGroupSearch("");
    setShowGroupSuggestions(false);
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
    setGroupSearch("");
    setShowGroupSuggestions(false);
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
        <Card className="p-6 mb-8 bg-blue-50 dark:bg-blue-900/20 border-blue-200">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg font-semibold">Créer un nouvel utilisateur</h3>
            <button onClick={reinitialiserFormulaire} className="p-1 hover:bg-gray-200 dark:hover:bg-gray-700 rounded">
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium mb-2">Email</label>
              <Input
                type="email"
                placeholder="user@example.com"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Nom <span className="text-red-500">*</span></label>
              <Input
                type="text"
                placeholder="Nom de famille"
                value={formData.nom}
                onChange={(e) => setFormData({ ...formData, nom: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Prénom <span className="text-red-500">*</span></label>
              <Input
                type="text"
                placeholder="Prénom"
                value={formData.prenom}
                onChange={(e) => setFormData({ ...formData, prenom: e.target.value })}
                className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Rôle</label>
              <Select
                value={formData.roles[0]}
                onValueChange={(value) =>
                  setFormData({
                    ...formData,
                    roles: [value],
                    organism_id:
                      value === "SuperAdmin"
                        ? ""
                        : !currentUser?.roles?.includes("SuperAdmin")
                          ? currentUser?.organism_id || formData.organism_id
                          : formData.organism_id,
                    group_id: ["Formateur", "Formé"].includes(value) ? formData.group_id : "",
                  })
                }
              >
                <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="Formé">{libelleRole("Formé")}</SelectItem>
                  <SelectItem value="Formateur">{libelleRole("Formateur")}</SelectItem>
                  {currentUser.roles?.includes("SuperAdmin") && (
                    <>
                      <SelectItem value="Admin">{libelleRole("Admin")}</SelectItem>
                      <SelectItem value="SuperAdmin">{libelleRole("SuperAdmin")}</SelectItem>
                    </>
                  )}
                </SelectContent>
              </Select>
            </div>

            <div>
              <label className="block text-sm font-medium mb-2">Organisme</label>
              {currentUser.roles?.includes("SuperAdmin") ? (
                <Select
                  value={formData.organism_id}
                  onValueChange={(value) => setFormData({ ...formData, organism_id: value })}
                >
                  <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                    <SelectValue placeholder={isLoadingOrganismes ? "Chargement des organismes..." : "Sélectionner un organisme"} />
                  </SelectTrigger>
                  <SelectContent>
                    {organismes.map((org) => (
                      <SelectItem key={org._id} value={org._id}>
                        {org.nom}
                        {org.ville ? ` - ${org.ville}` : ""}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              ) : (
                <Input
                  value={currentUser.organism_id || "Aucun organisme disponible"}
                  disabled
                  className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                />
              )}
              {currentUser.roles?.includes("SuperAdmin") && !isLoadingOrganismes && organismes.length === 0 && (
                <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">Aucun organisme trouvé. Créez-en un d&apos;abord.</p>
              )}
            </div>

            {["Formateur", "Formé"].includes(formData.roles[0]) && (
              <div className="relative">
                <label className="block text-sm font-medium mb-2">Groupe (optionnel)</label>
                <div className="relative">
                  <Input
                    placeholder="Saisissez le nom du groupe..."
                    value={groupSearch}
                    onChange={(e) => {
                      setGroupSearch(e.target.value);
                      setShowGroupSuggestions(true);
                    }}
                    onFocus={() => setShowGroupSuggestions(true)}
                    className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
                  />
                  {showGroupSuggestions && groupSearch && (
                    <div className="absolute top-full left-0 right-0 mt-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded shadow-lg max-h-48 overflow-y-auto z-10">
                      {groups
                        .filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase()))
                        .map((group) => (
                          <div
                            key={group.id}
                            onClick={() => {
                              setFormData({ ...formData, group_id: group.id });
                              setGroupSearch(group.name);
                              setShowGroupSuggestions(false);
                            }}
                            className="px-4 py-2 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer text-sm"
                          >
                            {group.name}
                          </div>
                        ))}
                      {groups.filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase())).length === 0 && (
                        <div className="px-4 py-2 text-sm text-gray-500 dark:text-gray-400">Aucun groupe trouvé</div>
                      )}
                    </div>
                  )}
                  {formData.group_id && !groupSearch && (
                    <div className="text-xs text-green-600 dark:text-green-400 mt-1">
                      ✓ Groupe sélectionné : {groups.find((g) => g.id === formData.group_id)?.name || formData.group_id}
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="flex items-center gap-2 mt-6">
              <input
                type="checkbox"
                checked={formData.is_active}
                onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                className="w-4 h-4"
              />
              <label className="text-sm font-medium">Actif</label>
            </div>
          </div>

          <div className="flex gap-2 justify-end">
            <Button variant="outline" onClick={reinitialiserFormulaire} className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
              Annuler
            </Button>
            <Button onClick={gererCreationUtilisateur} className="bg-blue-500 hover:bg-blue-600 text-white">
              <Plus className="w-4 h-4 mr-2" />
              Créer l&apos;utilisateur
            </Button>
          </div>
        </Card>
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

      {!showImportCSV && !isLoading && users.length > 0 && (
        <div className="mb-4 p-4 rounded-lg border border-blue-200 dark:border-blue-800 bg-blue-50 dark:bg-blue-900/20">
          <p className="text-sm font-semibold mb-2">Actions disponibles sur chaque utilisateur</p>
          <ul className="space-y-2 text-sm text-muted-foreground">
            <li className="flex items-start gap-2">
              <Edit2 className="w-4 h-4 text-blue-500 mt-0.5 flex-shrink-0" />
              <span>
                <span className="font-medium text-foreground">Modifier</span> : changer le rôle, le statut (actif ou
                inactif) et les groupes de l&apos;utilisateur. Le nom, le prénom et l&apos;organisme ne sont pas modifiables.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <KeyRound className="w-4 h-4 text-amber-500 mt-0.5 flex-shrink-0" />
              <span>
                <span className="font-medium text-foreground">Lien de réinitialisation du mot de passe</span> : génère un
                lien pour que l&apos;utilisateur choisisse un nouveau mot de passe. Il lui est envoyé par mail ; si
                l&apos;envoi de mails est désactivé, le lien s&apos;affiche ici et vous le lui transmettez vous-même.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <Trash2 className="w-4 h-4 text-red-500 mt-0.5 flex-shrink-0" />
              <span>
                <span className="font-medium text-foreground">Supprimer</span> : supprime le compte de l&apos;utilisateur,
                après confirmation.
              </span>
            </li>
          </ul>
          <p className="text-xs text-muted-foreground mt-3">
            Vous ne pouvez ni réinitialiser le mot de passe ni supprimer votre propre compte. « Lecture seule » signifie
            que vous ne partagez aucun groupe avec cet utilisateur.
          </p>
        </div>
      )}

      {!showImportCSV && !isLoading && users.length > 0 && (
        <Card className="overflow-hidden">
          <div className="p-4 border-b">
            <Input
              type="text"
              placeholder="Rechercher (email, nom, prénom, matricule)"
              value={userSearch}
              onChange={(e) => setUserSearch(e.target.value)}
              className="dark:bg-gray-700 dark:border-gray-600 dark:text-white"
            />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-100 dark:bg-gray-900 border-b">
                <tr>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Email</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Matricule</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Rôles</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Organisme</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Groupes</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Statut</th>
                  <th className="px-6 py-3 text-left text-sm font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody>
                {(() => {
                  const filteredUsers = users.filter(user => {
                    const query = userSearch.toLowerCase();
                    return (
                      user.email?.toLowerCase().includes(query) ||
                      user.nom?.toLowerCase().includes(query) ||
                      user.prenom?.toLowerCase().includes(query) ||
                      user.matricule?.toLowerCase().includes(query)
                    );
                  });
                  return filteredUsers.map((user) => (
                  <tr key={user.email} className="border-b hover:bg-gray-50 dark:hover:bg-gray-800">
                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <Input type="email" value={formData.email} disabled className="dark:bg-gray-700 dark:border-gray-600 dark:text-white" />
                      ) : (
                        <p className="text-sm font-medium">{user.email}</p>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <p className="text-sm">{user.matricule || "-"}</p>
                    </td>

                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <Select
                          value={formData.roles[0]}
                          onValueChange={(value) => setFormData({ ...formData, roles: [value] })}
                        >
                          <SelectTrigger className="dark:bg-gray-700 dark:border-gray-600 dark:text-white">
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="Formé">{libelleRole("Formé")}</SelectItem>
                            <SelectItem value="Formateur">{libelleRole("Formateur")}</SelectItem>
                            {currentUser.roles?.includes("SuperAdmin") && (
                              <>
                                <SelectItem value="Admin">{libelleRole("Admin")}</SelectItem>
                                <SelectItem value="SuperAdmin">{libelleRole("SuperAdmin")}</SelectItem>
                              </>
                            )}
                          </SelectContent>
                        </Select>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          {user.roles?.map((role) => (
                            <span key={role} className="inline-block px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 rounded">
                              {libelleRole(role)}
                            </span>
                          ))}
                        </div>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <p className="text-sm">{user.organism_name || "-"}</p>
                    </td>

                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <div className="flex flex-col gap-2 min-w-[180px]">
                          {/* Groupes actuels : décocher = retirer de ce groupe à l'enregistrement */}
                          {(user.group_ids && user.group_ids.length > 0) && (
                            <div className="flex flex-col gap-1">
                              {user.group_ids.map((groupId, idx) => (
                                <label key={groupId} className="flex items-center gap-2 text-sm cursor-pointer">
                                  <input
                                    type="checkbox"
                                    checked={!groupesARetirer.has(groupId)}
                                    onChange={(e) => {
                                      const suivant = new Set(groupesARetirer);
                                      if (e.target.checked) {
                                        suivant.delete(groupId);
                                      } else {
                                        suivant.add(groupId);
                                      }
                                      setGroupesARetirer(suivant);
                                    }}
                                    className="w-4 h-4"
                                  />
                                  <span>{user.group_names?.[idx] || groupId}</span>
                                </label>
                              ))}
                            </div>
                          )}

                          {/* Ajout à un nouveau groupe (groupes déjà rejoints exclus des suggestions) */}
                          <div className="relative">
                            <Input
                              placeholder="Ajouter à un groupe..."
                              value={groupSearch}
                              onChange={(e) => {
                                setGroupSearch(e.target.value);
                                setShowGroupSuggestions(true);
                              }}
                              onFocus={() => setShowGroupSuggestions(true)}
                              className="dark:bg-gray-700 dark:border-gray-600 dark:text-white text-sm"
                            />
                            {showGroupSuggestions && groupSearch && (
                              <div className="absolute top-full left-0 right-0 mt-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded shadow-lg max-h-40 overflow-y-auto z-10">
                                {groups
                                  .filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase()))
                                  .filter((g) => !(user.group_ids || []).includes(g.id))
                                  .map((group) => (
                                    <div
                                      key={group.id}
                                      onClick={() => {
                                        setFormData({ ...formData, group_id: group.id });
                                        setGroupSearch(group.name);
                                        setShowGroupSuggestions(false);
                                      }}
                                      className="px-4 py-2 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer text-sm"
                                    >
                                      {group.name}
                                    </div>
                                  ))}
                                {groups
                                  .filter((g) => g.name.toLowerCase().includes(groupSearch.toLowerCase()))
                                  .filter((g) => !(user.group_ids || []).includes(g.id)).length === 0 && (
                                  <div className="px-4 py-2 text-sm text-gray-500 dark:text-gray-400">Aucun groupe trouvé</div>
                                )}
                              </div>
                            )}
                            {formData.group_id && !groupSearch && (
                              <p className="text-xs text-green-600 mt-1">
                                ✓ À ajouter : {groups.find((g) => g.id === formData.group_id)?.name || formData.group_id}
                              </p>
                            )}
                          </div>
                        </div>
                      ) : (
                        <>
                          {user.group_names && user.group_names.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {user.group_names.map((group, index) => (
                                <span key={`${group}-${index}`} className="inline-block px-2 py-1 text-xs bg-purple-100 dark:bg-purple-900 text-purple-800 dark:text-purple-200 rounded">
                                  {group}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <p className="text-sm text-gray-500">-</p>
                          )}
                        </>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      {editingId === user.email ? (
                        <label className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={formData.is_active}
                            onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                            className="w-4 h-4"
                          />
                          <span className="text-sm">Actif</span>
                        </label>
                      ) : (
                        <div className="flex items-center gap-2">
                          {user.is_active ? (
                            <>
                              <CheckCircle className="w-4 h-4 text-green-500" />
                              <span className="text-sm">Actif</span>
                            </>
                          ) : (
                            <span className="text-sm text-gray-500">Inactif</span>
                          )}
                        </div>
                      )}
                    </td>

                    <td className="px-6 py-4">
                      <div className="flex gap-2">
                        {editingId === user.email ? (
                          <>
                            <button onClick={() => gererMiseAJourUtilisateur(user.email)} className="p-2 hover:bg-green-100 dark:hover:bg-green-900/30 rounded" title="Enregistrer les modifications">
                              <Save className="w-4 h-4 text-green-500" />
                            </button>
                            <button onClick={reinitialiserFormulaire} className="p-2 hover:bg-gray-200 dark:hover:bg-gray-700 rounded" title="Annuler">
                              <X className="w-4 h-4 text-gray-500" />
                            </button>
                          </>
                        ) : user.can_manage === false ? (
                          <span className="text-xs text-gray-400 italic" title="Vous n'êtes pas membre d'un groupe commun avec cet utilisateur">
                            Lecture seule
                          </span>
                        ) : (
                          <>
                            <button onClick={() => commencerEdition(user)} className="p-2 hover:bg-blue-100 dark:hover:bg-blue-900/30 rounded" title="Modifier l'utilisateur">
                              <Edit2 className="w-4 h-4 text-blue-500" />
                            </button>
                            {user.email !== currentUser.email && (
                              <button onClick={() => gererEnvoiReinitialisationMotDePasse(user.email)} className="p-2 hover:bg-amber-100 dark:hover:bg-amber-900/30 rounded" title="Envoyer un lien de réinitialisation du mot de passe">
                                <KeyRound className="w-4 h-4 text-amber-500" />
                              </button>
                            )}
                            {user.email !== currentUser.email && (
                              <button onClick={() => gererSuppressionUtilisateur(user.email)} className="p-2 hover:bg-red-100 dark:hover:bg-red-900/30 rounded" title="Supprimer l'utilisateur">
                                <Trash2 className="w-4 h-4 text-red-500" />
                              </button>
                            )}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                  ));
                })()}
              </tbody>
            </table>
          </div>
        </Card>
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
