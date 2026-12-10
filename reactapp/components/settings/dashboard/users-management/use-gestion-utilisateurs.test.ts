import { act, renderHook, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { formulaireVide } from "./types";
import { useGestionUtilisateurs } from "./use-gestion-utilisateurs";

// Le hook passe par useAuthFetch et groupService : on les remplace, ainsi que l'invalidation du cache des listes
const { fauxFetch, groupes, fauxInvalider } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  groupes: { addMember: vi.fn(), removeMember: vi.fn() },
  fauxInvalider: vi.fn(),
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/services/groupService", () => ({ groupService: groupes }));
vi.mock("@/lib/invaliderUtilisateurs", () => ({ invaliderUtilisateurs: fauxInvalider }));

const ANNE = { id: "u1", email: "anne@test.fr", roles: ["Formateur"], is_active: true };
const LUC = { id: "u2", email: "luc@test.fr", roles: ["Formé"], is_active: true };

type Appel = { method?: string; body?: string };

function repondre(ecritures: Record<string, (options: Appel) => unknown> = {}) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    const cle = `${options.method ?? "GET"} ${String(url).replace(/^.*?\/(users|organismes|groups)/, "/$1")}`;
    for (const [motif, reponse] of Object.entries(ecritures)) {
      if (cle.startsWith(motif)) return reponse(options);
    }
    if (cle === "GET /users/management/accessible") return { success: true, data: [ANNE, LUC] };
    if (cle === "GET /organismes/") return { success: true, data: [{ _id: "org1", nom: "Formation Plus" }] };
    return { success: false, error: `Appel inattendu : ${cle}` };
  });
}

// motif : « MÉTHODE /chemin » (ex. : "POST /users/register") ; l'adresse de l'API devant le chemin est ignorée
function appels(motif: string) {
  const [methode, chemin] = motif.split(" ");
  return fauxFetch.mock.calls.filter(
    ([url, options]) => (options?.method ?? "GET") === methode && String(url).includes(chemin)
  );
}

async function monter(estSuperAdmin = false) {
  const signaler = vi.fn();
  const rendu = renderHook(() => useGestionUtilisateurs({ estSuperAdmin, signaler }));
  await waitFor(() => expect(rendu.result.current.isLoading).toBe(false));
  return { ...rendu, signaler };
}

beforeEach(() => {
  fauxFetch.mockReset();
  groupes.addMember.mockReset().mockResolvedValue(undefined);
  groupes.removeMember.mockReset().mockResolvedValue(undefined);
  fauxInvalider.mockReset();
  repondre();
});

describe("useGestionUtilisateurs : chargement", () => {
  it("charge les utilisateurs, et les organismes seulement pour un SuperAdmin", async () => {
    const { result } = await monter(false);
    expect(result.current.users).toEqual([ANNE, LUC]);
    expect(appels("/organismes/")).toHaveLength(0);

    const superAdmin = await monter(true);
    await waitFor(() => expect(superAdmin.result.current.organismes).toHaveLength(1));
  });

  it("garde le message d'erreur quand la liste ne se charge pas", async () => {
    repondre({ "GET /users/management/accessible": () => ({ success: false, error: "Accès refusé" }) });

    const { result } = await monter();

    expect(result.current.error).toBe("Accès refusé");
  });
});

describe("useGestionUtilisateurs : écritures", () => {
  it("crée un SuperAdmin par /users/register, sans organisme", async () => {
    repondre({ "POST /users/register": () => ({ success: true, data: { id: "u9", email: "sa@test.fr" } }) });
    const { result } = await monter(true);

    let resultat;
    await act(async () => {
      resultat = await result.current.creerUtilisateur({
        ...formulaireVide(), email: "sa@test.fr", nom: " Admin ", prenom: "Super", roles: ["SuperAdmin"], organism_id: "org1",
      });
    });

    expect(resultat).toEqual({ ok: true, donnees: { activationPath: undefined } });
    const corps = JSON.parse(appels("POST /users/register")[0][1].body);
    expect(corps).toMatchObject({ email: "sa@test.fr", nom: "Admin", organism_id: null });
    expect(fauxInvalider).toHaveBeenCalled();
  });

  it("crée un formé, l'ajoute au groupe choisi et renvoie le lien d'activation", async () => {
    repondre({
      "POST /users/management/create": () => ({
        success: true, data: { id: "u3", email: "eva@test.fr", activation_path: "/sign-up?session_token=x" },
      }),
    });
    const { result } = await monter();

    let resultat;
    await act(async () => {
      resultat = await result.current.creerUtilisateur({
        ...formulaireVide(), email: "eva@test.fr", nom: "Petit", prenom: "Eva", organism_id: "org1", group_id: "g1",
      });
    });

    expect(resultat).toEqual({ ok: true, donnees: { activationPath: "/sign-up?session_token=x" } });
    expect(JSON.parse(appels("POST /users/management/create")[0][1].body).organism_id).toBe("org1");
    expect(groupes.addMember).toHaveBeenCalledWith("g1", "u3");
    expect(appels("GET /users/management/accessible").length).toBeGreaterThanOrEqual(2);
  });

  it("signale un ajout au groupe refusé sans faire échouer la création", async () => {
    repondre({ "POST /users/management/create": () => ({ success: true, data: { id: "u3", email: "eva@test.fr" } }) });
    groupes.addMember.mockRejectedValue(new Error("Groupe introuvable"));
    const { result, signaler } = await monter();

    let resultat;
    await act(async () => {
      resultat = await result.current.creerUtilisateur({
        ...formulaireVide(), email: "eva@test.fr", nom: "Petit", prenom: "Eva", organism_id: "org1", group_id: "g1",
      });
    });

    expect(resultat).toMatchObject({ ok: true });
    expect(signaler).toHaveBeenCalledWith("Groupe introuvable");
  });

  it("renvoie le refus du serveur à la création", async () => {
    repondre({ "POST /users/management/create": () => ({ success: false, error: "Cet email est déjà utilisé" }) });
    const { result } = await monter();

    let resultat;
    await act(async () => {
      resultat = await result.current.creerUtilisateur({
        ...formulaireVide(), email: "anne@test.fr", nom: "Dupont", prenom: "Anne", organism_id: "org1",
      });
    });

    expect(resultat).toEqual({ ok: false, message: "Cet email est déjà utilisé" });
    expect(groupes.addMember).not.toHaveBeenCalled();
  });

  it("met à jour le rôle et le statut, ajoute au nouveau groupe et retire des groupes décochés", async () => {
    repondre({
      "PUT /users/management/update/luc@test.fr": () => ({ success: true, data: { ...LUC, roles: ["Formateur"] } }),
    });
    const { result } = await monter();

    let resultat;
    await act(async () => {
      resultat = await result.current.mettreAJourUtilisateur(
        "luc@test.fr",
        { ...formulaireVide(), roles: ["Formateur"], is_active: false, group_id: "g2" },
        new Set(["g1"])
      );
    });

    expect(resultat).toEqual({ ok: true, donnees: undefined });
    expect(JSON.parse(appels("PUT /users/management/update/luc@test.fr")[0][1].body)).toEqual({
      roles: ["Formateur"],
      is_active: false,
    });
    expect(groupes.addMember).toHaveBeenCalledWith("g2", "u2");
    expect(groupes.removeMember).toHaveBeenCalledWith("g1", "u2");
  });

  it("renvoie le lien d'activation d'une réinitialisation quand le mail est désactivé", async () => {
    repondre({
      "POST /users/management/send-password-reset/": () => ({
        success: true, data: { activation_path: "/sign-up?session_token=y" },
      }),
    });
    const { result } = await monter();

    let resultat;
    await act(async () => {
      resultat = await result.current.envoyerReinitialisation("luc@test.fr");
    });

    expect(resultat).toEqual({ ok: true, donnees: { activationPath: "/sign-up?session_token=y", message: undefined } });
  });

  it("retire l'utilisateur supprimé de la liste", async () => {
    repondre({ "DELETE /users/management/delete/luc@test.fr": () => ({ success: true, data: { success: true } }) });
    const { result } = await monter();

    await act(async () => {
      await result.current.supprimerUtilisateur("luc@test.fr");
    });

    expect(result.current.users).toEqual([ANNE]);
    expect(fauxInvalider).toHaveBeenCalled();
  });
});
