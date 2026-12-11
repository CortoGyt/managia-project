import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ModelAllocationSettings from "./model-allocation";

// La page passe par useAuthFetch et invalide le cache react-query après l'enregistrement
const { fauxFetch, invalider, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  invalider: vi.fn(),
  utilisateur: { roles: ["Admin"] as string[], organism_id: "org1" as string | undefined },
}));
const clientRequetes = { invalidateQueries: invalider };
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
vi.mock("react-query", () => ({ useQueryClient: () => clientRequetes }));

const MODELES = [
  { model_id: "gpt-4o", display_name: "GPT-4o", type: "text", provider: "openai" },
  { model_id: "mistral", display_name: "Mistral Large", type: "text", provider: "mistral" },
  { model_id: "dalle", display_name: "DALL-E 3", type: "image", provider: "openai" },
  { model_id: "veo", display_name: "Veo", type: "video", provider: "google" },
];

const ORGANISMES = [
  { _id: "org1", nom: "Formation Plus", ville: "Lyon" },
  { _id: "org2", nom: "Campus Nord", ville: "Lille" },
];

type Appel = { method?: string; body?: string };

function repondre(remplacements: Record<string, (options: Appel) => unknown> = {}) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    const chemin = new URL(String(url), "http://test").pathname.replace(/^.*?(\/(models|organismes))/, "$1");
    const cle = `${options.method ?? "GET"} ${chemin}`;
    if (remplacements[cle]) return remplacements[cle](options);
    if (cle === "GET /models/active") return { success: true, data: MODELES };
    if (cle === "GET /organismes/") return { success: true, data: ORGANISMES };
    if (cle === "GET /organismes/org1/preferences") return { success: true, data: { organism_id: "org1", allowed_models: ["gpt-4o", "dalle"] } };
    if (cle === "GET /organismes/org2/preferences") return { success: true, data: { organism_id: "org2", allowed_models: ["mistral"] } };
    if (cle.startsWith("PUT /organismes/")) return { success: true, data: JSON.parse(options.body ?? "{}") };
    return { success: true, data: {} };
  });
}

function appels(methode: string, fin: string) {
  return fauxFetch.mock.calls.filter(([url, options]) => (options?.method ?? "GET") === methode && String(url).endsWith(fin));
}

function corpsDuDernierPut() {
  const puts = appels("PUT", "/preferences");
  return JSON.parse(puts[puts.length - 1][1].body);
}

beforeEach(() => {
  fauxFetch.mockReset();
  invalider.mockReset();
  utilisateur.roles = ["Admin"];
  utilisateur.organism_id = "org1";
  repondre();
});

describe("Allocation des modèles : administrateur d'organisme", () => {
  it("coche les modèles déjà autorisés et compte la sélection par onglet", async () => {
    render(<ModelAllocationSettings />);

    await waitFor(() => expect(screen.getByLabelText(/GPT-4o/)).toBeChecked());
    expect(screen.getByLabelText(/Mistral Large/)).not.toBeChecked();
    expect(screen.getByRole("button", { name: /^Modèles texte/ })).toHaveTextContent("1 / 2");
    expect(screen.getByRole("button", { name: /^Modèles image/ })).toHaveTextContent("1 / 1");
    expect(screen.getByRole("button", { name: /^Modèles vidéo/ })).toHaveTextContent("0 / 1");
    expect(appels("GET", "/organismes/")).toHaveLength(0);
  });

  it("n'affiche que les modèles de l'onglet choisi", async () => {
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);
    await screen.findByLabelText(/GPT-4o/);

    await user.click(screen.getByRole("button", { name: /^Modèles image/ }));

    expect(screen.getByLabelText(/DALL-E 3/)).toBeChecked();
    expect(screen.queryByLabelText(/GPT-4o/)).not.toBeInTheDocument();
  });

  it("enregistre les modèles cochés de tous les onglets et rafraîchit le cache", async () => {
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);

    await user.click(await screen.findByLabelText(/Mistral Large/));
    await user.click(screen.getByRole("button", { name: /Enregistrer les préférences/ }));

    expect(await screen.findByText("Allocations de modèles IA enregistrées avec succès.")).toBeInTheDocument();
    expect(appels("PUT", "/organismes/org1/preferences")).toHaveLength(1);
    expect(corpsDuDernierPut().allowed_models.sort()).toEqual(["dalle", "gpt-4o", "mistral"]);
    expect(invalider).toHaveBeenCalledWith(["org-preferences", "org1"]);
  });

  it("« Effacer la sélection » ne vide que l'onglet courant", async () => {
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);
    await screen.findByLabelText(/GPT-4o/);

    await user.click(screen.getByRole("button", { name: "Effacer la sélection" }));
    expect(screen.getByLabelText(/GPT-4o/)).not.toBeChecked();

    await user.click(screen.getByRole("button", { name: /Enregistrer les préférences/ }));
    await screen.findByText("Allocations de modèles IA enregistrées avec succès.");
    expect(corpsDuDernierPut().allowed_models).toEqual(["dalle"]);
  });

  it("affiche l'erreur renvoyée par l'API si l'enregistrement échoue", async () => {
    repondre({ "PUT /organismes/org1/preferences": () => ({ success: false, error: "Modèle inconnu" }) });
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);

    await user.click(await screen.findByRole("button", { name: /Enregistrer les préférences/ }));

    expect(await screen.findByText("Modèle inconnu")).toBeInTheDocument();
    expect(invalider).not.toHaveBeenCalled();
  });

  it("signale un échec du chargement des modèles", async () => {
    repondre({ "GET /models/active": () => ({ success: false, error: "Service indisponible" }) });
    render(<ModelAllocationSettings />);

    expect(await screen.findByText("Service indisponible")).toBeInTheDocument();
    expect(screen.getByText("Aucun modèle texte disponible")).toBeInTheDocument();
  });

  it("bloque la page si l'utilisateur n'a pas d'organisme", async () => {
    utilisateur.organism_id = undefined;
    render(<ModelAllocationSettings />);

    expect(await screen.findByText("Identifiant de l'organisme introuvable")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();
  });

  it("le bandeau d'avertissement EdenAI peut être fermé", async () => {
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);

    expect(await screen.findByText("Mises à jour des modèles EdenAI")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "✕" }));
    expect(screen.queryByText("Mises à jour des modèles EdenAI")).not.toBeInTheDocument();
  });
});

describe("Allocation des modèles : SuperAdmin", () => {
  it("sans organisme, demande d'en choisir un avant d'enregistrer", async () => {
    utilisateur.roles = ["SuperAdmin"];
    utilisateur.organism_id = undefined;
    render(<ModelAllocationSettings />);

    expect(await screen.findByText("Sélectionnez un organisme")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sélectionnez d'abord un organisme/ })).toBeDisabled();
    expect(screen.getByLabelText(/GPT-4o/)).not.toBeChecked();
    expect(appels("GET", "/preferences")).toHaveLength(0);
  });

  it("charge les préférences de l'organisme choisi dans la liste et enregistre pour lui", async () => {
    utilisateur.roles = ["SuperAdmin"];
    utilisateur.organism_id = undefined;
    const user = userEvent.setup();
    render(<ModelAllocationSettings />);

    await user.click(await screen.findByRole("button", { name: "Sélectionner un organisme" }));
    await user.type(screen.getByPlaceholderText("Rechercher un organisme..."), "campus");
    expect(screen.queryByText("Formation Plus")).not.toBeInTheDocument();
    await user.click(screen.getByText("Campus Nord"));

    await waitFor(() => expect(screen.getByLabelText(/Mistral Large/)).toBeChecked());
    expect(screen.getByLabelText(/GPT-4o/)).not.toBeChecked();

    await user.click(screen.getByRole("button", { name: /Enregistrer les préférences/ }));
    await screen.findByText("Allocations de modèles IA enregistrées avec succès.");
    expect(appels("PUT", "/organismes/org2/preferences")).toHaveLength(1);
    expect(corpsDuDernierPut().allowed_models).toEqual(["mistral"]);
  });
});
