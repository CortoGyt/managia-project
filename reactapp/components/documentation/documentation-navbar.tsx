import React from "react";
import { Button } from "@/components/ui/button"

interface DocumentationNavigationProps {
  categories: string[];
  categorieChoisie: string | null;
  onCategorySelect: (categorie: string | null) => void;
}

// Les boutons viennent des catégories présentes dans les données : jamais de bouton vide.
export const DocumentationNavigation: React.FC<DocumentationNavigationProps> = ({
  categories,
  categorieChoisie,
  onCategorySelect,
}) => {

    const bouton_doc = "px-4 py-2 mx-2 my-1 bg-[#111827] dark:border border-white/10 shadow-md dark:shadow-foreground/5 rounded-lg text-white hover:bg-gradient-to-r from-blue-500 to-rose-600 transition-colors duration-300";
    const bouton_actif = "ring-2 ring-blue-500";

    return (
    <div className="px-7">
      <div className="pb-10 mt-10 border-b-2 border-black dark:border-white">
        <Button onClick={() => onCategorySelect(null)}
          aria-pressed={categorieChoisie === null}
          className={`${bouton_doc} ${categorieChoisie === null ? bouton_actif : ""}`}>
          Tout
        </Button>
        {categories.map((categorie) => (
          <Button key={categorie} onClick={() => onCategorySelect(categorie)}
            aria-pressed={categorieChoisie === categorie}
            className={`${bouton_doc} ${categorieChoisie === categorie ? bouton_actif : ""}`}>
            {categorie}
          </Button>
        ))}
      </div>
    </div>
  );
};
