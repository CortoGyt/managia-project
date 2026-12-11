"use client";

import { useCallback, useEffect, useState } from "react";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import { FormateurApi, ModeleActif, OrganismeApi } from "@/lib/types-api";
import { valeurDatetimeLocaleVersChaineIso } from "@/lib/utils";
import { Session } from "@/types";
import { FormulaireCreation, FormulaireEdition, OptionModele, Organisation } from "./types";

const API = process.env.NEXT_PUBLIC_API_BASE_URL;

// Résultat d'une écriture : la page décide de ce qu'elle affiche (alerte, panneau refermé, message d'erreur)
export type Resultat = { ok: true } | { ok: false; message: string };

interface Options {
  estSuperAdmin: boolean;
  // Organisme de l'utilisateur : celui qu'un Admin gère (le SuperAdmin choisit le sien dans un sélecteur)
  organismeUtilisateur?: string;
}

/**
 * Données et appels à l'API de la gestion des sessions : organismes (SuperAdmin), modèles IA actifs,
 * formateurs et sessions de l'organisme géré, création, modification et suppression avec leurs contrôles.
 * Les formulaires, les panneaux et les confirmations restent dans la page.
 */
export function useGestionSessions({ estSuperAdmin, organismeUtilisateur }: Options) {
  const authFetch = useAuthFetch();

  const [sessions, setSessions] = useState<Session[]>([]);
  const [organizations, setOrganizations] = useState<Organisation[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string>("");
  const [formateurs, setFormateurs] = useState<FormateurApi[]>([]);
  const [availableModels, setAvailableModels] = useState<OptionModele[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Organisme dont on gère les sessions
  const orgId: string | undefined = (estSuperAdmin ? selectedOrgId : organismeUtilisateur) || undefined;

  // Modèles IA actifs (global, une seule fois)
  useEffect(() => {
    const recupererModeles = async () => {
      try {
        const result = await authFetch<ModeleActif[]>(`${API}/models/active`, { method: "GET" });
        if (result.success && result.data) {
          setAvailableModels(result.data.map((m) => ({ id: m.model_id, name: m.display_name || m.name || "" })));
        }
      } catch (err) {
        console.error("Échec du chargement des modèles IA :", err);
      }
    };
    recupererModeles();
  }, [authFetch]);

  // Organismes : le sélecteur est réservé au SuperAdmin
  useEffect(() => {
    if (!estSuperAdmin) return;
    const recupererOrganismes = async () => {
      try {
        const result = await authFetch<OrganismeApi[]>(`${API}/organismes/`, { method: "GET" });
        if (result.success && result.data) {
          const orgs = result.data.map((org) => ({ _id: org._id, name: org.nom || org.name || "Sans nom" }));
          setOrganizations(orgs);
          if (orgs.length > 0) setSelectedOrgId((prev) => prev || orgs[0]._id);
        }
      } catch (err) {
        console.error("Échec du chargement des organismes :", err);
      }
    };
    recupererOrganismes();
  }, [estSuperAdmin, authFetch]);

  // Formateurs de l'organisme (un Admin ne peut de toute façon obtenir que les siens)
  useEffect(() => {
    if (!orgId) {
      setFormateurs([]);
      return;
    }
    const recupererFormateurs = async () => {
      try {
        const params = new URLSearchParams({ organism_id: orgId });
        const result = await authFetch<FormateurApi[]>(`${API}/users/management/formaturs?${params.toString()}`, {
          method: "GET",
        });
        setFormateurs(result.success && result.data ? result.data : []);
      } catch (err) {
        console.error("Échec du chargement des formateurs :", err);
        setFormateurs([]);
      }
    };
    recupererFormateurs();
  }, [orgId, authFetch]);

  // Sessions de l'organisme ; renvoie false si la réponse n'est pas valide
  const rechargerSessions = useCallback(async (): Promise<boolean> => {
    const result = await authFetch<Session[]>(`${API}/sessions/all_session/`, { method: "GET" });
    if (result.success && result.data) {
      setSessions(result.data.filter((s) => s.organization_id === orgId));
      return true;
    }
    return false;
  }, [authFetch, orgId]);

  useEffect(() => {
    if (!orgId) return;
    const chargerDonnees = async () => {
      try {
        setLoading(true);
        setError(null);
        if (!(await rechargerSessions())) setError("Échec du chargement des sessions");
      } catch {
        setError("Échec du chargement des sessions");
      } finally {
        setLoading(false);
      }
    };
    chargerDonnees();
  }, [orgId, rechargerSessions]);

  const creerSession = async (formulaire: FormulaireCreation, modeles: string[]): Promise<Resultat> => {
    if (!formulaire.session_name || !formulaire.formateur_id || !formulaire.group_id ||
        !formulaire.start_time || !formulaire.end_time) {
      return { ok: false, message: "Veuillez remplir tous les champs obligatoires" };
    }
    if (new Date(formulaire.end_time) <= new Date(formulaire.start_time)) {
      return { ok: false, message: "La date de fin doit être après la date de début" };
    }
    try {
      const result = await authFetch<unknown>(`${API}/sessions/create_session`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_name: formulaire.session_name,
          description: formulaire.description || undefined,
          formateur_id: formulaire.formateur_id,
          start_time: valeurDatetimeLocaleVersChaineIso(formulaire.start_time),
          end_time: valeurDatetimeLocaleVersChaineIso(formulaire.end_time),
          group_id: formulaire.group_id,
          organization_id: orgId,
          model_allocation: modeles,
        }),
      });
      return result.success ? { ok: true } : { ok: false, message: result.error || "Échec de la création de la session" };
    } catch {
      return { ok: false, message: "Erreur lors de la création de la session" };
    }
  };

  const mettreAJourSession = async (sessionId: string, formulaire: FormulaireEdition): Promise<Resultat> => {
    if (!formulaire.start_time || !formulaire.end_time) {
      return { ok: false, message: "Dates obligatoires" };
    }
    const fin = new Date(formulaire.end_time);
    if (fin <= new Date(formulaire.start_time)) {
      return { ok: false, message: "La date de fin doit être après la date de début" };
    }
    // B5 : remettre "En cours" une session dont la date de fin est déjà passée ne change rien à l'affichage
    // (estSessionReellementTerminee retombe sur end_time) ni aux filtres qui lisent le statut brut en base :
    // ce serait une incohérence silencieuse. Pousser end_time dans le futur reste possible.
    if (formulaire.status === "En cours" && fin <= new Date()) {
      return {
        ok: false,
        message: 'Impossible de remettre "En cours" une session dont la date de fin est déjà passée. Modifiez aussi la date de fin si besoin.',
      };
    }
    try {
      const result = await authFetch<unknown>(`${API}/sessions/update/${sessionId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          description: formulaire.description,
          start_time: valeurDatetimeLocaleVersChaineIso(formulaire.start_time),
          end_time: valeurDatetimeLocaleVersChaineIso(formulaire.end_time),
          status: formulaire.status,
        }),
      });
      return result.success ? { ok: true } : { ok: false, message: result.error || "Échec de la mise à jour" };
    } catch {
      return { ok: false, message: "Erreur lors de la mise à jour" };
    }
  };

  const supprimerSession = async (sessionId: string): Promise<Resultat> => {
    try {
      const result = await authFetch<unknown>(`${API}/sessions/delete/${sessionId}`, { method: "DELETE" });
      return result.success ? { ok: true } : { ok: false, message: result.error || "Échec de la suppression" };
    } catch {
      return { ok: false, message: "Erreur lors de la suppression" };
    }
  };

  return {
    orgId,
    organizations,
    selectedOrgId,
    setSelectedOrgId,
    formateurs,
    availableModels,
    sessions,
    loading,
    error,
    setError,
    rechargerSessions,
    creerSession,
    mettreAJourSession,
    supprimerSession,
  };
}
