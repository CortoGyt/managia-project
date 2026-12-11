import React from "react";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import ComparisonForm from "./ComparisonForm";

const { fauxFetch, utilisateur, contexteSession } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Formé"] as string[], organism_id: "org1" as string | undefined },
  contexteSession: { availableModels: { text: [] as unknown[] }, hasFetched: true },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
vi.mock("@/components/providers/AvailableModelsContext", () => ({ useAvailableModels: () => contexteSession }));
// Les listes Radix ne s'ouvrent pas dans jsdom : on les remplace par de vraies listes <select>
vi.mock("@/components/ui/select", () => ({
  Select: ({ value, onValueChange, disabled, children }: {
    value?: string; onValueChange?: (v: string) => void; disabled?: boolean; children: React.ReactNode;
  }) => (
    <select value={value ?? ""} disabled={disabled} onChange={(e) => onValueChange?.(e.target.value)}>
      <option value="">Sélectionner un modèle IA</option>
      {children}
    </select>
  ),
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, disabled, children }: { value: string; disabled?: boolean; children: React.ReactNode }) => (
    <option value={value} disabled={disabled}>{children}</option>
  ),
}));

const MODELES = [
  { model_id: "gpt-4o", display_name: "GPT-4o", type: "text" },
  { model_id: "mistral", display_name: "Mistral Large", type: "text" },
  { model_id: "claude", display_name: "Claude", type: "text" },
];

const COMPARAISON = {
  id: "c1",
  responses: [
    { model_id: "gpt-4o", generated_response: "Réponse A" },
    { model_id: "mistral", generated_response: "Réponse B" },
  ],
};

type Appel = { method?: string; body?: FormData; headers?: Record<string, string> };

function repondre(comparaison: () => unknown = () => ({ success: true, data: COMPARAISON, headers: {} })) {
  fauxFetch.mockImplementation(async (url: string, options: Appel = {}) => {
    if (String(url).endsWith("/models/active/text")) return { success: true, data: MODELES };
    if (options.method === "POST") return comparaison();
    return { success: true, data: [] };
  });
}

function envois() {
  return fauxFetch.mock.calls.filter(([, options]) => (options as Appel)?.method === "POST");
}

const listes = () => screen.getAllByRole("combobox");
const champ = () => screen.getByPlaceholderText("Posez votre question aux deux modèles IA...");

async function choisirDeuxModeles(user: ReturnType<typeof userEvent.setup>) {
  await waitFor(() => expect(within(listes()[0]).getAllByRole("option")).toHaveLength(4));
  await user.selectOptions(listes()[0], "gpt-4o");
  await user.selectOptions(listes()[1], "mistral");
}

let journal: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.roles = ["Formé"];
  utilisateur.organism_id = "org1";
  contexteSession.availableModels = { text: MODELES };
  contexteSession.hasFetched = true;
  journal = vi.spyOn(console, "error").mockImplementation(() => {});
  repondre();
});

afterEach(() => {
  journal.mockRestore();
});

describe("Formulaire de comparaison : modèles", () => {
  it("propose au formé les modèles de sa session, sans appeler l'API", async () => {
    render(<ComparisonForm onComparisonReceived={vi.fn()} pageName="conversation" />);

    await waitFor(() => expect(within(listes()[0]).getAllByRole("option")).toHaveLength(4));
    expect(fauxFetch).not.toHaveBeenCalled();
  });

  it("charge pour l'admin tous les modèles de texte actifs", async () => {
    utilisateur.roles = ["Admin"];
    contexteSession.availableModels = { text: [] };
    render(<ComparisonForm onComparisonReceived={vi.fn()} pageName="conversation" />);

    await waitFor(() => expect(within(listes()[1]).getAllByRole("option")).toHaveLength(4));
    expect(fauxFetch.mock.calls[0][0]).toMatch(/\/models\/active\/text$/);
  });

  it("empêche de choisir deux fois le même modèle, et attend les deux choix pour comparer", async () => {
    const user = userEvent.setup();
    render(<ComparisonForm onComparisonReceived={vi.fn()} pageName="conversation" />);
    await waitFor(() => expect(within(listes()[0]).getAllByRole("option")).toHaveLength(4));

    expect(screen.getByRole("button", { name: "Comparer" })).toBeDisabled();
    await user.selectOptions(listes()[0], "gpt-4o");
    expect(within(listes()[1]).getByRole("option", { name: "GPT-4o" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Comparer" })).toBeDisabled();

    await user.selectOptions(listes()[1], "mistral");
    expect(within(listes()[0]).getByRole("option", { name: "Mistral Large" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Comparer" })).toBeEnabled();
  });
});

describe("Formulaire de comparaison : envoi", () => {
  it("envoie la question aux deux modèles, avec l'organisme en en-tête, et remonte les réponses", async () => {
    const recu = vi.fn();
    const user = userEvent.setup();
    render(<ComparisonForm onComparisonReceived={recu} pageName="conversation" />);

    await choisirDeuxModeles(user);
    await user.type(champ(), "Qui a écrit Candide ?");
    await user.click(screen.getByRole("button", { name: "Comparer" }));

    await waitFor(() => expect(recu).toHaveBeenCalledTimes(1));
    const [url, options] = envois()[0] as [string, Appel];
    expect(url).toMatch(/\/prompts\/compare\?model_id_1=gpt-4o&model_id_2=mistral&page=conversation$/);
    expect(options.body?.get("user_prompt")).toBe("Qui a écrit Candide ?");
    expect(options.headers?.["X-Organism-ID"]).toBe("org1");
    expect(recu).toHaveBeenCalledWith({ role: "user", content: "Qui a écrit Candide ?" }, COMPARAISON);
    await waitFor(() => expect(champ()).toHaveValue(""));
  });

  it("n'envoie pas une question vide", async () => {
    const user = userEvent.setup();
    render(<ComparisonForm onComparisonReceived={vi.fn()} pageName="conversation" />);

    await choisirDeuxModeles(user);
    await user.click(screen.getByRole("button", { name: "Comparer" }));

    expect(envois()).toHaveLength(0);
  });

  it("affiche le refus du serveur et garde la question saisie", async () => {
    repondre(() => ({ success: false, error: "Budget mensuel atteint" }));
    const recu = vi.fn();
    const user = userEvent.setup();
    render(<ComparisonForm onComparisonReceived={recu} pageName="conversation" />);

    await choisirDeuxModeles(user);
    await user.type(champ(), "Bonjour{Enter}");

    expect(await screen.findByText("Budget mensuel atteint")).toBeInTheDocument();
    expect(champ()).toHaveValue("Bonjour");
    expect(recu).not.toHaveBeenCalled();
  });

  it("affiche l'alerte de budget renvoyée dans les en-têtes", async () => {
    repondre(() => ({ success: true, data: COMPARAISON, headers: { "x-budget-warning": "true", "x-budget-remaining": "2.10" } }));
    const user = userEvent.setup();
    render(<ComparisonForm onComparisonReceived={vi.fn()} pageName="conversation" />);

    await choisirDeuxModeles(user);
    await user.type(champ(), "Bonjour{Enter}");

    expect(await screen.findByText("Attention : il vous reste €2.10 de budget ce mois-ci.")).toBeInTheDocument();
  });
});
