import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { valeurDatetimeLocaleVersChaineIso } from "@/lib/utils";
import SessionsManagement from "./SessionsManagement";

// La page passe par useAuthFetch, et par deux hooks React Query (groupes, modèles autorisés) remplacés ici
const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Admin"] as string[], organism_id: "org1" as string | undefined },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
// Références stables, comme celles de React Query : un nouveau tableau à chaque rendu relancerait les effets sans fin
const { groupesParOrganisme, preferences } = vi.hoisted(() => ({
  groupesParOrganisme: {
    org1: [{ id: "g-org1", name: "Groupe org1" }],
    org2: [{ id: "g-org2", name: "Groupe org2" }],
  } as Record<string, { id: string; name: string }[]>,
  preferences: { allowedModels: ["gpt-mini", "dalle"], isLoading: false },
}));
const AUCUN_GROUPE: { id: string; name: string }[] = [];
vi.mock("@/hooks/useGroups", () => ({
  useGroups: (organismId?: string) => ({ groups: (organismId && groupesParOrganisme[organismId]) || AUCUN_GROUPE }),
}));
vi.mock("@/hooks/useOrgPreferences", () => ({ useOrgPreferences: () => preferences }));

const jours = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString();
const SESSIONS = [
  { _id: "s1", session_name: "Python débutant", description: "Bases", formateur_name: "Anne Dupont",
    organization_id: "org1", group_id: "g-org1", start_time: jours(-1), end_time: jours(10), status: "En cours" },
  { _id: "s2", session_name: "Session d'un autre organisme", formateur_name: "Zoé", organization_id: "org2",
    group_id: "g-org2", start_time: jours(-1), end_time: jours(10), status: "En cours" },
];

type Appel = { method?: string; body?: string };

function repondre(ecritures: Record<string, (options: Appel) => unknown> = {}) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    const cle = `${options.method ?? "GET"} ${String(url).replace(/^.*?\/(sessions|models|organismes|users)/, "/$1")}`;
    for (const [motif, reponse] of Object.entries(ecritures)) {
      if (cle.startsWith(motif)) return reponse(options);
    }
    if (cle === "GET /sessions/all_session/") return { success: true, data: SESSIONS };
    if (cle === "GET /models/active") {
      return { success: true, data: [
        { model_id: "gpt-mini", display_name: "GPT mini" },
        { model_id: "dalle", display_name: "DALL·E" },
        { model_id: "interdit", display_name: "Modèle non autorisé" },
      ] };
    }
    if (cle === "GET /organismes/") return { success: true, data: [{ _id: "org1", nom: "Org 1" }, { _id: "org2", nom: "Org 2" }] };
    if (cle.startsWith("GET /users/management/formaturs")) {
      return { success: true, data: [{ id: "f1", prenom: "Anne", nom: "Dupont", email: "anne@test.fr" }] };
    }
    return { success: true, data: {} };
  });
}

// motif : « MÉTHODE /chemin » ; l'adresse de l'API devant le chemin est ignorée
function appels(motif: string) {
  const [methode, chemin] = motif.split(" ");
  return fauxFetch.mock.calls.filter(([url, options]) => (options?.method ?? "GET") === methode && String(url).includes(chemin));
}

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["Admin"];
  utilisateur.organism_id = "org1";
  vi.stubGlobal("alert", vi.fn());
  repondre();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Gestion des sessions : liste", () => {
  it("montre à un admin les seules sessions de son organisme", async () => {
    render(<SessionsManagement />);

    expect(await screen.findByText("Python débutant")).toBeInTheDocument();
    expect(screen.getByText("Gestion des Sessions (Votre Organisme)")).toBeInTheDocument();
    expect(screen.queryByText("Session d'un autre organisme")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Organisme:")).not.toBeInTheDocument();
  });

  it("laisse le SuperAdmin choisir l'organisme, et recharge ses formateurs", async () => {
    const user = userEvent.setup();
    utilisateur.roles = ["SuperAdmin"];
    utilisateur.organism_id = undefined;
    render(<SessionsManagement />);
    expect(await screen.findByText("Python débutant")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Organisme:"), "org2");

    expect(await screen.findByText("Session d'un autre organisme")).toBeInTheDocument();
    expect(screen.queryByText("Python débutant")).not.toBeInTheDocument();
    await vi.waitFor(() => expect(appels("GET organism_id=org2")).toHaveLength(1));
  });

  it("prévient quand les sessions ne se chargent pas", async () => {
    repondre({ "GET /sessions/all_session/": () => ({ success: false, error: "Erreur serveur" }) });

    render(<SessionsManagement />);

    expect(await screen.findByText("Échec du chargement des sessions")).toBeInTheDocument();
  });

  it("réserve la page aux administrateurs", () => {
    utilisateur.roles = ["Formateur"];

    render(<SessionsManagement />);

    expect(screen.getByText("Accès réservé aux Administrateurs")).toBeInTheDocument();
  });
});

describe("Gestion des sessions : création", () => {
  async function ouvrirEtRemplir(debut: string, fin: string) {
    const user = userEvent.setup();
    render(<SessionsManagement />);
    await screen.findByText("Python débutant");
    await user.click(screen.getByRole("button", { name: "+ Créer une Session" }));
    const panneau = await screen.findByRole("dialog");
    await user.type(within(panneau).getByLabelText("Nom de la Session *"), "Atelier IA");
    await vi.waitFor(() => expect(within(panneau).getAllByRole("option", { name: "Anne Dupont" })).toHaveLength(1));
    await user.selectOptions(within(panneau).getByLabelText("Formateur *"), "f1");
    await user.selectOptions(within(panneau).getByLabelText("Groupe *"), "g-org1");
    fireEvent.change(within(panneau).getByLabelText("Date et heure de début *"), { target: { value: debut } });
    fireEvent.change(within(panneau).getByLabelText("Date et heure de fin *"), { target: { value: fin } });
    return { user, panneau };
  }

  it("ne propose que les modèles autorisés et envoie la session complète", async () => {
    const { user, panneau } = await ouvrirEtRemplir("2026-12-20T09:00", "2026-12-20T17:00");
    expect(within(panneau).queryByText("Modèle non autorisé")).not.toBeInTheDocument();

    await user.click(within(panneau).getByLabelText("GPT mini"));
    await user.click(within(panneau).getByRole("button", { name: /Créer/ }));

    await vi.waitFor(() => expect(appels("POST /sessions/create_session")).toHaveLength(1));
    expect(JSON.parse(appels("POST /sessions/create_session")[0][1].body)).toEqual({
      session_name: "Atelier IA",
      formateur_id: "f1",
      group_id: "g-org1",
      organization_id: "org1",
      start_time: valeurDatetimeLocaleVersChaineIso("2026-12-20T09:00"),
      end_time: valeurDatetimeLocaleVersChaineIso("2026-12-20T17:00"),
      model_allocation: ["gpt-mini"],
    });
    expect(alert).toHaveBeenCalledWith("Session créée avec succès");
    expect(appels("GET /sessions/all_session/").length).toBeGreaterThanOrEqual(2);
  });

  it("refuse une fin avant le début, sans appeler le serveur", async () => {
    const { user, panneau } = await ouvrirEtRemplir("2026-12-20T17:00", "2026-12-20T09:00");

    await user.click(within(panneau).getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText("La date de fin doit être après la date de début")).toBeInTheDocument();
    expect(appels("POST /sessions/create_session")).toHaveLength(0);
  });

  it("affiche le refus du serveur", async () => {
    repondre({ "POST /sessions/create_session": () => ({ success: false, error: "Ce formateur n'appartient pas à l'organisme" }) });
    const { user, panneau } = await ouvrirEtRemplir("2026-12-20T09:00", "2026-12-20T17:00");

    await user.click(within(panneau).getByRole("button", { name: /Créer/ }));

    expect(await screen.findByText("Ce formateur n'appartient pas à l'organisme")).toBeInTheDocument();
    expect(alert).not.toHaveBeenCalled();
  });
});

describe("Gestion des sessions : modification et suppression", () => {
  it("envoie la description, les dates et le statut modifiés", async () => {
    const user = userEvent.setup();
    render(<SessionsManagement />);

    await user.click(await screen.findByRole("button", { name: "Modifier" }));
    const panneau = await screen.findByRole("dialog");
    await user.selectOptions(within(panneau).getByLabelText("Statut"), "Terminé");
    await user.click(within(panneau).getByRole("button", { name: "Mettre à jour la Session" }));

    await vi.waitFor(() => expect(appels("PUT /sessions/update/s1")).toHaveLength(1));
    expect(JSON.parse(appels("PUT /sessions/update/s1")[0][1].body)).toMatchObject({ description: "Bases", status: "Terminé" });
    expect(alert).toHaveBeenCalledWith("Session mise à jour");
  });

  it("refuse de remettre « En cours » une session dont la fin est passée", async () => {
    const user = userEvent.setup();
    render(<SessionsManagement />);

    await user.click(await screen.findByRole("button", { name: "Modifier" }));
    const panneau = await screen.findByRole("dialog");
    fireEvent.change(within(panneau).getByLabelText("Date et heure de début *"), { target: { value: "2026-01-05T09:00" } });
    fireEvent.change(within(panneau).getByLabelText("Date et heure de fin *"), { target: { value: "2026-01-05T17:00" } });
    await user.click(within(panneau).getByRole("button", { name: "Mettre à jour la Session" }));

    expect(await screen.findByText(/Impossible de remettre "En cours" une session dont la date de fin est déjà passée/)).toBeInTheDocument();
    expect(appels("PUT /sessions/update/s1")).toHaveLength(0);
  });

  it("ne supprime qu'après confirmation", async () => {
    const user = userEvent.setup();
    const confirmer = vi.fn(() => false);
    vi.stubGlobal("confirm", confirmer);
    render(<SessionsManagement />);
    const bouton = await screen.findByRole("button", { name: "Supprimer" });

    await user.click(bouton);
    expect(appels("DELETE /sessions/delete/s1")).toHaveLength(0);

    confirmer.mockReturnValue(true);
    await user.click(bouton);
    await vi.waitFor(() => expect(appels("DELETE /sessions/delete/s1")).toHaveLength(1));
    expect(alert).toHaveBeenCalledWith("Session supprimée");
  });
});
