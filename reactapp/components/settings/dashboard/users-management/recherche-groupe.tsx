"use client";

import React, { useState } from "react";
import { Input } from "@/components/ui/input";
import { Group } from "./types";

interface RechercheGroupeProps {
  groupes: Group[];
  // Identifiant du groupe choisi (formData.group_id)
  groupeChoisi: string;
  onChoisir: (groupId: string) => void;
  // Création : « Groupe sélectionné » ; édition : « À ajouter », groupes déjà rejoints exclus des suggestions
  variante: "creation" | "edition";
  exclus?: string[];
}

// Le texte saisi vit dans le composant : il repart à vide à chaque ouverture du formulaire ou de l'édition
const RechercheGroupe: React.FC<RechercheGroupeProps> = ({ groupes, groupeChoisi, onChoisir, variante, exclus = [] }) => {
  const [recherche, setRecherche] = useState("");
  const [afficherSuggestions, setAfficherSuggestions] = useState(false);

  const suggestions = groupes
    .filter((g) => g.name.toLowerCase().includes(recherche.toLowerCase()))
    .filter((g) => !exclus.includes(g.id));
  const nomChoisi = groupes.find((g) => g.id === groupeChoisi)?.name || groupeChoisi;
  const enEdition = variante === "edition";

  return (
    <div className="relative">
      <Input
        placeholder={enEdition ? "Ajouter à un groupe..." : "Saisissez le nom du groupe..."}
        value={recherche}
        onChange={(e) => {
          setRecherche(e.target.value);
          setAfficherSuggestions(true);
        }}
        onFocus={() => setAfficherSuggestions(true)}
        className={enEdition ? "dark:bg-gray-700 dark:border-gray-600 dark:text-white text-sm" : "dark:bg-gray-700 dark:border-gray-600 dark:text-white"}
      />
      {afficherSuggestions && recherche && (
        <div className={`absolute top-full left-0 right-0 mt-1 bg-white dark:bg-gray-700 border border-gray-300 dark:border-gray-600 rounded shadow-lg ${enEdition ? "max-h-40" : "max-h-48"} overflow-y-auto z-10`}>
          {suggestions.map((group) => (
            <div
              key={group.id}
              onClick={() => {
                onChoisir(group.id);
                setRecherche(group.name);
                setAfficherSuggestions(false);
              }}
              className="px-4 py-2 hover:bg-blue-50 dark:hover:bg-blue-900/30 cursor-pointer text-sm"
            >
              {group.name}
            </div>
          ))}
          {suggestions.length === 0 && (
            <div className="px-4 py-2 text-sm text-gray-500 dark:text-gray-400">Aucun groupe trouvé</div>
          )}
        </div>
      )}
      {groupeChoisi && !recherche && (
        enEdition ? (
          <p className="text-xs text-green-600 mt-1">✓ À ajouter : {nomChoisi}</p>
        ) : (
          <div className="text-xs text-green-600 dark:text-green-400 mt-1">✓ Groupe sélectionné : {nomChoisi}</div>
        )
      )}
    </div>
  );
};

export default RechercheGroupe;
