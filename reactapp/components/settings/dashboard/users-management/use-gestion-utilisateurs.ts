"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { invaliderUtilisateurs } from "@/lib/invaliderUtilisateurs";
import { messageErreur } from "@/lib/erreurs";
import { groupService } from "@/services/groupService";
import { User } from "@/types";
import { FormulaireUtilisateur, Group, Organisme } from "./types";

const API = process.env.NEXT_PUBLIC_API_BASE_URL;

// Résultat d'une écriture : la page décide de ce qu'elle affiche (alerte, lien d'activation, formulaire refermé)
export type Resultat<T = undefined> = { ok: true; donnees: T } | { ok: false; message: string };

interface Options {
  estSuperAdmin: boolean;
  // Affiche un incident secondaire sans interrompre l'opération (ex. : compte créé mais ajout au groupe refusé)
  signaler?: (message: string) => void;
}

/**
 * Appels à l'API de la page de gestion des utilisateurs : listes (utilisateurs, organismes, groupes)
 * et écritures (création, mise à jour avec changements de groupe, réinitialisation, suppression).
 * L'état du formulaire, l'édition en cours et les confirmations restent dans la page.
 */
export function useGestionUtilisateurs({ estSuperAdmin, signaler = (message) => alert(message) }: Options) {
  const authFetch = useAuthFetch();

  const [users, setUsers] = useState<User[]>([]);
  const [organismes, setOrganismes] = useState<Organisme[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoadingOrganismes, setIsLoadingOrganismes] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const recupererUtilisateurs = useCallback(async () => {
    try {
      setIsLoading(true);
      const result = await authFetch<User[]>(`${API}/users/management/accessible`);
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
      const result = await authFetch<Organisme[]>(`${API}/organismes/`);
      setOrganismes(result.success && result.data ? result.data : []);
    } catch {
      setOrganismes([]);
    } finally {
      setIsLoadingOrganismes(false);
    }
  }, [authFetch]);

  const recupererGroupes = useCallback(async (organismId?: string) => {
    try {
      const endpoint = organismId ? `${API}/groups/all?organism_id=${organismId}` : `${API}/groups/all`;
      // Groupe tel que renvoyé par /groups/all (id ou _id selon l'ancienneté du document)
      const result = await authFetch<{ id?: string; _id?: string; name?: string; organism_id?: string }[]>(endpoint);
      if (result.success && result.data) {
        setGroups(
          result.data.map((g) => ({ id: g.id || g._id || "", name: g.name || g.id || "", organism_id: g.organism_id }))
        );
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
    if (estSuperAdmin) recupererOrganismes();
  }, [estSuperAdmin, recupererOrganismes]);

  // L'appartenance à un groupe est portée par le groupe : l'utilisateur y est ajouté après son enregistrement
  const ajouterAuGroupe = async (userId?: string, groupId?: string) => {
    if (!userId || !groupId) return;
    try {
      await groupService.addMember(groupId, userId);
    } catch (err: unknown) {
      signaler(messageErreur(err, "L'utilisateur est enregistré, mais son ajout au groupe a échoué"));
    }
  };

  // Applique en une fois l'ajout à un nouveau groupe et les retraits des groupes décochés,
  // puis ne recharge la liste qu'une seule fois
  const appliquerChangementsDeGroupe = async (userId?: string, nouveauGroupId?: string, aRetirer?: Set<string>) => {
    if (!userId) return;
    const retraits = Array.from(aRetirer || []);
    if (!nouveauGroupId && retraits.length === 0) return;
    if (nouveauGroupId) await ajouterAuGroupe(userId, nouveauGroupId);
    for (const groupId of retraits) {
      try {
        await groupService.removeMember(groupId, userId);
      } catch (err: unknown) {
        signaler(messageErreur(err, "Le retrait d'un groupe a échoué"));
      }
    }
    await recupererUtilisateurs();
  };

  const creerUtilisateur = async (
    formulaire: FormulaireUtilisateur
  ): Promise<Resultat<{ activationPath?: string }>> => {
    const estCreationSuperAdmin = formulaire.roles[0] === "SuperAdmin";
    try {
      const result = await authFetch<User & { activation_path?: string }>(
        estCreationSuperAdmin ? `${API}/users/register` : `${API}/users/management/create`,
        {
          method: "POST",
          body: JSON.stringify({
            email: formulaire.email,
            nom: formulaire.nom.trim(),
            prenom: formulaire.prenom.trim(),
            roles: formulaire.roles,
            is_active: formulaire.is_active,
            organism_id: estCreationSuperAdmin ? null : formulaire.organism_id,
          }),
        }
      );
      if (!result.success || !result.data) {
        return { ok: false, message: result.error || "Échec de la création de l'utilisateur" };
      }
      const cree = result.data;
      setUsers((precedents) => [...precedents, cree]);
      await ajouterAuGroupe(cree.id, formulaire.group_id);
      await recupererUtilisateurs();
      invaliderUtilisateurs();
      return { ok: true, donnees: { activationPath: cree.activation_path } };
    } catch (err: unknown) {
      return { ok: false, message: messageErreur(err, "Erreur lors de la création de l'utilisateur") };
    }
  };

  // Seuls le rôle et le statut sont modifiables ; les groupes passent par appliquerChangementsDeGroupe
  const mettreAJourUtilisateur = async (
    email: string,
    formulaire: FormulaireUtilisateur,
    groupesARetirer: Set<string>
  ): Promise<Resultat> => {
    try {
      const result = await authFetch<User>(`${API}/users/management/update/${email}`, {
        method: "PUT",
        body: JSON.stringify({ roles: formulaire.roles, is_active: formulaire.is_active }),
      });
      if (!result.success || !result.data) {
        return { ok: false, message: result.error || "Échec de la mise à jour de l'utilisateur" };
      }
      const misAJour = result.data;
      setUsers((precedents) => precedents.map((u) => (u.email === email ? misAJour : u)));
      await appliquerChangementsDeGroupe(misAJour.id, formulaire.group_id, groupesARetirer);
      invaliderUtilisateurs();
      return { ok: true, donnees: undefined };
    } catch (err: unknown) {
      return { ok: false, message: messageErreur(err, "Erreur lors de la mise à jour de l'utilisateur") };
    }
  };

  // Envoi de mail désactivé : l'API renvoie le lien d'activation, à transmettre par l'admin lui-même
  const envoyerReinitialisation = async (
    email: string
  ): Promise<Resultat<{ activationPath?: string; message?: string }>> => {
    try {
      const result = await authFetch<{ message?: string; activation_path?: string }>(
        `${API}/users/management/send-password-reset/${encodeURIComponent(email)}`,
        { method: "POST" }
      );
      if (!result.success || !result.data) {
        return { ok: false, message: result.error || "Échec de l'envoi de la réinitialisation" };
      }
      return { ok: true, donnees: { activationPath: result.data.activation_path, message: result.data.message } };
    } catch (err: unknown) {
      return { ok: false, message: messageErreur(err, "Erreur lors de l'envoi de la réinitialisation") };
    }
  };

  const supprimerUtilisateur = async (email: string): Promise<Resultat> => {
    try {
      const result = await authFetch<{ success: boolean }>(`${API}/users/management/delete/${email}`, {
        method: "DELETE",
      });
      if (!result.success) {
        return { ok: false, message: result.error || "Échec de la suppression de l'utilisateur" };
      }
      setUsers((precedents) => precedents.filter((u) => u.email !== email));
      invaliderUtilisateurs();
      return { ok: true, donnees: undefined };
    } catch (err: unknown) {
      return { ok: false, message: messageErreur(err, "Erreur lors de la suppression de l'utilisateur") };
    }
  };

  return {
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
  };
}
