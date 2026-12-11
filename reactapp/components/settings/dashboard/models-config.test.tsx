import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ModelsConfig from "./models-config";

const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["SuperAdmin"] as string[], email: "super@test.fr" },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));

const MODELES = [
  { model_id: "gpt-4o", display_name: "GPT-4o", type: "text", provider: "openai", is_active: true },
  { model_id: "dalle", display_name: "DALL-E 3", type: "image", provider: "openai", is_active: true },
  {
    model_id: "veo", display_name: "Veo", type: "video", provider: "google", is_active: false,
    disabled_reason: "Trop coûteux", disabled_by: "ancien@test.fr", disabled_at: "2026-11-02T10:00:00Z",
  },
];

type Appel = { method?: string; body?: string };

function repondre(modeles: unknown = MODELES, bascule: (options: Appel) => unknown = () => ({ success: true, data: {} })) {
  fauxFetch.mockImplementation(async (_url: string, options: Appel = {}) => {
    if (options.method === "POST") return bascule(options);
    return { success: true, data: modeles };
  });
}

function bascules() {
  return fauxFetch.mock.calls
    .filter(([url, options]) => options?.method === "POST" && String(url).endsWith("/admin/models-config/toggle"))
    .map(([, options]) => JSON.parse(options.body));
}

// Boîte d'un modèle, repérée par son nom
function boite(nom: string) {
  return screen.getByText(nom).closest(".justify-between") as HTMLElement;
}

function titreSection(debut: string) {
  return screen.getByRole("heading", { name: new RegExp(`^${debut}`) });
}

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["SuperAdmin"];
  repondre();
});

describe("Configuration des modèles : affichage", () => {
  it("n'affiche rien et n'appelle pas l'API pour un autre rôle que SuperAdmin", () => {
    utilisateur.roles = ["Admin"];
    const { container } = render(<ModelsConfig />);

    expect(container).toBeEmptyDOMElement();
    expect(fauxFetch).not.toHaveBeenCalled();
  });

  it("sépare les modèles actifs et désactivés, avec le motif et l'auteur de la désactivation", async () => {
    render(<ModelsConfig />);

    expect(await screen.findByRole("heading", { name: "Modèles IA actifs (2)" })).toBeInTheDocument();
    expect(titreSection("Modèles IA désactivés")).toHaveTextContent("(1)");
    expect(within(boite("Veo")).getByText("Trop coûteux")).toBeInTheDocument();
    expect(within(boite("Veo")).getByText(/Désactivé par ancien@test.fr/)).toBeInTheDocument();
    expect(within(boite("GPT-4o")).getByRole("button", { name: "Désactiver" })).toBeInTheDocument();
  });

  it("signale l'échec du chargement", async () => {
    fauxFetch.mockResolvedValue({ success: false, error: "Accès refusé" });
    render(<ModelsConfig />);

    expect(await screen.findByText("Accès refusé")).toBeInTheDocument();
    expect(screen.getByText("Aucun modèle IA actif")).toBeInTheDocument();
  });
});

describe("Configuration des modèles : désactivation", () => {
  it("exige un motif, l'envoie, puis range le modèle parmi les désactivés", async () => {
    const user = userEvent.setup();
    render(<ModelsConfig />);
    await screen.findByText("GPT-4o");

    await user.click(within(boite("GPT-4o")).getByRole("button", { name: "Désactiver" }));
    const confirmer = screen.getByRole("button", { name: "Confirmer la désactivation" });
    expect(confirmer).toBeDisabled();

    const motif = screen.getByPlaceholderText(/EdenAI ne prend plus en charge/);
    await user.type(motif, "   ");
    expect(confirmer).toBeDisabled();

    await user.clear(motif);
    await user.type(motif, "Retiré par EdenAI");
    expect(screen.getByText("17 caractères")).toBeInTheDocument();
    await user.click(confirmer);

    expect(bascules()).toEqual([{ model_id: "gpt-4o", is_active: false, disabled_reason: "Retiré par EdenAI" }]);
    expect(await screen.findByText("Modèle IA désactivé avec succès")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Désactiver le modèle IA" })).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Modèles IA actifs (1)" })).toBeInTheDocument();
    expect(within(boite("GPT-4o")).getByText("Retiré par EdenAI")).toBeInTheDocument();
    expect(within(boite("GPT-4o")).getByText(/Désactivé par super@test.fr/)).toBeInTheDocument();
  });

  it("« Annuler » ferme la fenêtre sans rien envoyer", async () => {
    const user = userEvent.setup();
    render(<ModelsConfig />);
    await screen.findByText("GPT-4o");

    await user.click(within(boite("GPT-4o")).getByRole("button", { name: "Désactiver" }));
    await user.type(screen.getByPlaceholderText(/EdenAI ne prend plus en charge/), "Erreur de clic");
    await user.click(screen.getByRole("button", { name: "Annuler" }));

    expect(screen.queryByRole("heading", { name: "Désactiver le modèle IA" })).not.toBeInTheDocument();
    expect(bascules()).toHaveLength(0);
    expect(screen.getByRole("heading", { name: "Modèles IA actifs (2)" })).toBeInTheDocument();
  });

  it("garde la fenêtre ouverte avec le motif et le modèle actif si le serveur refuse", async () => {
    repondre(MODELES, () => ({ success: false, error: "Modèle utilisé par une session en cours" }));
    const user = userEvent.setup();
    render(<ModelsConfig />);
    await screen.findByText("GPT-4o");

    await user.click(within(boite("GPT-4o")).getByRole("button", { name: "Désactiver" }));
    await user.type(screen.getByPlaceholderText(/EdenAI ne prend plus en charge/), "Retiré par EdenAI");
    await user.click(screen.getByRole("button", { name: "Confirmer la désactivation" }));

    expect(await screen.findByText("Modèle utilisé par une session en cours")).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/EdenAI ne prend plus en charge/)).toHaveValue("Retiré par EdenAI");
    expect(screen.getByRole("button", { name: "Confirmer la désactivation" })).toBeEnabled();
    expect(screen.getByRole("heading", { name: "Modèles IA actifs (2)" })).toBeInTheDocument();
  });
});

describe("Configuration des modèles : réactivation", () => {
  it("réactive directement, sans motif, et range le modèle parmi les actifs", async () => {
    const user = userEvent.setup();
    render(<ModelsConfig />);
    await screen.findByText("Veo");

    await user.click(within(boite("Veo")).getByRole("button", { name: "Réactiver" }));

    expect(bascules()).toEqual([{ model_id: "veo", is_active: true, disabled_reason: "" }]);
    expect(await screen.findByText("Modèle IA activé avec succès")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Modèles IA actifs (3)" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /^Modèles IA désactivés/ })).not.toBeInTheDocument();
    expect(screen.queryByText("Trop coûteux")).not.toBeInTheDocument();
  });
});
