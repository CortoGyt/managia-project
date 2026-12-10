import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import RegisterForm from "./register-form";

// L'activation lit le jeton dans l'adresse (?session_token=...) et appelle fetch directement
const { fauxPush, parametres } = vi.hoisted(() => ({ fauxPush: vi.fn(), parametres: { valeur: "" } }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: fauxPush }),
  useSearchParams: () => new URLSearchParams(parametres.valeur),
}));
vi.mock("./card-wrapper", () => ({ default: ({ children }: { children: ReactNode }) => <div>{children}</div> }));

const fauxFetch = vi.fn();

function reponse(statut: number, corps: unknown) {
  return { ok: statut >= 200 && statut < 300, status: statut, json: async () => corps };
}

async function activer(motDePasse = "Secret123", confirmation = motDePasse) {
  const user = userEvent.setup();
  render(<RegisterForm />);
  const [champ, champConfirmation] = screen.getAllByPlaceholderText("******");
  await user.type(champ, motDePasse);
  await user.type(champConfirmation, confirmation);
  await user.click(screen.getByRole("button", { name: "Activer mon compte" }));
}

beforeEach(() => {
  vi.stubGlobal("fetch", fauxFetch);
  fauxFetch.mockReset();
  fauxPush.mockReset();
  parametres.valeur = "session_token=jeton-du-lien";
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Activation du compte", () => {
  it("renvoie vers la connexion quand le lien n'a pas de jeton", async () => {
    parametres.valeur = "";

    render(<RegisterForm />);

    await vi.waitFor(() => expect(fauxPush).toHaveBeenCalledWith("/sign-in"));
  });

  it("envoie le jeton et le mot de passe, puis renvoie vers la connexion", async () => {
    fauxFetch.mockResolvedValue(reponse(200, { message: "ok" }));

    await activer();

    await vi.waitFor(() => expect(fauxPush).toHaveBeenCalledWith("/sign-in"));
    const [url, options] = fauxFetch.mock.calls[0];
    expect(url).toContain("/auth/finalize-signup");
    expect(options.method).toBe("POST");
    expect(JSON.parse(options.body)).toEqual({ token: "jeton-du-lien", password: "Secret123" }); // pragma: allowlist secret
  });

  it("affiche le message du serveur quand le lien est refusé", async () => {
    fauxFetch.mockResolvedValue(reponse(400, { detail: "Lien d'activation invalide ou expiré" }));

    await activer();

    expect(await screen.findByText("Lien d'activation invalide ou expiré")).toBeInTheDocument();
    expect(fauxPush).not.toHaveBeenCalled();
  });

  it("n'appelle pas le serveur quand les deux mots de passe diffèrent", async () => {
    await activer("Secret123", "Secret124");

    expect(await screen.findByText("Les mots de passe ne correspondent pas")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();
  });

  it("prévient quand le serveur ne répond pas", async () => {
    fauxFetch.mockRejectedValue(new TypeError("Failed to fetch"));

    await activer();

    expect(await screen.findByText("Impossible de contacter le serveur d'authentification.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Activer mon compte" })).toBeEnabled();
  });
});
