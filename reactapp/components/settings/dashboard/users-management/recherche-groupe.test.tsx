import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import RechercheGroupe from "./recherche-groupe";
import { Group } from "./types";

const GROUPES: Group[] = [
  { id: "g1", name: "Maths 1A" },
  { id: "g2", name: "Maths 2B" },
  { id: "g3", name: "Physique" },
];

// Reproduit l'usage réel : le parent garde l'identifiant du groupe choisi
function Hote({ variante, exclus, onChoisir }: {
  variante: "creation" | "edition";
  exclus?: string[];
  onChoisir?: (id: string) => void;
}) {
  const [choisi, setChoisi] = useState("");
  return (
    <RechercheGroupe
      groupes={GROUPES}
      exclus={exclus}
      variante={variante}
      groupeChoisi={choisi}
      onChoisir={(id) => {
        setChoisi(id);
        onChoisir?.(id);
      }}
    />
  );
}

describe("RechercheGroupe", () => {
  it("ne propose rien tant que rien n'est tapé", () => {
    render(<Hote variante="creation" />);
    expect(screen.queryByText("Maths 1A")).not.toBeInTheDocument();
  });

  it("filtre les suggestions sans tenir compte de la casse", async () => {
    const user = userEvent.setup();
    render(<Hote variante="creation" />);
    await user.type(screen.getByPlaceholderText("Saisissez le nom du groupe..."), "maTHs");
    expect(screen.getByText("Maths 1A")).toBeInTheDocument();
    expect(screen.getByText("Maths 2B")).toBeInTheDocument();
    expect(screen.queryByText("Physique")).not.toBeInTheDocument();
  });

  it("affiche « Aucun groupe trouvé » quand rien ne correspond", async () => {
    const user = userEvent.setup();
    render(<Hote variante="creation" />);
    await user.type(screen.getByPlaceholderText("Saisissez le nom du groupe..."), "Chimie");
    expect(screen.getByText("Aucun groupe trouvé")).toBeInTheDocument();
  });

  it("transmet le groupe choisi et affiche la mention aussitôt (création)", async () => {
    const user = userEvent.setup();
    const onChoisir = vi.fn();
    render(<Hote variante="creation" onChoisir={onChoisir} />);
    await user.type(screen.getByPlaceholderText("Saisissez le nom du groupe..."), "Phys");
    await user.click(screen.getByText("Physique"));
    expect(onChoisir).toHaveBeenCalledWith("g3");
    expect(screen.getByText("✓ Groupe sélectionné : Physique")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Physique")).toBeInTheDocument();
  });

  it("exclut les groupes déjà rejoints et affiche « À ajouter » (édition)", async () => {
    const user = userEvent.setup();
    render(<Hote variante="edition" exclus={["g1"]} />);
    await user.type(screen.getByPlaceholderText("Ajouter à un groupe..."), "Maths");
    expect(screen.queryByText("Maths 1A")).not.toBeInTheDocument();
    await user.click(screen.getByText("Maths 2B"));
    expect(screen.getByText("✓ À ajouter : Maths 2B")).toBeInTheDocument();
  });

  it("affiche « Aucun groupe trouvé » quand le seul groupe correspondant est exclu", async () => {
    const user = userEvent.setup();
    render(<Hote variante="edition" exclus={["g3"]} />);
    await user.type(screen.getByPlaceholderText("Ajouter à un groupe..."), "Phys");
    expect(screen.getByText("Aucun groupe trouvé")).toBeInTheDocument();
  });
});
