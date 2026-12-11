import React, { useState } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import PromptForm from "./PromptForm";
import type { Message } from "@/types";

const { fauxFetch, utilisateur } = vi.hoisted(() => ({
  fauxFetch: vi.fn(),
  utilisateur: { roles: ["Formé"] as string[], organism_id: "org1" as string | undefined },
}));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));
// Les listes Radix ne s'ouvrent pas dans jsdom : on les remplace par de vraies listes <select>
vi.mock("@/components/ui/select", () => ({
  Select: ({ value, onValueChange, disabled, children }: {
    value?: string; onValueChange?: (v: string) => void; disabled?: boolean; children: React.ReactNode;
  }) => (
    <select aria-label="Modèle" value={value ?? ""} disabled={disabled} onChange={(e) => onValueChange?.(e.target.value)}>
      <option value="">Choisir un modèle</option>
      {children}
    </select>
  ),
  SelectTrigger: () => null,
  SelectValue: () => null,
  SelectContent: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  SelectItem: ({ value, children }: { value: string; children: React.ReactNode }) => <option value={value}>{children}</option>,
}));

const MODELES = [
  { model_id: "gpt-4o", display_name: "GPT-4o", type: "text" },
  { model_id: "mistral", display_name: "Mistral Large", type: "text" },
];

type Appel = { method?: string; body?: FormData; headers?: Record<string, string> };

// La page garde le modèle choisi : on reproduit ce va-et-vient avec un petit parent
function Parent({ modeles = MODELES, onMessageReceived }: { modeles?: typeof MODELES; onMessageReceived: (q: Message, r: Message) => void }) {
  const [modele, setModele] = useState<string | null>(null);
  return (
    <PromptForm
      selectedModel={modele}
      onModelChange={setModele}
      onMessageReceived={onMessageReceived}
      pageName="conversation"
      availableModels={modeles}
    />
  );
}

function envois() {
  return fauxFetch.mock.calls.filter(([, options]) => (options as Appel)?.method === "POST");
}

const champ = () => screen.getByPlaceholderText("ex : je voudrais connaître la circonférence du soleil ?");

let journal: ReturnType<typeof vi.spyOn>;

beforeEach(() => {
  fauxFetch.mockReset();
  utilisateur.organism_id = "org1";
  fauxFetch.mockResolvedValue({
    success: true,
    data: { id: "p1", generated_response: "Environ 4,4 millions de km.", modelused: "gpt-4o" },
    headers: {},
  });
  journal = vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  journal.mockRestore();
});

describe("Formulaire de question", () => {
  it("bloque l'envoi tant qu'aucun modèle n'est choisi", async () => {
    const user = userEvent.setup();
    render(<Parent onMessageReceived={vi.fn()} />);

    expect(screen.getByRole("button", { name: "Générer" })).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Modèle"), "mistral");
    expect(screen.getByRole("button", { name: "Générer" })).toBeEnabled();
  });

  it("envoie la question au modèle choisi, avec l'organisme en en-tête, et remonte l'échange", async () => {
    const recu = vi.fn();
    const user = userEvent.setup();
    render(<Parent onMessageReceived={recu} />);

    await user.selectOptions(screen.getByLabelText("Modèle"), "gpt-4o");
    await user.type(champ(), "Circonférence du soleil ?");
    await user.click(screen.getByRole("button", { name: "Générer" }));

    await waitFor(() => expect(recu).toHaveBeenCalledTimes(1));
    const [url, options] = envois()[0] as [string, Appel];
    expect(url).toMatch(/\/prompts\/create_prompt\/gpt-4o\?page=conversation$/);
    expect(options.body?.get("user_prompt")).toBe("Circonférence du soleil ?");
    expect(options.headers?.["X-Organism-ID"]).toBe("org1");
    expect(recu).toHaveBeenCalledWith(
      { role: "user", content: "Circonférence du soleil ?", id: "p1" },
      { role: "assistant", content: "Environ 4,4 millions de km.", modelused: "gpt-4o" },
    );
    await waitFor(() => expect(champ()).toHaveValue(""));
  });

  it("n'envoie pas une question vide", async () => {
    const user = userEvent.setup();
    render(<Parent onMessageReceived={vi.fn()} />);

    await user.selectOptions(screen.getByLabelText("Modèle"), "gpt-4o");
    await user.click(screen.getByRole("button", { name: "Générer" }));

    expect(envois()).toHaveLength(0);
  });

  it("affiche le refus du serveur et garde la question saisie", async () => {
    fauxFetch.mockResolvedValue({ success: false, error: "Modèle non autorisé pour votre session" });
    const recu = vi.fn();
    const user = userEvent.setup();
    render(<Parent onMessageReceived={recu} />);

    await user.selectOptions(screen.getByLabelText("Modèle"), "gpt-4o");
    await user.type(champ(), "Bonjour{Enter}");

    expect(await screen.findByText("Modèle non autorisé pour votre session")).toBeInTheDocument();
    expect(champ()).toHaveValue("Bonjour");
    expect(recu).not.toHaveBeenCalled();
  });

  it("affiche l'alerte de budget renvoyée dans les en-têtes", async () => {
    fauxFetch.mockResolvedValue({
      success: true,
      data: { id: "p1", generated_response: "Réponse", modelused: "gpt-4o" },
      headers: { "x-budget-warning": "true", "x-budget-remaining": "0.80" },
    });
    const user = userEvent.setup();
    render(<Parent onMessageReceived={vi.fn()} />);

    await user.selectOptions(screen.getByLabelText("Modèle"), "gpt-4o");
    await user.type(champ(), "Bonjour{Enter}");

    expect(await screen.findByText("Attention : il vous reste €0.80 de budget ce mois-ci.")).toBeInTheDocument();
  });

  it("suit la liste de modèles transmise par la page", () => {
    const { rerender } = render(<Parent modeles={[MODELES[0]]} onMessageReceived={vi.fn()} />);
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Choisir un modèle", "GPT-4o"]);

    rerender(<Parent modeles={MODELES} onMessageReceived={vi.fn()} />);
    expect(screen.getAllByRole("option").map((o) => o.textContent)).toEqual(["Choisir un modèle", "GPT-4o", "Mistral Large"]);
  });
});
