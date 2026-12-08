import { useState } from "react";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { User } from "@/types";
import TableauUtilisateurs from "./tableau-utilisateurs";
import { formulaireVide } from "./types";

const MOI = "admin@test.fr";

const UTILISATEURS: User[] = [
  {
    _id: "u1", email: MOI, nom: "Martin", prenom: "Anne", matricule: "ADM-001",
    is_active: true, roles: ["Admin"], organism_name: "Org Test",
  },
  {
    _id: "u2", email: "eleve@test.fr", nom: "Durand", prenom: "Luc", matricule: "ELV-002",
    is_active: false, roles: ["Formé"], organism_name: "Org Test",
    group_ids: ["g1"], group_names: ["Maths 1A"],
  },
  {
    _id: "u3", email: "autre@test.fr", nom: "Petit", prenom: "Zoé", matricule: "FMT-003",
    is_active: true, roles: ["Formateur"], organism_name: "Org Test", can_manage: false,
  },
];

function rendre(surcharges: { editingId?: string | null; search?: string } = {}) {
  const actions = {
    onModifier: vi.fn(),
    onEnregistrer: vi.fn(),
    onAnnuler: vi.fn(),
    onReinitialiserMotDePasse: vi.fn(),
    onSupprimer: vi.fn(),
  };

  // La recherche vit dans le parent : on la garde ici dans un état local
  function Hote() {
    const [userSearch, setUserSearch] = useState(surcharges.search ?? "");
    const [formData, setFormData] = useState(formulaireVide);
    const [groupesARetirer, setGroupesARetirer] = useState<Set<string>>(new Set());
    return (
      <TableauUtilisateurs
        users={UTILISATEURS}
        userSearch={userSearch}
        setUserSearch={setUserSearch}
        editingId={surcharges.editingId ?? null}
        formData={formData}
        setFormData={setFormData}
        groupes={[{ id: "g1", name: "Maths 1A" }, { id: "g2", name: "Physique" }]}
        groupesARetirer={groupesARetirer}
        setGroupesARetirer={setGroupesARetirer}
        estSuperAdmin={false}
        emailCourant={MOI}
        {...actions}
      />
    );
  }

  render(<Hote />);
  return actions;
}

const ligneDe = (email: string) => screen.getByText(email).closest("tr") as HTMLElement;

describe("TableauUtilisateurs", () => {
  it("affiche une ligne par utilisateur, avec rôles et groupes traduits", () => {
    rendre();
    expect(screen.getAllByRole("row")).toHaveLength(1 + UTILISATEURS.length);
    expect(within(ligneDe(MOI)).getByText("Administrateur")).toBeInTheDocument();
    expect(within(ligneDe("eleve@test.fr")).getByText("Maths 1A")).toBeInTheDocument();
    expect(within(ligneDe("eleve@test.fr")).getByText("Inactif")).toBeInTheDocument();
  });

  it("filtre sur l'email, le nom, le prénom et le matricule, sans tenir compte de la casse", async () => {
    const user = userEvent.setup();
    rendre();
    const recherche = screen.getByPlaceholderText("Rechercher (email, nom, prénom, matricule)");

    await user.type(recherche, "DURAND");
    expect(screen.getByText("eleve@test.fr")).toBeInTheDocument();
    expect(screen.queryByText(MOI)).not.toBeInTheDocument();

    await user.clear(recherche);
    await user.type(recherche, "fmt-003");
    expect(screen.getByText("autre@test.fr")).toBeInTheDocument();
    expect(screen.queryByText("eleve@test.fr")).not.toBeInTheDocument();
  });

  it("affiche un message quand la recherche ne trouve personne", async () => {
    const user = userEvent.setup();
    rendre();
    await user.type(screen.getByPlaceholderText("Rechercher (email, nom, prénom, matricule)"), "inconnu");
    expect(screen.getByText("Aucun utilisateur ne correspond à la recherche")).toBeInTheDocument();
  });

  it("n'offre ni réinitialisation ni suppression sur son propre compte", () => {
    rendre();
    const moi = within(ligneDe(MOI));
    expect(moi.getByTitle("Modifier l'utilisateur")).toBeInTheDocument();
    expect(moi.queryByTitle("Envoyer un lien de réinitialisation du mot de passe")).not.toBeInTheDocument();
    expect(moi.queryByTitle("Supprimer l'utilisateur")).not.toBeInTheDocument();
  });

  it("propose les trois actions sur un autre compte gérable et transmet l'email", async () => {
    const user = userEvent.setup();
    const actions = rendre();
    const eleve = within(ligneDe("eleve@test.fr"));

    await user.click(eleve.getByTitle("Envoyer un lien de réinitialisation du mot de passe"));
    expect(actions.onReinitialiserMotDePasse).toHaveBeenCalledWith("eleve@test.fr");

    await user.click(eleve.getByTitle("Supprimer l'utilisateur"));
    expect(actions.onSupprimer).toHaveBeenCalledWith("eleve@test.fr");

    await user.click(eleve.getByTitle("Modifier l'utilisateur"));
    expect(actions.onModifier).toHaveBeenCalledWith(UTILISATEURS[1]);
  });

  it("affiche « Lecture seule » sans aucune action quand l'utilisateur n'est pas gérable", () => {
    rendre();
    const autre = within(ligneDe("autre@test.fr"));
    expect(autre.getByText("Lecture seule")).toBeInTheDocument();
    expect(autre.queryByRole("button")).not.toBeInTheDocument();
  });

  it("passe la ligne en édition : groupes actuels à décocher, ajout de groupe, enregistrer et annuler", async () => {
    const user = userEvent.setup();
    const actions = rendre({ editingId: "eleve@test.fr" });
    const eleve = ligneDe("Maths 1A");

    expect(within(eleve).getByRole("checkbox", { name: "Maths 1A" })).toBeChecked();
    expect(within(eleve).getByPlaceholderText("Ajouter à un groupe...")).toBeInTheDocument();

    await user.click(within(eleve).getByTitle("Enregistrer les modifications"));
    expect(actions.onEnregistrer).toHaveBeenCalledWith("eleve@test.fr");

    await user.click(within(eleve).getByTitle("Annuler"));
    expect(actions.onAnnuler).toHaveBeenCalled();
  });
});
