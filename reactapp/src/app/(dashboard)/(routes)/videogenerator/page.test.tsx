import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import VideoGeneratorPage from "./page";

const { fauxFetch, utilisateur, contexteSession, preferences } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Formé"] as string[], organism_id: "org1" as string | undefined },
  contexteSession: { availableModels: { video: [] as unknown[] }, hasFetched: true },
  preferences: { allowedModels: [] as string[] },
}));

vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
vi.mock("@/components/providers/AvailableModelsContext", () => ({ useAvailableModels: () => contexteSession }));
vi.mock("@/hooks/useOrgPreferences", () => ({ useOrgPreferences: () => preferences }));
// La page est testée seule : pas de contrôle de session, pas de barre de navigation
vi.mock("@/src/hocs/withauth", () => ({ default: (Composant: React.ComponentType) => Composant }));
vi.mock("@/components/navbar/navbar", () => ({ default: () => null }));
vi.mock("@/components/video/fetchvideo", () => ({
  default: ({ refreshKey }: { refreshKey: number }) => <p>Galerie (rafraîchissement {refreshKey})</p>,
}));
// Les listes Radix ne s'ouvrent pas dans jsdom : on les remplace par de vraies listes <select>
vi.mock("@/components/ui/select", () => ({
  Select: ({ value, onValueChange, disabled, children }: {
    value?: string; onValueChange?: (v: string) => void; disabled?: boolean; children: React.ReactNode;
  }) => (
    <select aria-label="Modèle" value={value} disabled={disabled} onChange={(e) => onValueChange?.(e.target.value)}>
      {children}
    </select>
  ),
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, children }: { value: string; children: React.ReactNode }) => <option value={value}>{children}</option>,
}));

const MODELES = [
  { model_id: "veo", display_name: "Veo", type: "video" },
  { model_id: "kling", display_name: "Kling", type: "video" },
];

type Appel = { method?: string; body?: string; headers?: Record<string, string> };

function repondre(generation: (options: Appel) => unknown = () => ({ success: true, data: { video_url: "https://vid/1.mp4" }, headers: {} })) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    if (String(url).endsWith("/models/active/video")) return { success: true, data: MODELES };
    if (options.method === "POST") return generation(options);
    return { success: true, data: {} };
  });
}

function generations() {
  return fauxFetch.mock.calls.filter(([url, options]) => options?.method === "POST" && String(url).endsWith("/videos/generate-video/"));
}

const champ = () => screen.getByPlaceholderText("Décrivez votre vidéo...");

let journalErreurs: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["Formé"];
  utilisateur.organism_id = "org1";
  contexteSession.availableModels = { video: MODELES };
  contexteSession.hasFetched = true;
  preferences.allowedModels = [];
  journalErreurs = vi.spyOn(console, "error").mockImplementation(() => {});
  repondre();
});

afterEach(() => {
  journalErreurs.mockRestore();
});

describe("Générateur de vidéos : modèles proposés", () => {
  it("propose au formé les modèles de sa session, et sélectionne le premier", async () => {
    render(<VideoGeneratorPage />);

    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("veo"));
    expect(screen.getByText("Galerie (rafraîchissement 0)")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();
  });

  it("limite les modèles de session à ceux autorisés pour l'organisme", async () => {
    preferences.allowedModels = ["kling"];
    render(<VideoGeneratorPage />);

    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("kling"));
    expect(screen.queryByRole("option", { name: "Veo" })).not.toBeInTheDocument();
  });

  it("charge pour l'admin les modèles actifs, filtrés par les préférences de l'organisme", async () => {
    utilisateur.roles = ["Admin"];
    preferences.allowedModels = ["kling"];
    render(<VideoGeneratorPage />);

    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("kling"));
    expect(fauxFetch.mock.calls[0][0]).toMatch(/\/models\/active\/video$/);
    expect(screen.getAllByRole("option")).toHaveLength(1);
  });

  it("montre tous les modèles actifs au SuperAdmin", async () => {
    utilisateur.roles = ["SuperAdmin"];
    preferences.allowedModels = ["kling"];
    render(<VideoGeneratorPage />);

    await waitFor(() => expect(screen.getAllByRole("option")).toHaveLength(2));
  });

  it("désactive la génération quand aucun modèle n'est disponible", async () => {
    contexteSession.availableModels = { video: [] };
    render(<VideoGeneratorPage />);

    expect(await screen.findByText("Génération de vidéo désactivée")).toBeInTheDocument();
    expect(screen.getByText("Service indisponible - Aucun modèle actif")).toBeInTheDocument();
    expect(screen.getByLabelText("Modèle")).toBeDisabled();
    expect(screen.queryByText(/Galerie/)).not.toBeInTheDocument();
  });
});

describe("Générateur de vidéos : génération", () => {
  it("envoie la description et le modèle choisi, avec l'organisme en en-tête, puis rafraîchit la galerie", async () => {
    const user = userEvent.setup();
    render(<VideoGeneratorPage />);
    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("veo"));

    await user.selectOptions(screen.getByLabelText("Modèle"), "kling");
    await user.type(champ(), "Un phare sous l'orage{Enter}");

    await waitFor(() => expect(generations()).toHaveLength(1));
    const [, options] = generations()[0];
    expect(JSON.parse(options.body)).toEqual({ prompt: "Un phare sous l'orage", model_id: "kling" });
    expect(options.headers["X-Organism-ID"]).toBe("org1");
    expect(await screen.findByText("Vidéo générée avec succès !")).toBeInTheDocument();
    await waitFor(() => expect(champ()).toHaveValue(""));
    expect(await screen.findByText("Galerie (rafraîchissement 1)", {}, { timeout: 2000 })).toBeInTheDocument();
  });

  it("affiche l'alerte de budget renvoyée dans les en-têtes", async () => {
    repondre(() => ({
      success: true,
      data: { video_url: "https://vid/1.mp4" },
      headers: { "x-budget-warning": "true", "x-budget-remaining": "1.20" },
    }));
    const user = userEvent.setup();
    render(<VideoGeneratorPage />);
    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("veo"));

    expect(screen.getByRole("button", { name: "Générer" })).toBeDisabled();
    await user.type(champ(), "Un phare");
    await user.click(screen.getByRole("button", { name: "Générer" }));

    expect(await screen.findByText("Attention : il vous reste €1.20 de budget ce mois-ci.")).toBeInTheDocument();
  });

  it("affiche le refus du serveur et garde la description saisie", async () => {
    repondre(() => ({ success: false, error: "Budget mensuel atteint" }));
    const user = userEvent.setup();
    render(<VideoGeneratorPage />);
    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("veo"));

    await user.type(champ(), "Un phare{Enter}");

    expect(await screen.findByText("Budget mensuel atteint")).toBeInTheDocument();
    expect(champ()).toHaveValue("Un phare");
    expect(screen.getByText("Galerie (rafraîchissement 0)")).toBeInTheDocument();
  });

  it("accepte un identifiant public à la place de l'adresse de la vidéo", async () => {
    repondre(() => ({ success: true, data: { public_id: "videos/abc" }, headers: {} }));
    const user = userEvent.setup();
    render(<VideoGeneratorPage />);
    await waitFor(() => expect(screen.getByLabelText("Modèle")).toHaveValue("veo"));

    await user.type(champ(), "Un phare{Enter}");

    expect(await screen.findByText("Vidéo générée avec succès !")).toBeInTheDocument();
  });

  it("prévient l'admin quand la liste des modèles ne se charge pas", async () => {
    utilisateur.roles = ["Admin"];
    fauxFetch.mockResolvedValue({ success: false, error: "Erreur" });
    const alerte = vi.spyOn(window, "alert").mockImplementation(() => {});
    render(<VideoGeneratorPage />);

    await waitFor(() => expect(alerte).toHaveBeenCalledWith("Impossible de charger la liste des modèles vidéo."));
    expect(screen.getByText("Génération de vidéo désactivée")).toBeInTheDocument();
    alerte.mockRestore();
  });
});
