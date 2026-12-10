import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import LoginForm from "./login-form";

// La connexion appelle fetch directement : on le remplace, ainsi que le routeur, le contexte utilisateur et le cache des listes
const { fauxPush, fauxChargerUtilisateur, fauxViderCache } = vi.hoisted(() => ({
  fauxPush: vi.fn(),
  fauxChargerUtilisateur: vi.fn(),
  fauxViderCache: vi.fn(),
}));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: fauxPush }) }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ fetchUserData: fauxChargerUtilisateur }) }));
vi.mock("@/components/providers/QueryProvider", () => ({ queryClient: { clear: fauxViderCache } }));
vi.mock("./card-wrapper", () => ({ default: ({ children }: { children: ReactNode }) => <div>{children}</div> }));

const fauxFetch = vi.fn();

function reponse(statut: number, corps: unknown) {
  return { ok: statut >= 200 && statut < 300, status: statut, json: async () => corps };
}

async function seConnecter(email = "anne@test.fr", motDePasse = "Secret123") {
  const user = userEvent.setup();
  render(<LoginForm />);
  await user.type(screen.getByPlaceholderText("johndoe@gmail.com"), email);
  await user.type(screen.getByPlaceholderText("******"), motDePasse);
  await user.click(screen.getByRole("button", { name: "Connexion" }));
}

beforeEach(() => {
  vi.stubGlobal("fetch", fauxFetch);
  fauxFetch.mockReset();
  fauxPush.mockReset();
  fauxChargerUtilisateur.mockReset();
  fauxViderCache.mockReset();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Connexion", () => {
  it("envoie les identifiants, recharge l'utilisateur et ouvre le tableau de bord", async () => {
    fauxFetch.mockResolvedValue(reponse(200, { access_token: "jeton" }));

    await seConnecter();

    await vi.waitFor(() => expect(fauxPush).toHaveBeenCalledWith("/dashboard"));
    const [url, options] = fauxFetch.mock.calls[0];
    expect(url).toContain("/auth/token");
    expect(options).toMatchObject({ method: "POST", credentials: "include" });
    expect(String(options.body)).toBe("username=anne%40test.fr&password=Secret123");
    expect(fauxViderCache).toHaveBeenCalled();
    expect(fauxChargerUtilisateur).toHaveBeenCalled();
  });

  it("affiche le message du serveur quand les identifiants sont refusés", async () => {
    fauxFetch.mockResolvedValue(reponse(401, { detail: "Email ou mot de passe invalide" }));

    await seConnecter();

    expect(await screen.findByText("Email ou mot de passe invalide")).toBeInTheDocument();
    expect(fauxPush).not.toHaveBeenCalled();
    expect(fauxChargerUtilisateur).not.toHaveBeenCalled();
  });

  it("affiche le délai imposé après plusieurs mots de passe faux", async () => {
    fauxFetch.mockResolvedValue(reponse(401, { detail: "Trop de tentatives de connexion. Réessayez dans 30 seconde(s)." }));

    await seConnecter();

    expect(await screen.findByText("Trop de tentatives de connexion. Réessayez dans 30 seconde(s).")).toBeInTheDocument();
  });

  it("affiche un message générique quand le serveur ne répond pas", async () => {
    fauxFetch.mockRejectedValue(new TypeError("Failed to fetch"));

    await seConnecter();

    expect(await screen.findByText("Une erreur est survenue. Veuillez réessayer.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Connexion" })).toBeEnabled();
  });

  it("n'appelle pas le serveur avec une adresse email invalide", async () => {
    // Acceptée par le navigateur (pas de domaine de premier niveau exigé), refusée par le schéma du formulaire
    await seConnecter("anne@test", "Secret123");

    expect(await screen.findByText("Veuillez saisir une adresse email valide")).toBeInTheDocument();
    expect(fauxFetch).not.toHaveBeenCalled();
  });
});
