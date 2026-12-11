import React from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ConversationPage from "./page";
import type { Message } from "@/types";

const { fauxFetch, utilisateur, contexteSession, historique } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Formé"] as string[] },
  contexteSession: { availableModels: { text: [] as unknown[] }, hasFetched: true },
  historique: { fn: vi.fn() },
}));

vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur, fetchUserData: vi.fn() }) }));
vi.mock("@/components/providers/AvailableModelsContext", () => ({ useAvailableModels: () => contexteSession }));
vi.mock("@/src/hooks/fetchModelHistory", () => ({ default: historique.fn }));
vi.mock("@/src/hocs/withauth", () => ({ default: (Composant: React.ComponentType) => Composant }));
vi.mock("@/components/navbar/navbar", () => ({ default: () => null }));

// Les formulaires et l'affichage des échanges ont leur propre logique : ici, des doublures
// qui exposent seulement ce que la page leur passe et les rappels qu'elle reçoit.
vi.mock("@/components/prompt/PromptForm", () => ({
  default: ({ availableModels, selectedModel, onModelChange, onMessageReceived }: {
    availableModels: { model_id: string; display_name: string }[];
    selectedModel: string | null;
    onModelChange: (m: string | null) => void;
    onMessageReceived: (question: Message, reponse: Message) => void;
  }) => (
    <div>
      <select aria-label="Modèle" value={selectedModel ?? ""} onChange={(e) => onModelChange(e.target.value || null)}>
        <option value="">Choisir un modèle</option>
        {availableModels.map((m) => <option key={m.model_id} value={m.model_id}>{m.display_name}</option>)}
      </select>
      <button onClick={() => onMessageReceived(
        { id: "q9", role: "user", content: "Nouvelle question" },
        { role: "bot", content: "Nouvelle réponse" },
      )}>Envoyer</button>
    </div>
  ),
}));
vi.mock("@/components/prompt/FormatedPrompts", () => ({
  default: ({ messages, onSupprimer }: { messages: Message[]; onSupprimer: (id: string) => void }) => (
    <ul aria-label="Échanges">
      {messages.map((m, i) => (
        <li key={i}>
          {m.content}
          {m.id && <button onClick={() => onSupprimer(m.id as string)}>Supprimer {m.content}</button>}
        </li>
      ))}
    </ul>
  ),
}));
vi.mock("@/components/prompt/ComparisonForm", () => ({
  default: ({ onComparisonReceived }: { onComparisonReceived: (q: Message, d: unknown) => void }) => (
    <button onClick={() => onComparisonReceived(
      { role: "user", content: "Nouvelle comparaison" },
      { id: "c9", responses: [{ model_id: "gpt-4o", generated_response: "A" }] },
    )}>Comparer</button>
  ),
}));
vi.mock("@/components/prompt/ComparisonDisplay", () => ({
  default: ({ entry, onSupprimer }: { entry: { id: string; userPrompt: string }; onSupprimer: (id: string) => void }) => (
    <div>
      {entry.userPrompt}
      <button onClick={() => onSupprimer(entry.id)}>Supprimer {entry.userPrompt}</button>
    </div>
  ),
}));

const MODELES = [
  { model_id: "gpt-4o", display_name: "GPT-4o", type: "text" },
  { model_id: "mistral", display_name: "Mistral Large", type: "text" },
];

const HISTORIQUE: Message[] = [
  { id: "q1", role: "user", content: "Question 1" },
  { role: "bot", content: "Réponse 1" },
  { id: "q2", role: "user", content: "Question 2" },
  { role: "bot", content: "Réponse 2" },
];

const COMPARAISONS = [
  { id: "c1", user_prompt: "Comparaison 1", responses: [] },
  { id: "c2", user_prompt: "Comparaison 2", responses: [] },
];

type Appel = { method?: string };

function repondre(suppression: () => unknown = () => ({ success: true, data: null })) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    if (String(url).endsWith("/models/active/text")) return { success: true, data: MODELES };
    if (String(url).includes("/prompts/list_comparisons_page")) return { success: true, data: COMPARAISONS };
    if (options.method === "DELETE") return suppression();
    return { success: true, data: [] };
  });
}

// Le hook d'historique ne renvoie les échanges qu'une fois un modèle choisi
function historiqueSelonModele(messages: Message[] = HISTORIQUE, erreur: string | null = null) {
  historique.fn.mockImplementation((_user: unknown, _doitCharger: boolean, modele: string | null) => ({
    messages: modele ? messages : [],
    loading: false,
    error: erreur,
  }));
}

function appels(methode: string, motif: RegExp) {
  return fauxFetch.mock.calls.filter(([url, options]) => (options?.method ?? "GET") === methode && motif.test(String(url)));
}

const echanges = () => within(screen.getByRole("list", { name: "Échanges" })).getAllByRole("listitem").map((li) => li.firstChild?.textContent);

let confirmer: ReturnType<typeof vi.spyOn>;
let alerter: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  fauxFetch.mockReset();
  historique.fn.mockReset();
  utilisateur.roles = ["Formé"];
  contexteSession.availableModels = { text: MODELES };
  contexteSession.hasFetched = true;
  confirmer = vi.spyOn(window, "confirm").mockReturnValue(true);
  alerter = vi.spyOn(window, "alert").mockImplementation(() => {});
  historiqueSelonModele();
  repondre();
});

afterEach(() => {
  confirmer.mockRestore();
  alerter.mockRestore();
});

async function choisirModele(user: ReturnType<typeof userEvent.setup>, modele = "gpt-4o") {
  await user.selectOptions(await screen.findByLabelText("Modèle"), modele);
  await screen.findByRole("list", { name: "Échanges" });
}

describe("Conversation : modèles et historique", () => {
  it("demande de choisir un modèle, puis affiche l'historique de ce modèle", async () => {
    const user = userEvent.setup();
    render(<ConversationPage />);

    expect(await screen.findByText("Veuillez sélectionner un modèle pour commencer")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();

    await choisirModele(user);

    expect(echanges()).toEqual(["Question 1", "Réponse 1", "Question 2", "Réponse 2"]);
    expect(historique.fn).toHaveBeenLastCalledWith(utilisateur, expect.any(Boolean), "gpt-4o");
  });

  it("charge pour l'admin tous les modèles de texte actifs", async () => {
    utilisateur.roles = ["Admin"];
    contexteSession.availableModels = { text: [] };
    render(<ConversationPage />);

    expect(await screen.findByRole("option", { name: "Mistral Large" })).toBeInTheDocument();
    expect(appels("GET", /\/models\/active\/text$/)).toHaveLength(1);
  });

  it("désactive la page quand aucun modèle n'est disponible", async () => {
    contexteSession.availableModels = { text: [] };
    render(<ConversationPage />);

    expect(await screen.findByText("Génération de texte désactivée")).toBeInTheDocument();
    expect(screen.queryByLabelText("Modèle")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Comparer les modèles" })).not.toBeInTheDocument();
  });

  it("affiche l'erreur de chargement de l'historique", async () => {
    historiqueSelonModele([], "Historique indisponible");
    render(<ConversationPage />);

    expect(await screen.findByText("Erreur : Historique indisponible")).toBeInTheDocument();
  });
});

describe("Conversation : échanges", () => {
  it("ajoute la question et la réponse reçues à la suite de l'historique", async () => {
    const user = userEvent.setup();
    render(<ConversationPage />);
    await choisirModele(user);

    await user.click(screen.getByRole("button", { name: "Envoyer" }));

    expect(echanges()).toEqual(["Question 1", "Réponse 1", "Question 2", "Réponse 2", "Nouvelle question", "Nouvelle réponse"]);
  });

  it("supprime une question et sa réponse après confirmation, et rien sans confirmation", async () => {
    const user = userEvent.setup();
    render(<ConversationPage />);
    await choisirModele(user);

    confirmer.mockReturnValueOnce(false);
    await user.click(screen.getByRole("button", { name: "Supprimer Question 1" }));
    expect(appels("DELETE", /./)).toHaveLength(0);
    expect(echanges()).toHaveLength(4);

    await user.click(screen.getByRole("button", { name: "Supprimer Question 1" }));

    expect(appels("DELETE", /\/prompts\/delete\/q1$/)).toHaveLength(1);
    await waitFor(() => expect(echanges()).toEqual(["Question 2", "Réponse 2"]));
  });

  it("garde l'échange et prévient si le serveur refuse la suppression", async () => {
    repondre(() => ({ success: false, error: "Introuvable" }));
    const user = userEvent.setup();
    render(<ConversationPage />);
    await choisirModele(user);

    await user.click(screen.getByRole("button", { name: "Supprimer Question 2" }));

    await waitFor(() => expect(alerter).toHaveBeenCalledWith("Erreur : Introuvable"));
    expect(echanges()).toHaveLength(4);
  });
});

describe("Conversation : mode comparaison", () => {
  it("charge l'historique des comparaisons une seule fois, ajoute et supprime des comparaisons", async () => {
    const user = userEvent.setup();
    render(<ConversationPage />);

    await user.click(await screen.findByRole("button", { name: "Comparer les modèles" }));
    expect(await screen.findByText("Comparaison 1")).toBeInTheDocument();
    expect(appels("GET", /\/prompts\/list_comparisons_page\?page=conversation$/)).toHaveLength(1);

    await user.click(screen.getByRole("button", { name: "Comparer" }));
    expect(screen.getByText("Nouvelle comparaison")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Supprimer Comparaison 1" }));
    expect(appels("DELETE", /\/prompts\/delete\/c1$/)).toHaveLength(1);
    await waitFor(() => expect(screen.queryByText("Comparaison 1")).not.toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: "Mode normal" }));
    await user.click(screen.getByRole("button", { name: "Comparer les modèles" }));
    expect(screen.getByText("Nouvelle comparaison")).toBeInTheDocument();
    expect(appels("GET", /\/prompts\/list_comparisons_page/)).toHaveLength(1);
  });
});
