import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GroupMembers } from "./GroupMembers";

// Le panneau passe par useGroupMembers (react-query) puis groupService : on remplace groupService
const { service, utilisateur } = vi.hoisted(() => ({
  service: { listMembers: vi.fn(), getAllUsers: vi.fn(), addMember: vi.fn(), removeMember: vi.fn() },
  utilisateur: { roles: ["Formateur"] as string[] },
}));
vi.mock("@/services/groupService", () => ({ groupService: service }));
vi.mock("@/components/user/UserContext", () => ({ useUser: () => ({ user: utilisateur }) }));

const UTILISATEURS = [
  { id: "u1", email: "anne@test.fr", firstName: "Anne", lastName: "Dupont", organism_id: "org1", roles: ["Formateur"] },
  { id: "u2", email: "luc@test.fr", firstName: "Luc", lastName: "Martin", organism_id: "org1", roles: ["Formé"] },
  { id: "u3", email: "eva@test.fr", firstName: "Eva", lastName: "Petit", organism_id: "org1", roles: ["Formé"] },
  { id: "u4", email: "zoe@ailleurs.fr", firstName: "Zoé", lastName: "Durand", organism_id: "org2", roles: ["Formé"] },
];

function afficher() {
  // Un client neuf par test, sans nouvel essai : une erreur s'affiche tout de suite
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const enveloppe = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return render(<GroupMembers groupId="g1" organismId="org1" />, { wrapper: enveloppe });
}

function ligneDe(nom: string) {
  return screen.getAllByRole("row").find((tr) => within(tr).queryByText(nom)) as HTMLElement;
}

beforeEach(() => {
  Object.values(service).forEach((fonction) => fonction.mockReset());
  service.listMembers.mockResolvedValue(["u1", "u2"]);
  service.getAllUsers.mockResolvedValue(UTILISATEURS);
  service.addMember.mockResolvedValue(undefined);
  service.removeMember.mockResolvedValue(undefined);
  utilisateur.roles = ["Formateur"];
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Membres d'un groupe", () => {
  it("affiche les membres avec leurs rôles traduits", async () => {
    afficher();

    expect(await screen.findByText("Membres actuels (2)")).toBeInTheDocument();
    expect(within(ligneDe("Anne Dupont")).getByText("anne@test.fr")).toBeInTheDocument();
    expect(within(ligneDe("Luc Martin")).getByText("Formé")).toBeInTheDocument();
    expect(service.listMembers).toHaveBeenCalledWith("g1");
  });

  it("ne propose que les utilisateurs du même organisme qui ne sont pas déjà membres", async () => {
    const user = userEvent.setup();
    afficher();

    const liste = await screen.findByLabelText("Sélectionner un utilisateur");
    const proposes = within(liste).getAllByRole("option").map((option) => option.textContent);
    expect(proposes).toEqual(["Sélectionnez un utilisateur à ajouter...", "Eva Petit (eva@test.fr)"]);

    await user.type(screen.getByLabelText("Rechercher par nom ou par email"), "inconnu");
    expect(screen.getByText("Aucun utilisateur ne correspond à votre recherche")).toBeInTheDocument();
  });

  it("ajoute l'utilisateur choisi et recharge les membres", async () => {
    const user = userEvent.setup();
    afficher();

    await user.selectOptions(await screen.findByLabelText("Sélectionner un utilisateur"), "u3");

    expect(await screen.findByText("Eva Petit ajouté au groupe.")).toBeInTheDocument();
    expect(service.addMember).toHaveBeenCalledWith("g1", "u3");
    await vi.waitFor(() => expect(service.listMembers).toHaveBeenCalledTimes(2));
  });

  it("affiche le refus du serveur quand l'ajout échoue", async () => {
    const user = userEvent.setup();
    service.addMember.mockRejectedValue(new Error("Cet utilisateur n'appartient pas à l'organisme du groupe."));
    afficher();

    await user.selectOptions(await screen.findByLabelText("Sélectionner un utilisateur"), "u3");

    expect(await screen.findByText("Cet utilisateur n'appartient pas à l'organisme du groupe.")).toBeInTheDocument();
    expect(screen.queryByText("Eva Petit ajouté au groupe.")).not.toBeInTheDocument();
  });

  it("retire un membre après confirmation, et rien si elle est refusée", async () => {
    const user = userEvent.setup();
    const confirmer = vi.fn(() => false);
    vi.stubGlobal("confirm", confirmer);
    afficher();
    await screen.findByText("Luc Martin");
    const bouton = within(ligneDe("Luc Martin")).getByRole("button", { name: "Retirer" });

    await user.click(bouton);
    expect(service.removeMember).not.toHaveBeenCalled();

    confirmer.mockReturnValue(true);
    await user.click(bouton);
    expect(await screen.findByText("« Luc Martin » retiré du groupe.")).toBeInTheDocument();
    expect(service.removeMember).toHaveBeenCalledWith("g1", "u2");
  });

  it("retire toute la sélection en une fois", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", vi.fn(() => true));
    afficher();

    await user.click(await screen.findByLabelText("Sélectionner tous les membres"));
    await user.click(screen.getByRole("button", { name: "Retirer la sélection (2)" }));

    expect(await screen.findByText("2 membres retirés du groupe.")).toBeInTheDocument();
    expect(service.removeMember).toHaveBeenCalledWith("g1", "u1");
    expect(service.removeMember).toHaveBeenCalledWith("g1", "u2");
  });

  it("n'offre ni ajout ni retrait à un formé", async () => {
    utilisateur.roles = ["Formé"];
    afficher();

    expect(await screen.findByText("Membres actuels (2)")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retirer" })).not.toBeInTheDocument();
    expect(screen.queryByText("Ajouter un membre")).not.toBeInTheDocument();
  });
});
