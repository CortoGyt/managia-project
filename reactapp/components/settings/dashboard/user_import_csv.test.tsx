import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import UserImportCSV from "./user_import_csv";

// Les appels à l'API passent par useAuthFetch : on le remplace par une fonction dont on fixe les réponses
const { fauxFetch, fauxInvalider } = vi.hoisted(() => ({ fauxFetch: vi.fn(), fauxInvalider: vi.fn() }));
vi.mock("@/hooks/useAuthFetch", () => ({ useAuthFetch: () => fauxFetch }));
vi.mock("@/lib/invaliderUtilisateurs", () => ({ invaliderUtilisateurs: fauxInvalider }));

const APERCU = [
  { Groupe: "G1", type: "formateur", Formateur_NOM: "DUPONT", "Formateur_Prénom": "Anne", Formateur_mail: "anne@test.fr" },
  { Groupe: "G1", type: "eleve", Eleve_NOM: "MARTIN", Eleve_Prenom: "Luc", Eleve_Mail: "luc@test.fr" },
];

async function analyserUnFichier(user: ReturnType<typeof userEvent.setup>, container: HTMLElement) {
  const champ = container.querySelector('input[type="file"]') as HTMLInputElement;
  await user.upload(champ, new File(["contenu"], "import.csv", { type: "text/csv" }));
  await user.click(screen.getByRole("button", { name: /Analyser le fichier/ }));
}

beforeEach(() => {
  fauxFetch.mockReset();
  fauxInvalider.mockReset();
});

describe("Import CSV : analyse du fichier", () => {
  it("affiche le message du serveur quand le fichier est refusé", async () => {
    const user = userEvent.setup();
    fauxFetch.mockResolvedValue({
      success: false,
      status: 400,
      error: "Un seul formateur par groupe. Plusieurs formateurs pour : G1 (anne@test.fr, paul@test.fr)",
    });
    const { container } = render(<UserImportCSV />);

    await analyserUnFichier(user, container);

    expect(
      await screen.findByText("Un seul formateur par groupe. Plusieurs formateurs pour : G1 (anne@test.fr, paul@test.fr)")
    ).toBeInTheDocument();
    expect(fauxFetch).toHaveBeenCalledWith(expect.stringContaining("/users/import/process"), expect.objectContaining({ method: "POST" }));
  });

  it("affiche l'aperçu groupé quand l'analyse réussit", async () => {
    const user = userEvent.setup();
    fauxFetch.mockResolvedValue({ success: true, data: { success: true, preview: APERCU, formateurs_validation: null } });
    const { container } = render(<UserImportCSV />);

    await analyserUnFichier(user, container);

    expect(await screen.findByText("Analyse terminée : 2 utilisateurs vont être importés.")).toBeInTheDocument();
    expect(screen.getByText("Groupe : G1")).toBeInTheDocument();
    expect(screen.getByText("anne@test.fr")).toBeInTheDocument();
    expect(screen.getByText("luc@test.fr")).toBeInTheDocument();
  });

  it("liste les formateurs à corriger avec le bouton de création seulement pour un formateur introuvable", async () => {
    const user = userEvent.setup();
    const groupes = [{ groupe_name: "G1", eleve_count: 2 }];
    fauxFetch.mockResolvedValue({
      success: true,
      data: {
        success: false,
        preview: [],
        formateurs_validation: {
          total_missing_formateurs: 3,
          missing_formateurs: [
            { formateur_email: "absent@test.fr", reason: "not_found", affected_groups: groupes, total_eleves: 2 },
            { formateur_email: "eleve@test.fr", reason: "not_formateur", affected_groups: groupes, total_eleves: 2 },
            { formateur_email: "ailleurs@test.fr", reason: "wrong_organization", affected_groups: groupes, total_eleves: 2 },
          ],
        },
      },
    });
    const { container } = render(<UserImportCSV />);

    await analyserUnFichier(user, container);

    expect(await screen.findByText("Formateurs à corriger")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Créer Formateur" })).toHaveLength(1);
    expect(screen.getByText("Ce compte n'a pas le rôle Formateur")).toBeInTheDocument();
    expect(screen.getByText("Ce formateur appartient à un autre organisme")).toBeInTheDocument();
    expect(screen.getAllByText("G1 (2 formés)")).toHaveLength(3);
  });
});

describe("Import CSV : confirmation", () => {
  it("transmet l'aperçu à la confirmation et affiche les erreurs de ligne en clair, sans quitter l'aperçu", async () => {
    const user = userEvent.setup();
    fauxFetch
      .mockResolvedValueOnce({ success: true, data: { success: true, preview: APERCU, formateurs_validation: null } })
      .mockResolvedValueOnce({
        success: true,
        data: {
          success: false,
          errors: [
            { field: "Formateur_mail", error_message: "Ce compte n'a pas le rôle Formateur", row_context: "Groupe: G1, Email: anne@test.fr" },
            { field: "Eleve_Mail", error_message: "Le formé existe déjà" },
          ],
        },
      });
    const { container } = render(<UserImportCSV />);
    await analyserUnFichier(user, container);
    await user.click(await screen.findByRole("button", { name: /Confirmer l'importation/ }));

    const message = await screen.findByText(/Ce compte n'a pas le rôle Formateur/);
    expect(message).toHaveTextContent(
      "Ce compte n'a pas le rôle Formateur (Groupe: G1, Email: anne@test.fr) Le formé existe déjà"
    );
    expect(screen.queryByText(/object Object/)).not.toBeInTheDocument();
    expect(screen.getByText("Analyse terminée : 2 utilisateurs vont être importés.")).toBeInTheDocument();
    expect(JSON.parse(fauxFetch.mock.calls[1][1].body)).toEqual(APERCU);
    // Même en erreur, des comptes ont pu être créés : la liste des utilisateurs est invalidée
    expect(fauxInvalider).toHaveBeenCalled();
  });

  it("affiche les liens d'activation après un import réussi et attend « Terminer »", async () => {
    const user = userEvent.setup();
    const onImportComplete = vi.fn();
    fauxFetch
      .mockResolvedValueOnce({ success: true, data: { success: true, preview: APERCU, formateurs_validation: null } })
      .mockResolvedValueOnce({
        success: true,
        data: { success: true, errors: [], activation_links: [{ email: "luc@test.fr", activation_path: "/activation?t=abc" }] },
      });
    const { container } = render(<UserImportCSV onImportComplete={onImportComplete} />);
    await analyserUnFichier(user, container);
    await user.click(await screen.findByRole("button", { name: /Confirmer l'importation/ }));

    expect(await screen.findByText("Importation réussie !")).toBeInTheDocument();
    expect(screen.getByText("luc@test.fr")).toBeInTheDocument();
    expect(onImportComplete).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Terminer" }));
    expect(onImportComplete).toHaveBeenCalledTimes(1);
  });
});
