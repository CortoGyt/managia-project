import { useCallback, useEffect, useState } from "react";
import { useQueryClient } from "react-query";
import { useAuthFetch } from "@/hooks/useAuthFetch";
import {
  parTypeVide,
  type Modele,
  type ModelesParType,
  type Organisme,
  type ReponsePreferences,
  type SelectionParType,
  type TypeModele,
} from "./types";

interface Parametres {
  estSuperAdmin: boolean;
  organismeUtilisateur?: string;
}

/**
 * Chargement et enregistrement des modèles IA alloués à un organisme.
 *
 * Charge les modèles actifs (groupés par type), les préférences de l'organisme
 * et, pour le SuperAdmin, la liste des organismes. La sélection affichée est
 * recalculée à partir des modèles autorisés chaque fois que l'un ou l'autre change.
 */
export function useAllocationModeles({ estSuperAdmin, organismeUtilisateur }: Parametres) {
  const authFetch = useAuthFetch();
  const queryClient = useQueryClient();

  const [modeles, setModeles] = useState<ModelesParType>(parTypeVide<Modele>());
  const [selection, setSelection] = useState<SelectionParType>(parTypeVide<string>());
  const [modelesAutorises, setModelesAutorises] = useState<string[]>([]);
  const [organisations, setOrganisations] = useState<Organisme[]>([]);
  const [organismeChoisi, setOrganismeChoisi] = useState<string | null>(null);
  const [chargement, setChargement] = useState(true);
  const [enregistrement, setEnregistrement] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [succes, setSucces] = useState<string | null>(null);

  // Récupère tous les modèles IA actifs, groupés par type
  const recupererModeles = useCallback(async () => {
    try {
      setChargement(true);
      setErreur(null);

      const result = await authFetch<Modele[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/models/active`,
        { method: "GET" }
      );

      if (!result.success || !result.data) {
        throw new Error(result.error || "Échec du chargement des modèles IA");
      }

      const groupes = parTypeVide<Modele>();
      result.data.forEach((modele) => {
        if (groupes[modele.type]) {
          groupes[modele.type].push(modele);
        }
      });
      setModeles(groupes);
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur lors du chargement des modèles IA");
    }
  }, [authFetch]);

  // Récupère tous les organismes (SuperAdmin)
  const recupererOrganismes = useCallback(async () => {
    try {
      const result = await authFetch<Organisme[]>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/`,
        { method: "GET" }
      );
      if (result.success && result.data) {
        setOrganisations(result.data);
      }
    } catch (err) {
      console.error("Échec du chargement des organismes :", err);
      alert("Impossible de charger la liste des organismes.");
    }
  }, [authFetch]);

  // Récupère les préférences actuelles d'un organisme
  const recupererPreferences = useCallback(async (organismeId: string) => {
    try {
      const result = await authFetch<ReponsePreferences>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${organismeId}/preferences`,
        { method: "GET" }
      );
      if (result.success && result.data) {
        setModelesAutorises(result.data.allowed_models || []);
      }
    } catch {
      // Pas d'erreur affichée si les préférences n'existent pas encore (première configuration)
      setModelesAutorises([]);
    }
  }, [authFetch]);

  // La sélection affichée suit les modèles autorisés
  useEffect(() => {
    const garderAutorises = (liste: Modele[]) =>
      liste.filter((m) => modelesAutorises.includes(m.model_id)).map((m) => m.model_id);
    setSelection({
      text: garderAutorises(modeles.text),
      image: garderAutorises(modeles.image),
      video: garderAutorises(modeles.video),
    });
  }, [modelesAutorises, modeles]);

  // Initialisation : modèles, organismes (SuperAdmin) et préférences de l'organisme
  useEffect(() => {
    const initialiser = async () => {
      try {
        if (estSuperAdmin) {
          await recupererOrganismes();
          if (organismeUtilisateur) {
            setOrganismeChoisi(organismeUtilisateur);
            await recupererModeles();
            await recupererPreferences(organismeUtilisateur);
          } else {
            // SuperAdmin sans organisme : il doit en choisir un dans la liste
            setOrganismeChoisi(null);
            await recupererModeles();
            setModelesAutorises([]);
          }
        } else {
          if (!organismeUtilisateur) {
            setErreur("Identifiant de l'organisme introuvable");
            setChargement(false);
            return;
          }
          setOrganismeChoisi(organismeUtilisateur);
          await recupererModeles();
          await recupererPreferences(organismeUtilisateur);
        }
      } finally {
        setChargement(false);
      }
    };

    initialiser();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const choisirOrganisme = async (organismeId: string) => {
    try {
      setOrganismeChoisi(organismeId);
      await recupererPreferences(organismeId);
    } catch {
      setErreur("Échec du chargement des préférences de l'organisme sélectionné");
    }
  };

  const basculerModele = (modeleId: string, type: TypeModele) => {
    setSelection((precedente) => {
      const liste = precedente[type];
      return {
        ...precedente,
        [type]: liste.includes(modeleId)
          ? liste.filter((id) => id !== modeleId)
          : [...liste, modeleId],
      };
    });
  };

  const viderType = (type: TypeModele) => {
    setSelection((precedente) => ({ ...precedente, [type]: [] }));
  };

  const enregistrer = async () => {
    if (!organismeChoisi) {
      setErreur("Veuillez d'abord sélectionner un organisme");
      return;
    }

    try {
      setEnregistrement(true);
      setErreur(null);
      setSucces(null);

      const result = await authFetch<ReponsePreferences>(
        `${process.env.NEXT_PUBLIC_API_BASE_URL}/organismes/${organismeChoisi}/preferences`,
        {
          method: "PUT",
          body: JSON.stringify({
            allowed_models: Array.from(new Set([
              ...selection.text,
              ...selection.image,
              ...selection.video,
            ])),
          }),
        }
      );

      if (!result.success) {
        throw new Error(result.error || "Échec de l'enregistrement des préférences");
      }

      setSucces("Allocations de modèles IA enregistrées avec succès.");
      queryClient.invalidateQueries(["org-preferences", organismeChoisi]);
      setTimeout(() => setSucces(null), 5000);
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Erreur lors de l'enregistrement des préférences");
    } finally {
      setEnregistrement(false);
    }
  };

  return {
    modeles,
    selection,
    organisations,
    organismeChoisi,
    chargement,
    enregistrement,
    erreur,
    succes,
    choisirOrganisme,
    basculerModele,
    viderType,
    enregistrer,
  };
}
